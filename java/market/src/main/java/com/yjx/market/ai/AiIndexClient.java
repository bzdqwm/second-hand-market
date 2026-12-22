package com.yjx.market.ai;

import com.yjx.market.common.exception.AiUnavailableException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 调 Python 的 /ai/index 建向量索引。
 * <p>
 * 降级策略（Step 12）：吞掉异常，只记 WARN。
 * 索引失败只意味着「语义搜不到这件商品」，商品照常在售、关键词搜索仍有效。
 * 为一个旁路功能抛异常把上架事务搞挂，属于本末倒置。
 * <p>
 * 走 {@code postSlow}（60s）：后台任务，没人等，值得多等一会儿。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class AiIndexClient {

    private final AiGateway aiGateway;

    /**
     * 给单个商品建索引（幂等：Python 侧是 upsert，重复调没问题）。
     *
     * <p><b>price / status / categoryId 不是可选的装饰</b>：
     * item_vec 里这三列一旦为 NULL，参考价统计（price IS NOT NULL 过滤）
     * 和智能找货的预算过滤、价位分档就全部失效。所以只要拿得到就必须传。
     */
    public void indexItem(Long itemId, String title, String description,
                          java.math.BigDecimal price, Long categoryId, String status) {
        // 用 HashMap 而不是 Map.of：Map.of 不允许 null 值，description 可能是 null
        Map<String, Object> item = new HashMap<>();
        item.put("itemId", itemId);
        item.put("title", title);
        item.put("description", description);
        // price 用 double 传给 Python：Pydantic 那侧声明的就是 float
        item.put("price", price == null ? null : price.doubleValue());
        item.put("categoryId", categoryId);
        item.put("status", status);

        Map<String, Object> body = new HashMap<>();
        body.put("mode", "one");
        body.put("items", List.of(item));

        try {
            String resp = aiGateway.postSlow(AiCallType.INDEX, itemId, "/ai/index", body, String.class);
            log.info("商品向量索引已触发：itemId={}, resp={}", itemId, resp);
        } catch (AiUnavailableException e) {
            // 记 warn 不记 error：这是可容忍的降级，不该触发告警
            log.warn("商品向量索引失败（不影响上架）：itemId={}, err={}", itemId, e.getMessage());
        }
    }
}