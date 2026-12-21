package com.yjx.market.common.chat;

import com.yjx.market.common.util.JwtUtil;
import io.jsonwebtoken.Claims;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.WebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;
import org.springframework.web.util.UriComponentsBuilder;

import java.util.Map;

/**
 * WebSocket 握手时的 JWT 校验。
 * <p>
 * <b>为什么不用 Spring Security 的过滤器：</b>Security 只处理普通 HTTP 请求。
 * WebSocket 握手虽然也是 HTTP 升级请求，但一旦升级成功，后续帧就不再走 Security 的过滤器链了。
 * 所以鉴权必须在这里自己做——{@code SecurityConfig} 里对 {@code /ws/**} 放行
 * <b>不等于没有鉴权</b>，真正的校验就是本类。
 * <p>
 * <b>为什么 token 从 query 取：</b>浏览器的 {@code new WebSocket(url)} 只接受一个 URL，
 * 没有第二个参数能放自定义 header。这是浏览器 API 的限制，不是设计得不好。
 * <p>
 * ⚠️ <b>已知风险：</b>放在 URL 里的 token 会进 Nginx / 网关的访问日志。
 * 本地开发无所谓，真上线应该改成「握手后客户端发一帧鉴权消息」或者
 * 「先调 REST 换一个一次性短期 ticket，再拿 ticket 连 WebSocket」。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class JwtHandshakeInterceptor implements HandshakeInterceptor {

    /** 握手成功后，把 userId 塞进 session 的 attributes，后续帧直接用 */
    public static final String ATTR_USER_ID = "userId";

    private final JwtUtil jwtUtil;

    @Override
    public boolean beforeHandshake(ServerHttpRequest request,
                                   ServerHttpResponse response,
                                   WebSocketHandler wsHandler,
                                   Map<String, Object> attributes) {
        String token = UriComponentsBuilder.fromUri(request.getURI())
                .build()
                .getQueryParams()
                .getFirst("token");

        if (token == null || token.isBlank()) {
            log.warn("WebSocket 握手被拒：没带 token，uri={}", request.getURI().getPath());
            return false;   // 返回 false 就是拒绝握手，浏览器会收到 403
        }

        Claims claims = jwtUtil.parse(token);
        if (claims == null) {
            // token 签名不对 / 过期 / 格式错，jwtUtil 内部已记日志
            log.warn("WebSocket 握手被拒：token 无效");
            return false;
        }

        Long userId = jwtUtil.getUserId(claims);
        attributes.put(ATTR_USER_ID, userId);
        log.debug("WebSocket 握手通过：userId={}", userId);
        return true;
    }

    @Override
    public void afterHandshake(ServerHttpRequest request,
                               ServerHttpResponse response,
                               WebSocketHandler wsHandler,
                               Exception exception) {
        // 不需要做什么
    }
}
