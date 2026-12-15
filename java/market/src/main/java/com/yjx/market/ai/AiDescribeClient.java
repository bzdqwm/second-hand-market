package com.yjx.market.ai;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;

/**
 * 文案优化：调 Python /ai/describe（流式）。
 * <p>
 * 这一层只负责「拼请求体 + 声明回调」，超时/落库/异常类型都在 {@link AiGateway}。
 * <p>
 * 和别的 Client 不一样的地方：<b>它没有降级返回值</b>。
 * 类目识别失败可以静默不显示，文案优化失败必须让用户知道——
 * 点完按钮什么都没发生，用户会以为功能坏了，反复点。
 * 所以流式失败直接抛出去，由 Controller 让 SSE 连接带错误结束。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class AiDescribeClient {

    private final AiGateway aiGateway;

    /**
     * @param onData 每收到一帧回调一次，参数是 SSE data 里的原始字符串（JSON）
     * @return ai_call_log 主键；落库失败为 null
     */
    public Long stream(String title, String raw, Consumer<String> onData) {
        Map<String, Object> body = new HashMap<>();
        body.put("title", title);
        // 用 HashMap 而不是 Map.of：raw 可能是 null，Map.of 不允许 null 值
        body.put("raw", raw);

        return aiGateway.streamPost(AiCallType.DESCRIBE, null, "/ai/describe", body, onData);
    }
}