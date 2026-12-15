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

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.function.Consumer;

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
    private final RestClient streamClient;
    private final AiCallLogMapper aiCallLogMapper;

    /**
     * 显式构造器 + @Qualifier：容器里有四个 RestClient bean，
     * 不点名的话 Spring 不知道注入哪个（会直接启动失败）。
     */
    public AiGateway(@Qualifier("pythonRestClient") RestClient userClient,
                     @Qualifier("pythonAuditRestClient") RestClient auditClient,
                     @Qualifier("pythonBatchRestClient") RestClient batchClient,
                     @Qualifier("pythonStreamRestClient") RestClient streamClient,
                     AiCallLogMapper aiCallLogMapper) {
        this.userClient = userClient;
        this.auditClient = auditClient;
        this.batchClient = batchClient;
        this.streamClient = streamClient;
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

    /**
     * 流式链路上的调用（读超时 120s）。回调式：每收到一个 <b>数据帧</b> 就回调一次。
     * <p>
     * 为什么单独写而不复用 {@link #doPost}：
     * <ul>
     *   <li>doPost 用 {@code .retrieve().body(Class)}，那是「等整个响应体到齐再反序列化」，
     *       流式响应永远等不到头；</li>
     *   <li>重试语义也不一样——重试流式请求会让用户看到前半段重复两遍，宁可让他重点一次。</li>
     * </ul>
     * 传出去的是 <b>SSE 里 data: 后面的原始字符串</b>（一般是 JSON），由调用方决定怎么用。
     * {@code [DONE]} 是结束标记，不会回调，也不会往下传。
     *
     * @return 这次调用的 ai_call_log 主键；落库失败返回 null（采纳率统计要它）
     */
    public Long streamPost(AiCallType type, Long itemId, String path, Object body,
                           Consumer<String> onData) {
        long start = System.currentTimeMillis();
        try {
            streamClient.post()
                    .uri(path)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body)
                    .exchange((req, res) -> {
                        // 注意：exchange 的返回值我们不关心，只要副作用（逐帧回调）
                        readSse(res.getBody(), onData);
                        return null;
                    });
            return saveLog(type, itemId, System.currentTimeMillis() - start, 0, "OK", null);
        } catch (Exception e) {
            String status = isTimeout(e) ? "TIMEOUT" : "FAIL";
            String err = truncate(e.getMessage());
            saveLog(type, itemId, System.currentTimeMillis() - start, 0, status, err);
            throw new AiUnavailableException("AI 流式调用失败：" + path + "（" + status + "）", e);
        }
    }

    /**
     * 逐行解析 SSE。
     * <p>
     * 只认 {@code data:} 开头的行，其余（注释行、event/id 字段、空行）一律跳过。
     * 这是 SSE 规范允许的最小实现——Python 那边只发了 data 帧，没必要写全解析器。
     */
    private void readSse(InputStream in, Consumer<String> onData) throws IOException {
        if (in == null) {
            return;
        }
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.startsWith("data:")) {
                    continue;
                }
                String data = line.substring(5).trim();
                if (data.isEmpty()) {
                    continue;
                }
                if ("[DONE]".equals(data)) {
                    return;
                }
                onData.accept(data);
            }
        }
    }

    /**
     * 落库失败绝不能影响主流程，所以整段吞掉
     *
     * @return 新行主键；失败返回 null。文案优化的「采纳回写」要靠它定位是哪一次调用
     */
    private Long saveLog(AiCallType type, Long itemId, long costMs,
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
            // 现在用的是 embedding，不消耗 token；采纳率等前端回传（Step 16 之后）
            aiCallLogMapper.insert(row);
            // MyBatis-Plus 的 insert 会把自增主键回填到实体上
            return row.getId();
        } catch (Exception e) {
            log.warn("AI 调用日志落库失败（不影响主流程）：type={}, err={}", type, e.getMessage());
            return null;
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