package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 管理端处置举报（Step 20）。
 */
@Data
public class AdminReportHandleDTO {

    /** 处置哪件商品的举报。注意不是 reportId —— 一次把该商品所有 PENDING 一起结掉 */
    @NotNull(message = "商品 ID 不能为空")
    private Long itemId;

    /**
     * 处置动作：
     * <ul>
     *   <li>{@code OFF_SALE} —— 举报属实，商品强制下架</li>
     *   <li>{@code IGNORE} —— 举报不成立，只把举报关掉，不动商品</li>
     * </ul>
     */
    @NotBlank(message = "处置动作不能为空")
    private String action;

    /**
     * 处置说明。
     * <p>
     * <b>{@code OFF_SALE} 时必填</b>——这段文字会写进 {@code item.off_sale_reason}，
     * 卖家打开自己的商品详情页就能看到「为什么被下架」。
     * 空字符串会在 Service 里被拒（400），不能靠 {@code @NotBlank} 拦，
     * 因为 {@code IGNORE} 时它是可选的，同一个字段两种规则。
     * <p>
     * {@code IGNORE} 时可选，不传就用默认文案。
     */
    @Size(max = 500, message = "处置说明最多 500 字")
    private String result;
}
