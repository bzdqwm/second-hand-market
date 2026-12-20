package com.yjx.market.service;

import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.vo.OrderCreateVO;

/**
 * 订单业务。
 */
public interface OrderService {

    /**
     * 下单。
     * <p>
     * 幂等：同一个 {@code idemKey} 无论调多少次，都只产生一笔订单，返回同一份结果。
     *
     * @param buyerId 当前登录用户
     * @param dto     商品 ID + 幂等键
     * @return 订单信息（首次下单返回新订单，重复提交返回第一次那笔）
     */
    OrderCreateVO create(Long buyerId, OrderCreateDTO dto);
}