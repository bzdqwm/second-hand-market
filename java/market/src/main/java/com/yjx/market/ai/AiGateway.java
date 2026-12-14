package com.yjx.market.ai;

import com.yjx.market.common.exception.AiUnavailableException;
import com.yjx.market.mapper.AiCallLogMapper;
import com.yjx.market.pojo.entity.AiCallLog;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.util.concurrent.TimeoutException;

/**
 * 所有 Java → Python 调用的唯一出口。
 * <p>
 * 以前每个 Client 自己写 try/catch、自己定超时，散在三处；
 * 现在超时、重试、日志、异常类型都在这里，Client 只负责「路径 + 请求体 + 响应类型」。
 * <p>
 * 三件事：
 * <ol>
 *   <li><b>超时</b>：用户链路 3s（pythonRestClient），后台链路 60s（pythonBatchRestClient）</li>
 *   <li><b>重试 1 次</b>：只重试超时 / 连不上 / 5xx；4xx 是契约问题，重试必然还错</li>
 *   <li><b>落库</b>：每次逻辑调用写一行 ai_call_log，含耗时、重试次数、成败、失败原因</li>
 * </ol>
 * 失败一律抛 {@link AiUnavailableException}，由调用方决定降级方式。
 */
@Slf4j
@Component
public class AiGateway {

    /** 失败后最多再试几次；1 表示总计尝试 2 次 */
    private static final int MAX_RETRY = 1;

    /** ai_call_log.error_msg 是 VARCHAR(512)，留点余量 */
    private static final int ERROR_MSG_MAX = 500;

    private final RestClient userClient;
    private final RestClient auditClient;
    private final RestClient batchClient;
    private final AiCallLogMapper aiCallLogMapper;

    /**
     * 显式构造器 + @Qualifier：容器里有三个 RestClient bean，
     * 不点名的话 Spring 不知道注入哪个（会直接启动失败）。
     */
    public AiGateway(@Qualifier("pythonRestClient") RestClient userClient,
                     @Qualifier("pythonAuditRestClient") RestClient auditClient,
                     @Qualifier("pythonBatchRestClient") RestClient batchClient,
                     AiCallLogMapper aiCallLogMapper) {
        this.userClient = userClient;
        this.auditClient = auditClient;
        this.batchClient = batchClient;
        this.aiCallLogMapper = aiCallLogMapper;
    }

    /**
     * 用户链路上的调用（3s 超时）。用户在等结果，超时就该早点告诉他。
     */
    public <T> T post(AiCallType type, Long itemId, String path, Object body, Class<T> responseType) {
        return doPost(type, itemId, path, body, responseType, userClient, MAX_RETRY);
    }

    /**
     * 机审链路的调用（15s 超时，<b>不重试</b>）。
     * <p>
     * 为什么单独一个：机审要等大模型判定 1~5 秒，3 秒的客户端撑不住。
     * 为什么不重试：Python 侧对 LLM 已经重试过一轮了，Java 再重试就是叠加等待；
     * 机审失败的直接后果是「转人工」，多等 15 秒没有任何收益。
     */
    public <T> T postAudit(AiCallType type, Long itemId, String path, Object body, Class<T> responseType) {
        return doPost(type, itemId, path, body, responseType, auditClient, 0);
    }

    /**
     * 后台链路上的调用（60s 超时）。没有人等，别为了 3s 的超时把全量索引切死。
     */
    public <T> T postSlow(AiCallType type, Long itemId, String path, Object body, Class<T> responseType) {
        return doPost(type, itemId, path, body, responseType, batchClient, MAX_RETRY);
    }

    private <T> T doPost(AiCallType type, Long itemId, String path,
                         Object body, Class<T> responseType, RestClient client, int maxRetry) {
        long start = System.currentTimeMillis();
        int attempt = 0;
        Exception last = null;

        while (true) {
            try {
                T result = client.post()
                        .uri(path)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body(body)
                        .retrieve()
                        .body(responseType);

                saveLog(type, itemId, System.currentTimeMillis() - start, attempt, "OK", null);
                return result;

            } catch (RestClientResponseException e) {
                // 4xx：参数不合法 / 路径写错，重试没有意义
                last = e;
                boolean clientError = e.getStatusCode().value() < 500;
                if (clientError || attempt >= maxRetry) {
                    break;
                }
            } catch (Exception e) {
                // 连不上、超时、JSON 解析失败……
                last = e;
                if (attempt >= maxRetry) {
                    break;
                }
            }

            attempt++;
            log.warn("AI 调用失败，第 {} 次重试：type={}, path={}, err={}",
                    attempt, type, path, last.getMessage());
        }

        long cost = System.currentTimeMillis() - start;
        String status = isTimeout(last) ? "TIMEOUT" : "FAIL";
        String err = truncate(last == null ? "unknown" : last.getMessage());
        saveLog(type, itemId, cost, attempt, status, err);

        // 抛给调用方降级：类目 → 前端不显示；索引 → 只记日志；机审 → 转人工
        throw new AiUnavailableException("AI 服务不可用：" + path + "（" + status + "）", last);
    }

    /** 落库失败绝不能影响主流程，所以整段吞掉 */
    private void saveLog(AiCallType type, Long itemId, long costMs,
                         int retryCount, String status, String errorMsg) {
        try {
            AiCallLog row = new AiCallLog();
            row.setType(type.name());
            row.setItemId(itemId);
            row.setCostMs((int) Math.min(costMs, Integer.MAX_VALUE));
            row.setStatus(status);
            row.setRetryCount(retryCount);
            row.setErrorMsg(errorMsg);
            // tokens / grounded / accepted 暂时留空：
            // 现在用的是 embedding，不消耗 token；采纳率等前端回传（Step 15 之后）
            aiCallLogMapper.insert(row);
        } catch (Exception e) {
            log.warn("AI 调用日志落库失败（不影响主流程）：type={}, err={}", type, e.getMessage());
        }
    }

    /**
     * 判断是不是超时。
     * <p>
     * 不能只看最外层异常类型：RestClient 会把底层异常层层包装
     * （ResourceAccessException → IOException → HttpTimeoutException），
     * 所以顺着 cause 链找。
     */
    private boolean isTimeout(Throwable e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof java.net.SocketTimeoutException
                    || t instanceof java.net.http.HttpTimeoutException
                    || t instanceof TimeoutException) {
                return true;
            }
            if (t.getCause() == t) {
                break;
            }
        }
        return false;
    }

    private String truncate(String msg) {
        if (msg == null) {
            return null;
        }
        return msg.length() <= ERROR_MSG_MAX ? msg : msg.substring(0, ERROR_MSG_MAX);
    }
}