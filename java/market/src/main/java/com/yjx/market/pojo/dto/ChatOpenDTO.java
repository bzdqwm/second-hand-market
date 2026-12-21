package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 打开（或复用）某件商品的聊天会话。
 * <p>
 * 前端在详情页点「联系卖家」时只需要传商品 id，买家身份从 token 里取——
 * <b>绝不能由前端传 buyer_id</b>，否则任何人都能冒充别人开会话。
 */
@Data
public class ChatOpenDTO {

    @NotNull(message = "商品 ID 不能为空")
    private Long itemId;
}
