package com.yjx.market.pojo.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 聊天消息。
 *
 * @see ChatSession 会话本身的信息
 */
@Data
@TableName("chat_message")
public class ChatMessage {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 所属会话 */
    private Long sessionId;

    /** 发送人 */
    private Long senderId;

    /** 内容，最长 1000 字 */
    private String content;

    /**
     * 前端生成的幂等键。
     * <p>
     * 和下单的 idem_key 是同一个思路：用户双击发送、或网络超时后重试时，
     * 前端复用同一个值，数据库的 {@code uk_client_msg} 唯一索引直接挡掉第二条。
     * 没有它的话，对方会收到两句一模一样的话，还分不清是 bug 还是真的发了两遍。
     */
    private String clientMsgId;

    /**
     * 1 = 内容命中了「微信/wx/QQ/支付宝」这类引流词。
     * <p>
     * <b>按需求只提示不拦截</b>：消息照常存、照常发出去，前端看到这个标记就在
     * 消息上方弹一条「请勿脱离平台私下交易」的提示。为什么不做硬拦截见 ChatService 注释。
     */
    private Integer flagged;

    /** 1 = 对方已读。未读红点靠它算 */
    private Integer isRead;

    private LocalDateTime createTime;
}
