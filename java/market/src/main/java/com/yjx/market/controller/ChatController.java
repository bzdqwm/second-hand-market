package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.ChatOpenDTO;
import com.yjx.market.pojo.dto.ChatSendDTO;
import com.yjx.market.pojo.vo.ChatMessageVO;
import com.yjx.market.pojo.vo.ChatSessionVO;
import com.yjx.market.service.ChatService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 聊天接口（REST 部分）。
 * <p>
 * <b>这些接口不是「WebSocket 的备胎」，而是必须存在的：</b>
 * WebSocket 只负责「让对方立刻看到」，而「打开会话」「翻历史」「进页面看有没有新消息」
 * 这些都是一问一答，用 REST 更自然。断线重连后也是靠 {@code afterId} 把漏掉的消息补回来。
 * <p>
 * 所有接口的当前用户都从 token 取（{@link SecurityUtil#getCurrentUserId()}），
 * <b>绝不由前端传 userId</b>，否则任何人都能冒充别人收发消息。
 */
@RestController
@RequestMapping("/api/chat")
@RequiredArgsConstructor
public class ChatController {

    private final ChatService chatService;

    /**
     * 打开或复用某件商品的会话。
     * <p>
     * 前端在商品详情页点「联系卖家」时调它，返回值就是会话 id，
     * 之后拉历史、发消息都用这个 id。
     */
    @PostMapping("/session")
    public Result<Long> openSession(@Valid @RequestBody ChatOpenDTO dto) {
        return Result.ok(chatService.openSession(SecurityUtil.getCurrentUserId(), dto.getItemId()));
    }

    /** 我的会话列表：买家身份和卖家身份的会话都在这一个列表里 */
    @GetMapping("/session/list")
    public Result<List<ChatSessionVO>> listSessions() {
        return Result.ok(chatService.listSessions(SecurityUtil.getCurrentUserId()));
    }

    /**
     * 拉历史消息。
     *
     * @param afterId 只取 id 大于它的消息。首屏不传，断线重连时传本地最大的 id
     */
    @GetMapping("/{id}/messages")
    public Result<List<ChatMessageVO>> listMessages(@PathVariable("id") Long sessionId,
                                                    @RequestParam(value = "afterId", required = false) Long afterId,
                                                    @RequestParam(value = "limit", defaultValue = "30") int limit) {
        return Result.ok(chatService.listMessages(
                SecurityUtil.getCurrentUserId(), sessionId, afterId, limit));
    }

    /** 发一条消息（WebSocket 推送之外的兜底通道，也是前端首次发送的路径） */
    @PostMapping("/{id}/messages")
    public Result<ChatMessageVO> send(@PathVariable("id") Long sessionId,
                                      @Valid @RequestBody ChatSendDTO dto) {
        return Result.ok(chatService.send(SecurityUtil.getCurrentUserId(), sessionId, dto));
    }

    /** 把会话里别人发给我的消息标为已读，清掉红点 */
    @PostMapping("/{id}/read")
    public Result<Void> markRead(@PathVariable("id") Long sessionId) {
        chatService.markRead(SecurityUtil.getCurrentUserId(), sessionId);
        return Result.ok();
    }
}
