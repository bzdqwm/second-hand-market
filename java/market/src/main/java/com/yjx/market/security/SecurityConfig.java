package com.yjx.market.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.yjx.market.common.result.Result;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.common.util.JwtUtil;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

import java.io.IOException;

@Configuration
@EnableWebSecurity
@RequiredArgsConstructor
public class SecurityConfig {

    private final JwtUtil jwtUtil;
    private final ObjectMapper objectMapper;
    /** Step 20：封禁检查。过滤器里要查用户状态，所以得注入进来 */
    private final UserGuard userGuard;

    @Value("${jwt.header}")
    private String headerName;

    @Value("${jwt.prefix}")
    private String prefix;

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {

        JwtAuthenticationFilter jwtFilter =
                new JwtAuthenticationFilter(jwtUtil, headerName, prefix, userGuard);

        http
                .cors(Customizer.withDefaults())
                .csrf(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                // 不创建 session：每个请求都靠 token 自带身份
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(reg -> reg
                        // 【关键】放行 ASYNC / ERROR 分发类型。
                        //
                        // 为什么必须加：SSE（SseEmitter）结束时容器会做一次「异步二次分发」，
                        // 请求会重新走一遍过滤器链。但 SecurityContextHolderFilter 默认
                        // 不把 SecurityContext 传播到异步线程，到了这一步就变成「匿名请求」，
                        // 于是本来已经登录过的请求被判成 403 —— 报错是
                        // AuthorizationDeniedException，而且因为响应头已经发出去了，
                        // 浏览器那边只看到「连接已关闭」，完全猜不到发生了鉴权问题。
                        //
                        // 放行安全吗：安全。ASYNC 只是同一个请求的后续阶段，
                        // 原始请求进来时已经完整鉴权过一次了，这里不是新的入口。
                        .dispatcherTypeMatchers(
                                jakarta.servlet.DispatcherType.ASYNC,
                                jakarta.servlet.DispatcherType.ERROR).permitAll()
                        // 浏览器跨域预检请求必须放行，否则前端所有跨域请求都会失败
                        .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                        // 登录注册：还没 token，必须公开
                        .requestMatchers("/api/auth/**").permitAll()
                        // 探活与类目：公开
                        .requestMatchers("/api/ping", "/api/ping-ai").permitAll()
                        .requestMatchers("/api/category/**").permitAll()
                        // 接口文档：公开
                        .requestMatchers("/doc.html", "/webjars/**",
                                "/v3/api-docs/**", "/swagger-ui/**", "/favicon.ico").permitAll()
                        // 我发布的：必须登录（必须写在 /api/item/* 之前，否则会被当游客放行）
                        .requestMatchers(HttpMethod.GET, "/api/item/mine").authenticated()
                        // 游客白名单：商品列表 / 详情只读
                        .requestMatchers(HttpMethod.GET, "/api/item/list", "/api/item/*").permitAll()
                        // AI 类目识别：发布页要用，游客也可能预览，公开
                        .requestMatchers(HttpMethod.POST, "/api/ai/category").permitAll()
                        // WebSocket 握手：这里必须放行，但【不代表没有鉴权】——
                        // Security 的过滤器链只管 HTTP，升级成 WebSocket 后的帧它管不到。
                        // 真正的 token 校验在 JwtHandshakeInterceptor 里，验不过直接拒绝握手。
                        .requestMatchers("/ws/**").permitAll()
                        // 管理后台：必须 ADMIN
                        .requestMatchers("/api/admin/**").hasRole("ADMIN")
                        // 其余全部需要登录
                        .anyRequest().authenticated())
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint(this::onUnauthenticated)   // 401：没登录
                        .accessDeniedHandler(this::onForbidden))            // 403：登录了但没权限
                .addFilterBefore(jwtFilter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }

    /** 未登录 / token 无效 */
    private void onUnauthenticated(HttpServletRequest req, HttpServletResponse res,
                                   AuthenticationException e) throws IOException {
        writeJson(res, ResultCode.UNAUTHORIZED, "未登录或登录已过期");
    }

    /** 已登录但权限不够 */
    private void onForbidden(HttpServletRequest req, HttpServletResponse res,
                             AccessDeniedException e) throws IOException {
        writeJson(res, ResultCode.FORBIDDEN, "没有权限访问该资源");
    }

    /** 按项目约定返回：HTTP 恒 200，业务码看 code */
    private void writeJson(HttpServletResponse res, ResultCode rc, String msg) throws IOException {
        res.setStatus(HttpServletResponse.SC_OK);
        res.setContentType("application/json;charset=UTF-8");
        res.getWriter().write(objectMapper.writeValueAsString(Result.fail(rc, msg)));
    }
}