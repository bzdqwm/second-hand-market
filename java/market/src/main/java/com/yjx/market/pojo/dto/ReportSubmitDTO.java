package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 提交举报请求（Step 20）。
 */
@Data
public class ReportSubmitDTO {

    /** 被举报商品 */
    @NotNull(message = "商品 ID 不能为空")
    private Long itemId;

    /**
     * 举报理由。
     * <p>
     * 前端是「选一个预置理由 + 可选补充说明」，两段拼起来不超过 500
     * （和表字段 {@code report.reason VARCHAR(500)} 对齐）。
     */
    @NotBlank(message = "举报理由不能为空")
    @Size(max = 500, message = "举报理由最多 500 字")
    private String reason;
}
