package com.yjx.market.service;

import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.vo.OrderCreateVO;
import com.yjx.market.pojo.vo.OrderVO;
import com.yjx.market.pojo.vo.PageVO;

/**
 * 订单业务（Step 17）。
 * <p>
 * 五类操作：下单、付款、发货、收货、取消。
 * 每个动作谁能做、什么状态能做，都由 {@link com.yjx.market.pojo.enums.OrderStatus}
 * 的转移表和服务层的角色校验共同保证。
 */
public interface OrderService {

    /**
     * 下单。
     * <p>
     * 幂等：同一个 {@code idemKey} 无论调多少次，都只产生一笔订单，返回同一份结果。
     */
    OrderCreateVO create(Long buyerId, OrderCreateDTO dto);

    /** 模拟付款：UNPAID → PAID。只有买家能操作 */
    void pay(Long buyerId, Long orderId);

    /** 发货：PAID → SHIPPED。只有卖家能操作 */
    void ship(Long sellerId, Long orderId);

    /** 确认收货：SHIPPED → COMPLETED，同时商品 LOCKED → SOLD。只有买家能操作 */
    void confirm(Long buyerId, Long orderId);

    /** 取消：UNPAID / PAID → CANCELLED，商品 LOCKED → ON_SALE。买卖双方都能操作 */
    void cancel(Long userId, Long orderId);

    /** 我买到的（买家视角） */
    PageVO<OrderVO> myBought(Long buyerId, long page, long size, String status);

    /** 我卖出的（卖家视角） */
    PageVO<OrderVO> mySold(Long sellerId, long page, long size, String status);

    /** 订单详情，只有买卖双方能看 */
    OrderVO detail(Long userId, Long orderId);
}