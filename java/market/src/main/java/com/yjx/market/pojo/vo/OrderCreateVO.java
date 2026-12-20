package com.yjx.market.pojo.vo;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 下单结果。
 * <p>
 * 只返回前端要用的几个字段。{@code idemKey} 不返回——它是后端去重用的内部标识，
 * 用户认的是 {@code orderNo}。
 */
@Data
public class OrderCreateVO {

    /** 订单主键（后续操作订单用它） */
    private Long orderId;

    /** 订单号，给人看的（客服报单号、页面展示） */
    private String orderNo;

    private Long itemId;

    /** 成交金额，取自商品当前价 */
    private BigDecimal amount;

    /** 订单状态，新建出来固定是 UNPAID */
    private String status;
}