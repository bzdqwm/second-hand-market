package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 文案优化请求（Step 16）。
 * <p>
 * 字段名和 Python 侧 {@code /ai/describe} 对齐（title + raw），少一层映射。
 * raw 允许为空：用户可能只填了标题就想让 AI 先起个头。
 */
@Data
public class DescribeDTO {

    @NotBlank(message = "标题不能为空")
    @Size(max = 200, message = "标题最多 200 字")
    private String title;

    /** 用户手写的口语描述，可空 */
    @Size(max = 5000, message = "描述最多 5000 字")
    private String raw;
}