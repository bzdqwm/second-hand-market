package com.yjx.market.common.chat;

import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.ConcurrentWebSocketSessionDecorator;

import java.util.Collections;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 在线用户表：记着「谁现在连着 WebSocket」，推消息时用它找目标连接。
 * <p>
 * <b>为什么 value 是 Set 而不是单个 session：</b>
 * 同一个用户可能同时开着家里电脑、公司电脑、手机三个页面。
 * 如果只存一个，后登录的会把先登录的覆盖掉——那条连接其实还活着，
 * 但表里找不到了，消息推不过去。这种 bug 极难排查：
 * 日志一切正常、发送成功、用户说「我这边没收到」。
 * <p>
 * <b>为什么用 ConcurrentWebSocketSessionDecorator 包装：</b>
 * 原生 {@link WebSocketSession} 不是线程安全的，两个线程同时往一个连接写
 * 会抛 {@code IllegalStateException: The remote endpoint was in state [TEXT_PARTIAL_WRITING]}。
 * 聊天场景下「A 发消息的同时系统广播」很常见，所以必须包装。
 * <p>
 * <b>这是单机实现。</b>如果将来部署多台服务器，用户 A 连在机器 1、消息从机器 2 发出，
 * 机器 2 的表里没有 A 的连接，就推不到。那时候要把这里换成 Redis Pub/Sub：
 * 发送方 publish 到频道，各机器订阅后推给自己本地连着的用户。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class OnlineUserRegistry {

    /** 单条连接最多缓存 512KB 待发数据，超了就断开——防止慢客户端拖垮内存 */
    private static final int SEND_TIME_LIMIT_MS = 5_000;
    private static final int BUFFER_SIZE_LIMIT = 512 * 1024;

    private final ObjectMapper objectMapper;

    /** userId → 这个人的所有在线连接 */
    private final Map<Long, Set<WebSocketSession>> online = new ConcurrentHashMap<>();

    /** 一条连接建立时登记 */
    public void register(Long userId, WebSocketSession session) {
        WebSocketSession safe = new ConcurrentWebSocketSessionDecorator(
                session, SEND_TIME_LIMIT_MS, BUFFER_SIZE_LIMIT);
        online.computeIfAbsent(userId, k -> ConcurrentHashMap.newKeySet()).add(safe);
        log.debug("WebSocket 上线：userId={}，当前连接数={}", userId, online.get(userId).size());
    }

    /** 一条连接断开时移除 */
    public void unregister(Long userId, WebSocketSession session) {
        Set<WebSocketSession> set = online.get(userId);
        if (set == null) {
            return;
        }
        // 注意：这里比的是「原始 session」，因为 register 时包了一层 Decorator。
        // ConcurrentWebSocketSessionDecorator 提供了 getDelegate() 拿回原始对象。
        set.removeIf(s -> s instanceof ConcurrentWebSocketSessionDecorator d
                ? d.getDelegate() == session
                : s == session);
        if (set.isEmpty()) {
            online.remove(userId);
        }
        log.debug("WebSocket 下线：userId={}", userId);
    }

    /**
     * 推一条消息给某个用户的所有在线连接。
     * <p>
     * 用户不在线时静默返回——消息已经在数据库里了，他下次打开页面
     * 调历史消息接口就能补回来（这就是「离线消息」的真实实现，
     * 不是靠推送，是靠「存着，上线自己拉」）。
     *
     * @return 实际推出去的连接数，0 表示对方不在线
     */
    public int pushTo(Long userId, Object payload) {
        Set<WebSocketSession> sessions = online.get(userId);
        if (sessions == null || sessions.isEmpty()) {
            return 0;
        }
        String json;
        try {
            json = objectMapper.writeValueAsString(payload);
        } catch (Exception e) {
            log.warn("消息序列化失败，放弃推送：userId={}", userId, e);
            return 0;
        }

        int sent = 0;
        for (WebSocketSession s : sessions) {
            if (!s.isOpen()) {
                continue;
            }
            try {
                s.sendMessage(new TextMessage(json));
                sent++;
            } catch (Exception e) {
                // 单个连接写失败不影响其他人，也不该让发送方那笔业务回滚
                log.warn("推送失败：userId={}，原因={}", userId, e.getMessage());
            }
        }
        return sent;
    }

    /** 某人现在是不是在线（调试 / 测试用） */
    public boolean isOnline(Long userId) {
        Set<WebSocketSession> set = online.get(userId);
        return set != null && !set.isEmpty();
    }

    /** 当前在线用户数（调试 / 测试用） */
    public int onlineUserCount() {
        return online.size();
    }

    /** 只读视图，避免外部改到内部结构 */
    public Set<Long> onlineUserIds() {
        return Collections.unmodifiableSet(online.keySet());
    }
}
