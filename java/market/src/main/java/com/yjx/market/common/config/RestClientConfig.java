package com.yjx.market.common.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import java.net.http.HttpClient;
import java.time.Duration;

/**
 * Java 调 Python 的 HTTP 客户端。
 * <p>
 * 两个 bean，按「调用方在不在等」区分：
 * <ul>
 *   <li>{@code pythonRestClient}（读 3s）：用户链路 —— 类目识别、机审，用户盯着屏幕等结果</li>
 *   <li>{@code pythonBatchRestClient}（读 60s）：后台链路 —— 向量索引，全量重建可能要几十秒</li>
 * </ul>
 * 只用一个 3s 的话，全量索引必超时；只用一个 60s 的话，Python 卡住会把用户请求线程占 1 分钟。
 */
@Configuration
public class RestClientConfig {

    @Value("${ai.python.base-url}")
    private String pythonBaseUrl;

    /** 用户链路的 RestClient（读超时 3 秒） */
    @Bean
    public RestClient pythonRestClient() {
        return build(Duration.ofSeconds(3));
    }

    /** 后台批量链路的 RestClient（读超时 60 秒） */
    @Bean
    public RestClient pythonBatchRestClient() {
        return build(Duration.ofSeconds(60));
    }

    private RestClient build(Duration readTimeout) {
        // 必须锁死 HTTP/1.1：
        // JDK HttpClient 默认会先发 "Upgrade: h2c" 想升级到 HTTP/2，
        // 而 uvicorn 不支持 h2c 升级，收到这种请求会把 body 丢掉，
        // 结果 FastAPI 报 422 "body Field required"（明明发了 body）。
        HttpClient httpClient = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(httpClient);
        // 读超时：防止 Python 卡住把请求线程一直占着
        factory.setReadTimeout(readTimeout);

        return RestClient.builder()
                .baseUrl(pythonBaseUrl)
                .requestFactory(factory)
                .build();
    }
}