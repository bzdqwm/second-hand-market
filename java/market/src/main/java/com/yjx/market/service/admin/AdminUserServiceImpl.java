package com.yjx.market.service.admin;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.common.status.ItemStatus;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.UserMapper;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.User;
import com.yjx.market.pojo.vo.AdminUserVO;
import com.yjx.market.pojo.vo.PageVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 管理端用户管理实现（Step 20）。
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AdminUserServiceImpl implements AdminUserService {

    private static final String ROLE_ADMIN = "ADMIN";
    private static final int STATUS_ACTIVE = 1;
    private static final int STATUS_BANNED = 0;

    private final UserMapper userMapper;
    private final ItemMapper itemMapper;

    @Override
    public PageVO<AdminUserVO> list(String keyword, Integer status, long page, long size) {
        long safePage = Math.max(1, page);
        long safeSize = Math.max(1, size);

        LambdaQueryWrapper<User> qw = new LambdaQueryWrapper<>();
        if (keyword != null && !keyword.isBlank()) {
            String kw = keyword.trim();
            // 用户名或昵称命中都算
            qw.and(w -> w.like(User::getUsername, kw).or().like(User::getNickname, kw));
        }
        if (status != null) {
            qw.eq(User::getStatus, status);
        }
        // 管理员排前面，同角色按注册时间倒序
        qw.orderByDesc(User::getRole).orderByDesc(User::getCreateTime);

        Page<User> p = userMapper.selectPage(new Page<>(safePage, safeSize), qw);

        List<Long> ids = p.getRecords().stream().map(User::getId).toList();

        // 在售商品数：一次 group by 查完，避免每行查一次
        Map<Long, Integer> onSaleCount = new HashMap<>();
        if (!ids.isEmpty()) {
            List<Map<String, Object>> rows = itemMapper.selectMaps(new QueryWrapper<Item>()
                    .select("seller_id AS sellerId", "COUNT(*) AS cnt")
                    .eq("status", ItemStatus.ON_SALE.getCode())
                    .in("seller_id", ids)
                    .groupBy("seller_id"));
            for (Map<String, Object> row : rows) {
                Long sellerId = ((Number) row.get("sellerId")).longValue();
                Integer cnt = ((Number) row.get("cnt")).intValue();
                onSaleCount.put(sellerId, cnt);
            }
        }

        List<AdminUserVO> records = new ArrayList<>(p.getRecords().size());
        for (User u : p.getRecords()) {
            AdminUserVO vo = new AdminUserVO();
            vo.setId(u.getId());
            vo.setUsername(u.getUsername());
            vo.setNickname(u.getNickname());
            vo.setAvatar(u.getAvatar());
            vo.setRole(u.getRole());
            vo.setStatus(u.getStatus());
            vo.setCreateTime(u.getCreateTime());
            vo.setOnSaleCount(onSaleCount.getOrDefault(u.getId(), 0));
            records.add(vo);
        }

        return PageVO.of(p, records);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void ban(Long adminId, Long userId) {
        if (adminId.equals(userId)) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "不能封禁自己");
        }

        User target = requireUser(userId);
        if (ROLE_ADMIN.equals(target.getRole())) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "不能封禁其他管理员");
        }
        if (target.getStatus() != null && target.getStatus() == STATUS_BANNED) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "该用户已经是封禁状态");
        }

        // ① 封号
        target.setStatus(STATUS_BANNED);
        userMapper.updateById(target);

        // ② 名下在售商品批量下架（LOCKED 的不动，订单在途）
        //
        // 为什么封禁要连带下架：封了号但商品还挂着，买家照样能下单付款，
        // 而卖家已经不能操作了 —— 这些订单最后只能烂在那里。
        int offSale = itemMapper.markOffSaleBySeller(userId);

        log.info("封禁用户：adminId={}, userId={}, 下架在售商品 {} 件",
                adminId, userId, offSale);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void unban(Long adminId, Long userId) {
        User target = requireUser(userId);
        if (target.getStatus() != null && target.getStatus() == STATUS_ACTIVE) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "该用户未被封禁");
        }

        target.setStatus(STATUS_ACTIVE);
        userMapper.updateById(target);

        // 故意不恢复商品：封禁通常意味着商品本身也有问题，
        // 自动恢复等于把问题商品重新放回货架。卖家自己重新提交审核。
        log.info("解封用户：adminId={}, userId={}（商品不自动恢复）", adminId, userId);
    }

    private User requireUser(Long userId) {
        User user = userMapper.selectById(userId);
        if (user == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "用户不存在");
        }
        return user;
    }
}
