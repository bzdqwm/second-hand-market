package com.yjx.market.service;

import com.yjx.market.pojo.dto.ChatSendDTO;
import com.yjx.market.pojo.vo.ChatMessageVO;
import com.yjx.market.pojo.vo.ChatSessionVO;

import java.util.List;

/**
 * 买卖双方聊天。
 * <p>
 * 按商品建会话（一个买家对一件货只有一个会话），消息实时性由 WebSocket 负责，
 * 这里只管「会话怎么开、消息怎么存、历史怎么查」。
 */
public interface ChatService {

    /**
     * 打开或复用某件商品的会话。
     * <p>
     * 已经聊过就直接返回原会话 id，不新建——靠 {@code uk_item_buyer} 唯一键保证。
     *
     * @param userId 当前登录用户（买家身份）
     * @param itemId 商品 id
     * @return 会话 id
     */
    Long openSession(Long userId, Long itemId);

    /** 我的会话列表（我买到的 + 我卖出的都在里面），按最近活跃倒序 */
    List<ChatSessionVO> listSessions(Long userId);

    /**
     * 拉历史消息。
     *
     * @param userId    当前用户，用于校验会话归属 + 标记 mine
     * @param sessionId 会话 id
     * @param afterId   只取 id 大于它的消息；传 null 表示取最新一页。
     *                  <b>断线重连时前端带本地最大 id 来补消息</b>，不用重拉全部
     * @param limit     条数上限
     */
    List<ChatMessageVO> listMessages(Long userId, Long sessionId, Long afterId, int limit);

    /**
     * 发一条消息：校验归属 → 检测引流词 → 落库 → 推给对端。
     * <p>
     * <b>顺序不能反</b>：必须先把消息写进数据库，再去推送。
     * 反过来的话，推送成功但落库失败，对方会看到一条刷新就消失的消息。
     *
     * @return 存好的消息（含 flagged / flagTip，前端直接用来渲染）
     */
    ChatMessageVO send(Long userId, Long sessionId, ChatSendDTO dto);

    /** 把会话里别人发给我的消息全标为已读 */
    void markRead(Long userId, Long sessionId);
}
