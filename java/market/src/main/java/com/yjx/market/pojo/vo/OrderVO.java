package com.yjx.market.pojo.vo;

import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/**
 * 订单卡片（列表页用）。
 * <p>
 * 把商品快照一起返回：订单列表要显示"买的是什么"，每行再查一次商品表
 * 就是典型的 N+1 查询。
 */
@Data
public class OrderVO {

    private Long orderId;

    private String orderNo;

    /** 订单状态原值：UNPAID / PAID / SHIPPED / COMPLETED / CANCELLED */
    private String status;

    /** 状态中文名，前端不用再维护一份映射 */
    private String statusLabel;

    private BigDecimal amount;

    private LocalDateTime createTime;

    private LocalDateTime payTime;

    private LocalDateTime finishTime;

    // ---- 商品快照 ----
    private Long itemId;

    private String itemTitle;

    /** 商品封面图。可能为空（没传图的老数据） */
    private String itemCover;

    // ---- 双方 ----
    private Long buyerId;

    private String buyerNickname;

    private Long sellerId;

    private String sellerNickname;

    // ---- 收货信息（卖家发货要用，买家自己也要能回看） ----
    private String receiverName;

    private String receiverPhone;

    private String receiverAddress;

    private String buyerNote;

    /**
     * 当前用户在this订单里的角色：BUYER / SELLER。
     * 前端按它决定显示「付款/取消」还是「发货」——不用自己比对 id。
     */
    private String myRole;
}