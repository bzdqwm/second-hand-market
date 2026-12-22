package com.yjx.market.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.yjx.market.common.exception.AiUnavailableException;
import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.GuideDTO;
import com.yjx.market.service.ai.AiGuideService;
import com.yjx.market.service.ai.GuideRateLimiter;
import jakarta.validation.Valid;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 智能找货（Step 19）。
 * <p>
 * 一个接口两件事：
 * <ul>
 *   <li><b>流式</b>：把 Python 的检索过程（第几步在干嘛）和推荐文案实时推给前端；</li>
 *   <li><b>补齐</b>：流结束后把命中商品的 details 补上，再发一帧 {@code stage=items}。</li>
 * </ul>
 * <p>
 * 为什么 SSE 而不是 WebSocket：这是一次性的单向推送，请求-响应模型就够。
 * 用 WS 得自己处理重连、心跳、鉴权握手，纯属给自己加活。
 */
@Slf4j
@RestController
@RequestMapping("/api/ai")
public class GuideController {

    /** 找货比文案生成慢：联网 + 多轮判断，留 3 分钟。 */
    private static final long STREAM_TIMEOUT_MS = 180_000L;

    private final AiGuideService aiGuideService;
    private final GuideRateLimiter rateLimiter;
    private final ObjectMapper objectMapper;
    private final TaskExecutor taskExecutor;

    /**
     * 显式构造器 + @Qualifier：容器里有两个 TaskExecutor（applicationTaskExecutor 和
     * 自动配置的 taskScheduler），不点名会注入失败。原因同 AiController。
     */
    public GuideController(AiGuideService aiGuideService,
                           GuideRateLimiter rateLimiter,
                           ObjectMapper objectMapper,
                           @Qualifier("applicationTaskExecutor") TaskExecutor taskExecutor) {
        this.aiGuideService = aiGuideService;
        this.rateLimiter = rateLimiter;
        this.objectMapper = objectMapper;
        this.taskExecutor = taskExecutor;
    }

    /**
     * 智能找货：流式。
     * <p>
     * 帧格式（和 Python 侧一致，加上 Java 补的两帧）：
     * <pre>
     * data: {"stage":"parse","data":{...}}
     * data: {"stage":"search","step":1,"data":{...}}
     * data: {"stage":"search","step":4,"data":{...}}
     * data: {"stage":"relax","data":{...}}
     * data: {"stage":"answer","delta":"..."}
     * data: {"stage":"result","data":{"item_ids":[...]}}     ← Python 原样发
     * data: {"stage":"items","data":[{...商品卡片...}]}       ← Java 补的
     * data: [DONE]
     * </pre>
     */
    @PostMapping("/guide")
    public SseEmitter guide(@Valid @RequestBody GuideDTO dto) {
        Long userId = SecurityUtil.getCurrentUserId();

        // 限流：超了直接拒绝，不建流。用普通 JSON 响应而不是 SSE 错误帧——
        // 这种「根本没开始」的场景，前端按普通请求失败处理更自然
        if (!rateLimiter.tryAcquire(userId)) {
            SseEmitter rejected = new SseEmitter(0L);
            try {
                rejected.send(SseEmitter.event().data(
                        json("{\"error\":\"找货太频繁了，歇一分钟再试\"}")));
            } catch (IOException ignored) {
                // 推不出去就算了
            }
            rejected.complete();
            return rejected;
        }

        SseEmitter emitter = new SseEmitter(STREAM_TIMEOUT_MS);

        AtomicBoolean closed = new AtomicBoolean(false);
        emitter.onCompletion(() -> closed.set(true));
        emitter.onTimeout(() -> closed.set(true));
        emitter.onError(e -> closed.set(true));

        taskExecutor.execute(() -> {
            try {
                AiGuideService.GuideOutcome outcome = aiGuideService.stream(dto.getQuery(), frame -> {
                    if (closed.get()) {
                        // 抛异常打断 AiGateway 的读循环，尽早释放线程
                        throw new IllegalStateException("客户端已断开");
                    }
                    try {
                        emitter.send(SseEmitter.event().data(frame));
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                });

                if (closed.get()) {
                    return;
                }

                // 补一帧商品卡片。即使为空数组也要发：
                // 前端据此知道「这次确实没有命中」，而不是「卡片还没到」
                emitter.send(SseEmitter.event().data(
                        json("{\"stage\":\"items\",\"data\":" +
                                objectMapper.writeValueAsString(outcome.items()) + "}")));

                emitter.send(SseEmitter.event().data("[DONE]"));
                emitter.complete();

            } catch (AiUnavailableException e) {
                log.warn("智能找货失败：query={}, err={}", safe(dto.getQuery()), e.getMessage());
                sendError(emitter, "AI 服务暂不可用，找货功能稍后再试");
            } catch (Exception e) {
                log.warn("智能找货中断：query={}, err={}", safe(dto.getQuery()), e.getMessage());
                sendError(emitter, "找货中断，请重试");
            }
        });

        return emitter;
    }

    /** 查询剩余配额。前端输入框旁边可以显示「今天还能问 N 次」。 */
    @PostMapping("/guide/quota")
    public Result<Integer> quota() {
        return Result.ok(rateLimiter.remaining(SecurityUtil.getCurrentUserId()));
    }

    private String json(String raw) {
        return raw;
    }

    private String safe(String s) {
        return s == null ? "" : (s.length() > 50 ? s.substring(0, 50) : s);
    }

    private void sendError(SseEmitter emitter, String message) {
        try {
            emitter.send(SseEmitter.event().data(
                    "{\"error\":\"" + message + "\"}"));
        } catch (Exception ignored) {
            // 连接可能已经死了
        }
        try {
            emitter.complete();
        } catch (Exception ignored) {
            // 同上
        }
    }
}
