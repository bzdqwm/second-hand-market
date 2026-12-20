package com.yjx.market.controller;

import com.yjx.market.ai.AiCategoryClient;
import com.yjx.market.ai.AiDescribeClient;
import com.yjx.market.common.exception.AiUnavailableException;
import com.yjx.market.common.result.Result;
import com.yjx.market.pojo.dto.AiCategoryDTO;
import com.yjx.market.pojo.dto.DescribeAcceptedDTO;
import com.yjx.market.pojo.dto.DescribeDTO;
import com.yjx.market.pojo.vo.AiCategoryVO;
import com.yjx.market.service.ai.AiDescribeService;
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

@Slf4j
@RestController
@RequestMapping("/api/ai")
public class AiController {

    /** 流式连接最长活 2 分钟：文案生成 5~15 秒，留足余量，同时防连接泄漏 */
    private static final long STREAM_TIMEOUT_MS = 120_000L;

    private final AiCategoryClient aiCategoryClient;
    private final AiDescribeClient aiDescribeClient;
    private final AiDescribeService aiDescribeService;
    private final TaskExecutor taskExecutor;

    /**
     * 显式构造器，只为了给 taskExecutor 加 @Qualifier。
     * <p>
     * 为什么不继续用 @RequiredArgsConstructor：开了 {@code @EnableScheduling} 之后
     * Spring Boot 会额外自动配置一个 {@code taskScheduler}（它本身也实现了 TaskExecutor），
     * 于是按类型注入 TaskExecutor 会找到两个候选 bean 直接启动失败。
     * Lombok 不会把字段上的 {@code @Qualifier} 复制到构造器参数上（除非配 lombok.config），
     * 与其为一个注解加全局配置，不如这里手写四行。
     */
    public AiController(AiCategoryClient aiCategoryClient,
                        AiDescribeClient aiDescribeClient,
                        AiDescribeService aiDescribeService,
                        @Qualifier("applicationTaskExecutor") TaskExecutor taskExecutor) {
        this.aiCategoryClient = aiCategoryClient;
        this.aiDescribeClient = aiDescribeClient;
        this.aiDescribeService = aiDescribeService;
        this.taskExecutor = taskExecutor;
    }

    /** 根据标题猜类目。发布页输入标题时调。 */
    @PostMapping("/category")
    public Result<AiCategoryVO> category(@Valid @RequestBody AiCategoryDTO dto) {
        // AI 不可用时 recognize 返回 null，这里仍返回 200 + data:null，
        // 前端按「没有建议」处理、不弹错误框（Step 12 的降级口径）
        return Result.ok(aiCategoryClient.recognize(dto));
    }

    /**
     * 文案优化（流式）。SSE 帧格式和 Python 侧一致：
     * <pre>
     * data: {"delta":"一块文本"}
     * data: {"logId":123}          ← 生成结束后补一帧，采纳回写要用
     * data: [DONE]
     * </pre>
     * <p>
     * 为什么用 SseEmitter 而不是普通的返回体：用户点「优化」后要立刻看到字往外冒，
     * 等整段生成完（5~15 秒）再一次性返回的话，按钮点下去毫无反应。
     * <p>
     * 为什么丢到线程池：Controller 方法返回后请求线程就释放了，
     * 而流式推送还在继续往里写——必须占一个后台线程读完 Python 的流。
     */
    @PostMapping("/describe")
    public SseEmitter describe(@Valid @RequestBody DescribeDTO dto) {
        SseEmitter emitter = new SseEmitter(STREAM_TIMEOUT_MS);

        // 前端关页面 / 断网时，要尽快停止读 Python，否则线程会一直读到生成结束
        AtomicBoolean closed = new AtomicBoolean(false);
        emitter.onCompletion(() -> closed.set(true));
        emitter.onTimeout(() -> closed.set(true));
        emitter.onError(e -> closed.set(true));

        taskExecutor.execute(() -> {
            try {
                Long logId = aiDescribeClient.stream(dto.getTitle(), dto.getRaw(), data -> {
                    if (closed.get()) {
                        // 用异常中断 streamPost 的读循环：它会把异常转成 AiUnavailableException
                        throw new IllegalStateException("客户端已断开");
                    }
                    try {
                        emitter.send(SseEmitter.event().data(data));
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                });

                if (closed.get()) {
                    return;
                }
                // 先把 logId 送出去，再发结束标记：前端要拿它去回写采纳
                if (logId != null) {
                    emitter.send(SseEmitter.event().data("{\"logId\":" + logId + "}"));
                }
                emitter.send(SseEmitter.event().data("[DONE]"));
                emitter.complete();

            } catch (AiUnavailableException e) {
                // AI 服务不可用：发一帧错误再结束，让前端能显示「AI 暂不可用」而不是干等
                log.warn("文案优化失败：title={}, err={}", dto.getTitle(), e.getMessage());
                sendErrorAndComplete(emitter, "AI 服务暂不可用，请稍后重试");
            } catch (Exception e) {
                log.warn("文案流式推送中断：title={}, err={}", dto.getTitle(), e.getMessage());
                sendErrorAndComplete(emitter, "生成中断，请重试");
            }
        });

        return emitter;
    }

    /**
     * 采纳回写：把 ai_call_log.accepted 置 1。
     * <p>
     * 不返回任何业务数据——前端只需要知道「记上了没有」。
     */
    @PostMapping("/describe/accepted")
    public Result<Void> describeAccepted(@Valid @RequestBody DescribeAcceptedDTO dto) {
        aiDescribeService.markAccepted(dto.getLogId());
        return Result.ok();
    }

    /** 连接已经可能半死，send 本身也会抛，这里失败就静默走人 */
    private void sendErrorAndComplete(SseEmitter emitter, String message) {
        try {
            emitter.send(SseEmitter.event().data("{\"error\":\"" + message + "\"}"));
        } catch (Exception ignored) {
            // 连错误帧都发不出去，说明前端已经走了，没什么可做的
        }
        try {
            emitter.complete();
        } catch (Exception ignored) {
            // 同上
        }
    }
}