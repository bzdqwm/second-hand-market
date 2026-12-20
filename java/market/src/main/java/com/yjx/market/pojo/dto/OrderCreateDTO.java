package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 下单入参。
 * <p>
 * <b>注意这里没有金额字段</b>，这是故意的：金额一律以服务端查到的
 * {@code item.price} 为准。如果信任前端传来的价格，改个请求体就能 1 分钱买走一万的东西。
 * <p>
 * 收货信息在下单时就要填齐——二手交易是实物寄送，没有地址和电话，
 * 卖家根本没法发货。与其等付款后再补，不如在点「立即购买」这一步就填完。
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

    @NotBlank(message = "请填写收货人姓名")
    @Size(max = 50, message = "收货人姓名过长")
    private String receiverName;

    @NotBlank(message = "请填写收货电话")
    @Pattern(regexp = "^1[3-9]\\d{9}$", message = "手机号格式不正确")
    private String receiverPhone;

    @NotBlank(message = "请填写收货地址")
    @Size(max = 200, message = "收货地址过长")
    private String receiverAddress;

    /** 选填，比如「周末才能收货」「放门卫」 */
    @Size(max = 200, message = "留言过长")
    private String buyerNote;
}