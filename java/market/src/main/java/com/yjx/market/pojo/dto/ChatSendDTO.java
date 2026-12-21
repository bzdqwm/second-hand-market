package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 发一条消息。
 * <p>
 * 走 REST 发（WebSocket 断了、或前端还没接实时推送时的兜底通道）。
 */
@Data
public class ChatSendDTO {

    @NotBlank(message = "消息内容不能为空")
    @Size(max = 1000, message = "单条消息最多 1000 字")
    private String content;

    /**
     * 前端生成的幂等键（UUID）。
     * <p>
     * 必填。用户双击发送、或网络超时后重试时，前端<b>复用同一个值</b>，
     * 后端靠唯一索引挡掉重复，对方不会收到两遍。
     */
    @NotBlank(message = "缺少消息幂等键")
    @Size(max = 64, message = "幂等键过长")
    private String clientMsgId;
}
