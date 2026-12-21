package com.yjx.market.common.chat;

import lombok.RequiredArgsConstructor;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

/**
 * WebSocket 端点注册。
 * <p>
 * 只开了一个端点 {@code /ws/chat}，鉴权在 {@link JwtHandshakeInterceptor} 里做。
 * <p>
 * <b>关于 CORS：</b>WebSocket 握手不受浏览器同源策略里「预检请求」那套约束，
 * 但 Spring 仍然会校验 Origin。开发时前端在 5173、后端在 8082，端口不同即跨源，
 * 所以要显式放开。生产环境应该把这里改成具体的域名白名单。
 */
@Configuration
@EnableWebSocket
@RequiredArgsConstructor
public class WebSocketConfig implements WebSocketConfigurer {

    private final ChatWebSocketHandler chatHandler;
    private final JwtHandshakeInterceptor jwtHandshakeInterceptor;

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(chatHandler, "/ws/chat")
                .addInterceptors(jwtHandshakeInterceptor)
                // setAllowedOriginPatterns 而不是 setAllowedOrigins：
                // 前者支持通配，后者在 Spring 6 里不允许 "*"（会直接抛异常）
                .setAllowedOriginPatterns("*");
    }
}
