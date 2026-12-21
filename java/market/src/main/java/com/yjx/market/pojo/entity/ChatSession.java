package com.yjx.market.pojo.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 聊天会话：一个商品 + 一个买家 = 一段对话。
 * <p>
 * <b>为什么按商品建会话，而不是按「两个人」建：</b>
 * 买家可能同时问同一个卖家的三件货。如果按人建，三件货的对话全糊在一个窗口里，
 * 卖家分不清对方在问哪件、买家自己也找不到上下文。按商品建，
 * 点开某件货的聊天就只看这件货，和闲鱼的交互一致。
 * <p>
 * <b>为什么唯一键是 (item_id, buyer_id)：</b>
 * 一件商品只有一个卖家，商品 id + 买家 id 已经能唯一确定一段对话。
 * {@code seller_id} 仍然存着，是冗余字段——查「我的会话」时不用 join 商品表。
 */
@Data
@TableName("chat_session")
public class ChatSession {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 商品 ID */
    private Long itemId;

    /** 买家 ID */
    private Long buyerId;

    /** 卖家 ID（冗余，避免每次查会话都 join item） */
    private Long sellerId;

    /**
     * 最后一条消息摘要。
     * <p>
     * 冗余存这个字段是为了会话列表：不存的话，列表里每个会话都要子查询
     * 「取这个会话的最后一条消息」，用 GROUP BY + 窗口函数才能写出来，又慢又难读。
     */
    private String lastMsgContent;

    /** 最后一条消息时间，会话列表按它倒序排（最近聊过的在最上面） */
    private LocalDateTime lastMsgTime;

    private LocalDateTime createTime;
}
