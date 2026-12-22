package com.yjx.market.ai;

import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;

/**
 * 智能找货：调 Python /ai/guide（流式）。
 * <p>
 * 这一层只负责拼请求体，超时/落库/异常类型都在 {@link AiGateway}。
 * <p>
 * <b>和文案优化的关键区别：找货必须让 Java 看到 {@code stage=result} 那一帧。</b>
 * Python 不碰 MySQL，它只能告诉我们「命中了哪几个 item_id」；
 * 标题、价格、封面、卖家这些还得 Java 回查后补上。
 * 但透传给前端又是另一回事——所以 Controller 里会「既透传又解析」。
 * <p>
 * <b>为什么没有降级返回值：</b>
 * 找货失败就是失败，不能像类目识别那样静默返回 null（用户点了一句话，
 * 什么都不发生，会以为功能坏了）。失败直接抛，让 SSE 带错误帧结束。
 */
@Slf4j
@Component
public class AiGuideClient {

    private final AiGateway aiGateway;

    public AiGuideClient(AiGateway aiGateway) {
        this.aiGateway = aiGateway;
    }

    /**
     * 流式找货。
     *
     * @param onData 每收到一帧回调一次，参数是 SSE data 里的原始 JSON 字符串
     * @return ai_call_log 主键；落库失败为 null
     */
    public Long stream(String query, Consumer<String> onData) {
        Map<String, Object> body = new HashMap<>();
        body.put("query", query);
        return aiGateway.streamPost(AiCallType.GUIDE, null, "/ai/guide", body, onData);
    }
}
