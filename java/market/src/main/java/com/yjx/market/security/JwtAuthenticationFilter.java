package com.yjx.market.security;

import com.yjx.market.common.util.JwtUtil;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.List;

/**
 * JWT 认证过滤器：从请求头取 token，验签通过就把身份放进 SecurityContext。
 * 注意：不加 @Component，由 SecurityConfig 手动 new，避免被 Spring Boot 重复注册。
 * <p>
 * <b>Step 20 加了一道用户状态检查</b>：验签通过不代表这个人现在还能用——
 * 他可能已经被封禁，但手里那个 token 还没过期（有效期 7 天）。
 * 所以放身份进 SecurityContext 之前，先问 {@link UserGuard} 一句。
 * 不合格就不放身份，后续需要登录的接口会由 Security 判成 401。
 */
@Slf4j
@RequiredArgsConstructor
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private final JwtUtil jwtUtil;
    private final String headerName;
    private final String prefix;
    private final UserGuard userGuard;

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain) throws ServletException, IOException {

        String header = request.getHeader(headerName);

        // 只在带了 "Bearer " 前缀时才处理；没带就直接放行，交给后面的授权规则判断
        if (header != null && header.startsWith(prefix)) {
            String token = header.substring(prefix.length());
            Claims claims = jwtUtil.parse(token);

            if (claims != null) {
                Long userId = jwtUtil.getUserId(claims);

                // 【Step 20】封禁检查。
                //
                // 为什么必须在这里查：JWT 无状态，封禁动作没办法让已签发的 token 失效。
                // 不加这一步，一个被封禁的人只要页面不关，还能用旧 token 继续发布、
                // 下单、改资料，最长持续 7 天（jwt.expire = 604800000）。
                //
                // 不放身份 = 这个请求被当成游客。请求本身仍然放行，
                // 是否需要登录交给 authorizeHttpRequests 的规则去判——
                // 公开接口（看商品列表）不受影响，需要登录的一律 401。
                if (userGuard.isActive(userId)) {
                    String role = jwtUtil.getRole(claims);

                    UsernamePasswordAuthenticationToken authentication =
                            new UsernamePasswordAuthenticationToken(
                                    userId,                                        // principal
                                    null,                                          // credentials
                                    List.of(new SimpleGrantedAuthority("ROLE_" + role)));
                    authentication.setDetails(
                            new WebAuthenticationDetailsSource().buildDetails(request));

                    // 放进本次请求的"身份盒子"
                    SecurityContextHolder.getContext().setAuthentication(authentication);

                    log.debug("JWT 认证通过：userId={}, role={}", userId, role);
                } else {
                    log.info("JWT 验签通过但账号已封禁，按游客处理：userId={}, path={}",
                            userId, request.getRequestURI());
                }
            }
        }

        // 无论认证成功与否都要放行——认证失败不在这里拦，
        // 交给 authorizeHttpRequests 的规则决定这个接口需不需要登录
        chain.doFilter(request, response);
    }
}
