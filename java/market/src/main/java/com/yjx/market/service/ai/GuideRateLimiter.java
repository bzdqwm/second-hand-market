package com.yjx.market.service.ai;

import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * 智能找货的频率限制（Step 19）。
 * <p>
 * 为什么要限：一次找货最多会打 3~6 次联网搜索 + 2~3 次大模型调用，
 * 单次成本在找货这个功能里是最高的那一档。让人连点十下，
 * 既烧钱又更容易触发 Bing 的反爬（实测被封过一次，恢复要等）。
 * <p>
 * <b>算法选固定窗口而不是滑动窗口</b>：
 * 滑动窗口要存每个请求的时间戳（Sorted Set），逻辑和存储都更重；
 * 而找货这个场景对「窗口边界抖动」完全不敏感——
 * 最坏情况是用户在整分钟边界连点 10 次，比预期多 5 次，无所谓。
 * 用 INCR + EXPIRE 两条命令搞定，够用。
 * <p>
 * 这是本项目的 <b>Redis 第一次真正被用到</b>：
 * spring-boot-starter-data-redis 早就加在 pom 里，但一直没配置也没调用。
 * 连接用默认 localhost:6379，所以 yml 里不需要额外配置。
 */
@Slf4j
@Component
public class GuideRateLimiter {

    /** 每 分钟 允许几次。 */
    private static final int LIMIT_PER_MINUTE = 5;

    /** key 前缀，方便在 redis-cli 里一眼认出来。 */
    private static final String KEY_PREFIX = "market:guide:rate:";

    private static final DateTimeFormatter MINUTE =
            DateTimeFormatter.ofPattern("yyyyMMddHHmm");

    private final StringRedisTemplate redis;

    public GuideRateLimiter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    /**
     * 消耗一次配额。
     *
     * @return true 表示放行；false 表示这一分钟已经用完了
     */
    public boolean tryAcquire(Long userId) {
        if (userId == null) {
            // 没登录理论上进不到这里（接口有鉴权），真到了就放行，
            // 不为一个边缘情况把功能挡住
            return true;
        }

        String key = KEY_PREFIX + userId + ":" + LocalDateTime.now().format(MINUTE);

        try {
            Long count = redis.opsForValue().increment(key);
            if (count == null) {
                return true;
            }
            // 第一次访问才设过期。每次设也没问题，但会多一条命令
            if (count == 1L) {
                redis.expire(key, Duration.ofSeconds(70));
            }
            if (count > LIMIT_PER_MINUTE) {
                log.info("找货限流命中：userId={}, count={}", userId, count);
                return false;
            }
            return true;
        } catch (Exception e) {
            // Redis 挂了不能把功能也带走：限流是保护措施，不是业务前提
            log.warn("限流检查失败，按放行处理：userId={}, err={}", userId, e.getMessage());
            return true;
        }
    }

    /** 这一分钟还能用几次（给前端提示用，可选）。 */
    public int remaining(Long userId) {
        if (userId == null) {
            return LIMIT_PER_MINUTE;
        }
        String key = KEY_PREFIX + userId + ":" + LocalDateTime.now().format(MINUTE);
        try {
            String v = redis.opsForValue().get(key);
            int used = v == null ? 0 : Integer.parseInt(v);
            return Math.max(0, LIMIT_PER_MINUTE - used);
        } catch (Exception e) {
            return LIMIT_PER_MINUTE;
        }
    }
}
