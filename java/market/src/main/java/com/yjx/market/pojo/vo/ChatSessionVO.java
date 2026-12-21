package com.yjx.market.pojo.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 会话列表里的一项。
 * <p>
 * 一次性把「对端是谁」「聊的哪件货」「最后一句说了啥」「几个未读」都带出来，
 * 前端拿这个 VO 就能直接渲染列表，不用再补请求。
 */
@Data
public class ChatSessionVO {

    private Long id;

    /** 商品 id，点进会话要能跳回商品详情 */
    private Long itemId;

    private String itemTitle;

    /** 商品封面缩略图（已签名，可直接塞 img src） */
    private String itemCover;

    /** 对端用户 id */
    private Long otherUserId;

    /** 对端昵称 */
    private String otherNickname;

    /** 对端头像 */
    private String otherAvatar;

    /**
     * 我是不是这笔交易的买家（前端可据此显示「卖家」「买家」标签）。
     * <p>
     * 必须显式声明 {@code @JsonProperty}：Lombok 给 {@code boolean iAmBuyer} 生成的 getter
     * 是 {@code isIAmBuyer()}，Jackson 按默认规则会推导成 {@code iamBuyer}
     * （两个连续大写字母的缩写处理规则），和前端预期的 {@code iAmBuyer} 对不上。
     */
    @JsonProperty("iAmBuyer")
    private boolean iAmBuyer;

    private String lastMsgContent;

    private LocalDateTime lastMsgTime;

    /** 我有几条没读 */
    private long unread;
}
