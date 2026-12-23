package com.yjx.market.pojo.vo;

import lombok.Data;

import java.time.LocalDateTime;

/**
 * 一条举报的明细（Step 20）。
 * <p>
 * <b>只给管理员看</b>：举报是未经核实的指控，举报人信息不能暴露给卖家，
 * 也不能给其他买家看（会引发跟风举报）。用户端任何接口都不返回这个结构。
 */
@Data
public class ReportDetailVO {

    /** 举报记录 ID */
    private Long id;

    /** 举报人 ID */
    private Long reporterId;

    /** 举报人昵称（不给用户名，避免被拿去搜人） */
    private String reporterName;

    /** 举报理由 */
    private String reason;

    /** 举报时间 */
    private LocalDateTime time;
}
