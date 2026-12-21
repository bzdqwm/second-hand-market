package com.yjx.market.pojo.vo;

import lombok.Data;

import java.time.LocalDateTime;

/**
 * 消息列表里的一条消息。
 * <p>
 * {@code mine} 和 {@code flagTip} 都是后端算好给前端的，
 * 前端不用自己判断「这条是不是我发的」「要不要弹提示」——
 * 判断逻辑放后端，改规则时只改一处。
 */
@Data
public class ChatMessageVO {

    private Long id;

    private Long sessionId;

    private Long senderId;

    private String content;

    /** true = 这条是我发的（前端据此排左右气泡） */
    private boolean mine;

    /** true = 命中引流词，前端要在消息上方弹提示条 */
    private boolean flagged;

    /**
     * 提示文案。只在 {@code flagged=true} 时有值，前端直接显示，不用自己拼。
     * <p>
     * 放后端是为了改文案不用发版前端。
     */
    private String flagTip;

    private boolean read;

    private LocalDateTime createTime;
}
