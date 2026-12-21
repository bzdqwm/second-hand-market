package com.yjx.market.common.chat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.yjx.market.pojo.dto.ChatSendDTO;
import com.yjx.market.pojo.vo.ChatMessageVO;
import com.yjx.market.service.ChatService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import java.util.Map;

/**
 * 聊天 WebSocket 处理器。
 * <p>
 * 客户端连上之后，发过来的每帧都是这个形状：
 * <pre>
 * { "sessionId": 12, "content": "在吗", "clientMsgId": "uuid-xxx" }
 * </pre>
 * 服务端处理后，把 {@code ChatMessageVO} 推给对端（对方不在线就只落库）。
 * <p>
 * <b>注意这里没有「写库」逻辑</b>，全部委托给 {@link ChatService#send}——
 * 这样 REST 发和 WebSocket 发走的是同一条链路，不会出现
 * 「网页里发的消息记不住、接口发的记得住」这种不一致。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class ChatWebSocketHandler extends TextWebSocketHandler {

    private final ChatService chatService;
    private final OnlineUserRegistry onlineRegistry;
    private final ObjectMapper objectMapper;

    @Override
    public void afterConnectionEstablished(WebSocketSession session) {
        Long userId = userIdOf(session);
        if (userId != null) {
            onlineRegistry.register(userId, session);
        }
    }

    @Override
    protected void handleTextMessage(WebSocketSession session, TextMessage message) {
        Long userId = userIdOf(session);
        if (userId == null) {
            // 理论上不会发生：握手拦截器已经把 userId 放进 attributes 了
            safeSend(session, error("未认证，请重新登录"));
            return;
        }

        ChatSendDTO dto;
        Long sessionId;
        try {
            Map<?, ?> payload = objectMapper.readValue(message.getPayload(), Map.class);
            Object sid = payload.get("sessionId");
            if (sid == null) {
                safeSend(session, error("缺少 sessionId"));
                return;
            }
            sessionId = Long.valueOf(String.valueOf(sid));

            dto = new ChatSendDTO();
            dto.setContent(payload.get("content") == null ? "" : String.valueOf(payload.get("content")));
            dto.setClientMsgId(payload.get("clientMsgId") == null
                    ? "" : String.valueOf(payload.get("clientMsgId")));
        } catch (Exception e) {
            log.warn("WebSocket 消息格式错误：{}", e.getMessage());
            safeSend(session, error("消息格式错误"));
            return;
        }

        if (dto.getContent().isBlank() || dto.getClientMsgId().isBlank()) {
            safeSend(session, error("消息内容和幂等键都不能为空"));
            return;
        }

        try {
            // 落库 + 推送给对端，全在这里面
            ChatMessageVO vo = chatService.send(userId, sessionId, dto);
            // 回执给发送方自己：告诉他「存好了」，顺便带上 flagged 让他看到提示
            safeSend(session, objectMapper.writeValueAsString(Map.of(
                    "type", "SENT",
                    "data", vo)));
        } catch (Exception e) {
            // 任何异常都要回给前端，否则发送方会一直转圈不知道发生了什么
            log.warn("WebSocket 发送消息失败：userId={}, sessionId={}", userId, sessionId, e);
            safeSend(session, error(e.getMessage() == null ? "发送失败" : e.getMessage()));
        }
    }

    @Override
    public void afterConnectionClosed(WebSocketSession session, CloseStatus status) {
        Long userId = userIdOf(session);
        if (userId != null) {
            onlineRegistry.unregister(userId, session);
        }
    }

    @Override
    public void handleTransportError(WebSocketSession session, Throwable exception) {
        log.warn("WebSocket 传输异常：{}", exception.getMessage());
    }

    private Long userIdOf(WebSocketSession session) {
        Object v = session.getAttributes().get(JwtHandshakeInterceptor.ATTR_USER_ID);
        return v instanceof Long id ? id : null;
    }

    /** 写失败只记日志，不能让异常冒到框架层把连接搞断 */
    private void safeSend(WebSocketSession session, String json) {
        if (!session.isOpen()) {
            return;
        }
        try {
            session.sendMessage(new TextMessage(json));
        } catch (Exception e) {
            log.debug("回执发送失败：{}", e.getMessage());
        }
    }

    private String error(String msg) {
        try {
            return objectMapper.writeValueAsString(Map.of("type", "ERROR", "message", msg));
        } catch (Exception e) {
            return "{\"type\":\"ERROR\",\"message\":\"unknown\"}";
        }
    }
}
