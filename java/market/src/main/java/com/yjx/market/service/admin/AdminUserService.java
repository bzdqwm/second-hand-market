package com.yjx.market.service.admin;

import com.yjx.market.pojo.vo.AdminUserVO;
import com.yjx.market.pojo.vo.PageVO;

/**
 * 管理端用户管理（Step 20）。
 */
public interface AdminUserService {

    /**
     * 用户列表。
     *
     * @param keyword 按用户名 / 昵称模糊搜，null 或空串表示不筛
     * @param status  1 正常 / 0 封禁，null 表示不筛
     */
    PageVO<AdminUserVO> list(String keyword, Integer status, long page, long size);

    /**
     * 封禁用户。
     * <p>
     * 副作用：把他名下所有 {@code ON_SALE} 的商品批量下架
     * （{@code LOCKED} 的不动，订单在途）。
     *
     * @throws com.yjx.market.common.exception.BusinessException 封自己 / 封管理员 时抛 400
     */
    void ban(Long adminId, Long userId);

    /**
     * 解封用户。
     * <p>
     * <b>不恢复商品</b>：封禁时下架的、以及封禁前就下架的，都要卖家自己重新提交审核。
     * 封禁通常意味着商品本身也有问题，自动恢复等于把问题商品重新放回货架。
     */
    void unban(Long adminId, Long userId);
}
