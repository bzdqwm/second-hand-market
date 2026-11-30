package com.yjx.market.common.exception;

/**
 * AI 服务不可用（超时 / 连不上 / 5xx）。
 * <p>
 * 单独一个类型，是为了让调用方能精确地「只捕获 AI 故障」并降级，
 * 而不是把参数错误、业务错误也一起吞了。
 * <p>
 * 注意：这个异常抛出时，调用日志已经落库了，调用方不用再记一遍。
 */
public class AiUnavailableException extends RuntimeException {

    public AiUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}