package com.yjx.market.service.report;

import com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.oss.ItemCoverResolver;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.common.status.ItemStatus;
import com.yjx.market.common.status.ItemStatusMachine;
import com.yjx.market.common.status.StatusActor;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.ReportMapper;
import com.yjx.market.mapper.UserMapper;
import com.yjx.market.pojo.dto.AdminReportHandleDTO;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.Report;
import com.yjx.market.pojo.entity.User;
import com.yjx.market.pojo.vo.AdminReportItemVO;
import com.yjx.market.pojo.vo.PageVO;
import com.yjx.market.pojo.vo.ReportDetailVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 管理端举报处理实现（Step 20）。
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AdminReportServiceImpl implements AdminReportService {

    /** 处置动作：下架商品 */
    private static final String ACTION_OFF_SALE = "OFF_SALE";
    /** 处置动作：忽略举报 */
    private static final String ACTION_IGNORE = "IGNORE";

    private final ReportMapper reportMapper;
    private final ItemMapper itemMapper;
    private final UserMapper userMapper;
    private final ItemCoverResolver coverResolver;

    @Override
    public PageVO<AdminReportItemVO> list(String status, long page, long size) {
        String targetStatus = (status == null || status.isBlank())
                ? Report.STATUS_PENDING : status.trim().toUpperCase();

        // 举报量是几十条级别，一次全取回来在应用层聚合，不写复杂的分组分页 SQL
        List<Report> all = reportMapper.selectByStatus(targetStatus);

        // 按商品分组，保持「最新举报在前」的顺序（SQL 已经按 create_time 倒序）
        Map<Long, List<Report>> grouped = all.stream().collect(Collectors.groupingBy(
                Report::getItemId, LinkedHashMap::new, Collectors.toList()));

        List<Long> itemIds = new ArrayList<>(grouped.keySet());
        int total = itemIds.size();

        long safePage = Math.max(1, page);
        long safeSize = Math.max(1, size);
        int from = (int) Math.min((safePage - 1) * safeSize, total);
        int to = (int) Math.min(from + safeSize, total);
        List<Long> pageIds = itemIds.subList(from, to);

        // 批量取商品和举报人，避免 N+1
        Map<Long, Item> items = pageIds.isEmpty() ? Map.of()
                : itemMapper.selectBatchIds(pageIds).stream()
                        .collect(Collectors.toMap(Item::getId, Function.identity()));

        List<Long> reporterIds = grouped.values().stream()
                .flatMap(List::stream)
                .map(Report::getReporterId)
                .distinct()
                .toList();
        Map<Long, User> users = reporterIds.isEmpty() ? Map.of()
                : userMapper.selectBatchIds(reporterIds).stream()
                        .collect(Collectors.toMap(User::getId, Function.identity()));

        List<AdminReportItemVO> records = new ArrayList<>(pageIds.size());
        for (Long itemId : pageIds) {
            List<Report> rows = grouped.get(itemId);
            Item item = items.get(itemId);

            AdminReportItemVO vo = new AdminReportItemVO();
            vo.setItemId(itemId);
            vo.setReportCount(rows.size());
            vo.setLatestTime(rows.get(0).getCreateTime());

            if (item != null) {
                vo.setTitle(item.getTitle());
                vo.setPrice(item.getPrice());
                vo.setItemStatus(item.getStatus());
                vo.setCoverUrl(coverResolver.thumbUrl(item.getCoverUrl()));
                // 只有 ON_SALE 能下架：LOCKED（订单在途）动了会让 OrderService 卡死
                vo.setCanOffSale(ItemStatus.ON_SALE.getCode().equals(item.getStatus()));
            } else {
                // 商品被物理删了，举报记录还留着
                vo.setTitle("（商品已删除）");
                vo.setCanOffSale(false);
            }

            List<ReportDetailVO> details = new ArrayList<>(rows.size());
            for (Report r : rows) {
                ReportDetailVO d = new ReportDetailVO();
                d.setId(r.getId());
                d.setReporterId(r.getReporterId());
                User u = users.get(r.getReporterId());
                d.setReporterName(u == null ? "已注销用户"
                        : (u.getNickname() != null && !u.getNickname().isBlank()
                                ? u.getNickname() : u.getUsername()));
                d.setReason(r.getReason());
                d.setTime(r.getCreateTime());
                details.add(d);
            }
            vo.setReports(details);
            records.add(vo);
        }

        PageVO<AdminReportItemVO> result = new PageVO<>();
        result.setRecords(records);
        result.setTotal(total);
        result.setPage(safePage);
        result.setSize(safeSize);
        result.setPages((total + safeSize - 1) / safeSize);
        return result;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void handle(Long adminId, AdminReportHandleDTO dto) {
        String action = dto.getAction() == null ? "" : dto.getAction().trim().toUpperCase();
        if (!ACTION_OFF_SALE.equals(action) && !ACTION_IGNORE.equals(action)) {
            throw new BusinessException(ResultCode.BAD_REQUEST,
                    "未知的处置动作：" + dto.getAction());
        }

        Item item = itemMapper.selectById(dto.getItemId());
        if (item == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "商品不存在");
        }

        // 下架必须写理由：卖家要看到「为什么我的商品没了」，管理员自己事后也要追溯。
        // 忽略可以不写（忽略不改变任何东西，写不写无所谓）。
        // 这个校验放在最前面：还没动数据库就先拒掉，避免商品已经下架了才发现没理由。
        String reason = dto.getResult() == null ? "" : dto.getResult().trim();
        if (ACTION_OFF_SALE.equals(action) && reason.isEmpty()) {
            throw new BusinessException(ResultCode.BAD_REQUEST,
                    "下架商品时必须填写下架理由，卖家会在商品详情页看到");
        }
        if (reason.length() > 500) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "处置说明不能超过 500 字");
        }

        String targetStatus;
        String defaultResult;

        if (ACTION_OFF_SALE.equals(action)) {
            // 状态机把关：只有 ON_SALE → OFF_SALE 这一条路。
            // LOCKED 的商品会在这里被拦住，提示「商品不能从「交易中」变成「已下架」」——
            // 这是故意的，订单在途不能动。
            ItemStatus from = ItemStatus.of(item.getStatus());
            ItemStatusMachine.assertCan(from, ItemStatus.OFF_SALE, StatusActor.ADMIN);

            // 带 status='ON_SALE' 条件更新：防止检查完到更新之间商品恰好被人下单
            // off_sale_reason 也在这里写：卖家详情页靠它显示「为什么被下架」
            int rows = itemMapper.update(null, new UpdateWrapper<Item>()
                    .eq("id", item.getId())
                    .eq("status", ItemStatus.ON_SALE.getCode())
                    .set("status", ItemStatus.OFF_SALE.getCode())
                    .set("off_sale_reason", reason)
                    .setSql("version = version + 1"));
            if (rows == 0) {
                throw new BusinessException(ResultCode.BAD_REQUEST,
                        "商品状态已变化（可能刚被人下单），请刷新后重试");
            }

            targetStatus = Report.STATUS_HANDLED;
            defaultResult = "举报属实，商品已下架";
            log.info("举报处置-下架：adminId={}, itemId={}", adminId, dto.getItemId());

        } else {
            targetStatus = Report.STATUS_IGNORED;
            defaultResult = "举报不成立，已忽略";
            log.info("举报处置-忽略：adminId={}, itemId={}", adminId, dto.getItemId());
        }

        String result = reason.isEmpty() ? defaultResult : reason;

        int affected = reportMapper.handleByItemId(
                dto.getItemId(), targetStatus, result, adminId, LocalDateTime.now());
        if (affected == 0) {
            // 可能是别人刚处理过，或者这个商品的举报全都是历史记录
            throw new BusinessException(ResultCode.BAD_REQUEST,
                    "这件商品没有待处理的举报，可能已被处理");
        }

        log.info("举报处置完成：itemId={}, action={}, 影响 {} 条举报",
                dto.getItemId(), action, affected);
    }
}
