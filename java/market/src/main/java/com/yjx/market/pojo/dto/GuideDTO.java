package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 智能找货请求（Step 19）。
 * <p>
 * 字段名和 Python 侧 {@code /ai/guide} 对齐（query），少一层映射。
 * <p>
 * 为什么限 300 字：找货是一句话需求，不是写作文。
 * 超长输入既费 token，又容易让模型抓不住重点。
 */
@Data
public class GuideDTO {

    @NotBlank(message = "请输入你想找的商品")
    @Size(max = 300, message = "需求描述最多 300 字")
    private String query;
}
