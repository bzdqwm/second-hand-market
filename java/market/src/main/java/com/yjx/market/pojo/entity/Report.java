package com.yjx.market.pojo.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 举报表 report（Step 20）
 * <p>
 * <b>这张表只存历史，永远只增不改</b>——同一个人对同一件商品可以有多行，
 * 只要隔了 3 天以上。所以这里<b>没有唯一索引</b>。
 * <p>
 * 防重复交给 {@code report_dedup}，见 {@link ReportDedup}。
 * 拆两张表的原因：留历史要求「能插多行」，防重复要求「只能有一行」，
 * 同一个表满足不了两个相反的要求。
 */
@Data
@TableName("report")
public class Report {

    /** 状态：待处理 */
    public static final String STATUS_PENDING = "PENDING";
    /** 状态：已处理（举报属实，商品已下架） */
    public static final String STATUS_HANDLED = "HANDLED";
    /** 状态：已忽略（举报不成立） */
    public static final String STATUS_IGNORED = "IGNORED";

    /** 主键 */
    @TableId(type = IdType.AUTO)
    private Long id;

    /** 被举报商品 ID */
    private Long itemId;

    /** 举报人 ID */
    private Long reporterId;

    /** 举报理由 */
    private String reason;

    /** 状态：PENDING / HANDLED / IGNORED */
    private String status;

    /** 处置结果（管理员写的说明） */
    private String handleResult;

    /** 处置人（管理员）ID，未处置为 null */
    private Long handlerId;

    /** 处置时间，未处置为 null */
    private LocalDateTime handleTime;

    /** 举报时间 */
    private LocalDateTime createTime;
}
