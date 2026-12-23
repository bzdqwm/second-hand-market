package com.yjx.market.pojo.vo;

import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 管理端举报列表的一行：**按商品聚合**（Step 20）。
 * <p>
 * 为什么聚合：同一件商品可能被 5 个人举报，管理员要判断的是「这件商品有没有问题」，
 * 不是「这 5 条举报各自怎么处理」。平铺 5 行会让他重复决策 5 次。
 * <p>
 * {@code reportCount} 就是真实举报人数——因为 {@code report} 表里
 * 同一人 3 天内只会有 1 行（去重逻辑见 {@code ReportDedupMapper}）。
 */
@Data
public class AdminReportItemVO {

    /** 商品 ID */
    private Long itemId;

    /** 商品标题 */
    private String title;

    /** 封面缩略图 URL（已签名，可直接展示） */
    private String coverUrl;

    /** 价格 */
    private BigDecimal price;

    /** 商品当前状态：ON_SALE / LOCKED / OFF_SALE / SOLD */
    private String itemStatus;

    /**
     * 这个商品当前能不能被下架。
     * <p>
     * 只有 ON_SALE 是 true。LOCKED（订单在途）为 false —— 强行下架会和
     * OrderService 的状态流转打架，前端据此把「下架」按钮置灰。
     */
    private Boolean canOffSale;

    /** 举报人数 */
    private Integer reportCount;

    /** 最新一条举报的时间 */
    private LocalDateTime latestTime;

    /** 每个举报人说了什么 */
    private List<ReportDetailVO> reports;
}
