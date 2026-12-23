package com.yjx.market.pojo.entity;

import lombok.Data;

import java.time.LocalDateTime;

/**
 * 举报防重表 report_dedup（Step 20）
 * <p>
 * <b>一个人对一件商品只有一行</b>，主键就是 {@code (item_id, reporter_id)}。
 * 它不存理由、不存状态，只记「最后一次举报时间」，用来判断 3 天窗口。
 * <p>
 * <b>为什么需要这张表</b>：{@code report} 要留历史所以不能加唯一索引，
 * 但防重复又必须有唯一约束。拆开后：
 * <ul>
 *   <li>{@code report_dedup} 负责「谁能写」——主键唯一，并发双击只有一条能进</li>
 *   <li>{@code report} 负责「写过什么」——只增不改，历史全留</li>
 * </ul>
 * <p>
 * 表规模等于「有多少个不重复的举报关系」，不随举报次数膨胀。
 * <p>
 * 注意：这个类<b>不继承 BaseMapper 的实体约定</b>——没有 id 自增主键，
 * 所以表结构里也不写 {@code @TableId}。
 */
@Data
public class ReportDedup {

    /** 被举报商品 */
    private Long itemId;

    /** 举报人 */
    private Long reporterId;

    /** 最后一次举报时间。3 天窗口从这一刻算 */
    private LocalDateTime lastTime;
}
