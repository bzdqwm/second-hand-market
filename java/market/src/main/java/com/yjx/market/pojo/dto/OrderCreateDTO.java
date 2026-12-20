package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 下单入参。
 * <p>
 * <b>注意这里没有金额字段</b>，这是故意的：金额一律以服务端查到的
 * {@code item.price} 为准。如果信任前端传来的价格，改个请求体就能 1 分钱买走一万的东西。
 */
@Data
public class OrderCreateDTO {

    @NotNull(message = "商品 ID 不能为空")
    private Long itemId;

    /**
     * 幂等键，前端在「点击立即购买」那一刻生成一次（UUID），重试时复用同一个。
     * <p>
     * 为什么必须由前端生成：后端生成做不到幂等——每次请求都会是一个新值。
     * 前端拿着同一个 key 重试，数据库才能认出来「这是同一次下单」。
     */
    @NotBlank(message = "幂等键不能为空")
    @Size(max = 64, message = "幂等键过长")
    private String idemKey;
}