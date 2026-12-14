package com.yjx.market.service.audit;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.yjx.market.ai.AiCallType;
import com.yjx.market.ai.AiGateway;
import com.yjx.market.common.exception.AiUnavailableException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 机审真实实现：调 Python 的 {@code POST /ai/moderate}（Step 14）。
 * <p>
 * 和 {@link MockAiAuditClient} 的区别只在「结论从哪来」，对上层完全一样：
 * 都实现 {@link AiAuditClient}，都不抛异常。切换开关是 {@code audit.mode: http}。
 * <p>
 * 为什么这里要重新组装 reason：
 * Python 返回的 reasons 是给排查看的（可能好几条、带技术细节），
 * 而 audit_record.reason 是要展示给审核员的一句话。所以优先用 hits 拼
 * 「因 VI004 · 管制刀具 被拦」，拼不出来才退回 reasons。
 * <p>
 * 失败一律转人工（HIGH）——这是全项目统一的底线：宁可多审，不可放过。
 */
@Slf4j
@Component
@RequiredArgsConstructor
// 注意前缀是 ai.audit 不是 audit：application.yaml 里 audit 缩进在 ai: 下面
@ConditionalOnProperty(prefix = "ai.audit", name = "mode", havingValue = "http")
public class HttpAiAuditClient implements AiAuditClient {

    private static final String MODERATE_PATH = "/ai/moderate";

    /** 与 audit_record.reason VARCHAR(500) 对齐 */
    private static final int REASON_MAX = 500;

    private final AiGateway aiGateway;

    /** 启动时明确宣告一次：日志里能一眼看出用的是真实审核，不是 Mock */
    @jakarta.annotation.PostConstruct
    void init() {
        log.info("【机审】真实实现已启用：调 Python {}（ai.audit.mode=http）", MODERATE_PATH);
    }

    @Override
    public AuditResult moderate(Long itemId, String title, String description) {
        try {
            ModerateResp resp = aiGateway.postAudit(
                    AiCallType.MODERATE, itemId, MODERATE_PATH,
                    new ModerateReq(itemId, title, description), ModerateResp.class);
            return toResult(resp);
        } catch (AiUnavailableException e) {
            // 预期内的降级：AI 不可用 → 转人工。记 warn，别用 error 污染告警
            log.warn("机审服务不可用，已转人工：itemId={}, err={}", itemId, e.getMessage());
            return AuditResult.high("机审服务不可用，已转人工复核");
        } catch (Exception e) {
            log.error("机审调用异常，已转人工：itemId={}", itemId, e);
            return AuditResult.high("机审服务异常，已转人工复核");
        }
    }

    private AuditResult toResult(ModerateResp resp) {
        if (resp == null || resp.risk() == null) {
            return AuditResult.high("机审返回为空，已转人工复核");
        }
        RiskLevel risk = parseRisk(resp.risk());
        return new AuditResult(
                risk,
                resp.score(),
                buildReason(resp, risk),
                resp.matchedRuleIds() == null ? List.of() : resp.matchedRuleIds(),
                resp.ruleVersion());
    }

    /** 未知等级按 HIGH 处理：机器给了个认不出的值，不能当低风险放过去 */
    private RiskLevel parseRisk(String raw) {
        try {
            return RiskLevel.valueOf(raw.trim().toUpperCase());
        } catch (IllegalArgumentException e) {
            log.warn("机审返回了未知风险等级：{}，按高风险处理", raw);
            return RiskLevel.HIGH;
        }
    }

    /**
     * 组装给人看的一句话。
     * <p>
     * ⚠️ 只有「不放行」的结论才能说「因 XX 被拦」。
     * hits 是<b>检索到的候选条款</b>，不是命中的条款——低风险时也会有几条，
     * 那时候说「被拦」就自相矛盾了（PASS + 因 XX 被拦）。低风险走 reasons。
     */
    private String buildReason(ModerateResp resp, RiskLevel risk) {
        if (risk != RiskLevel.LOW && resp.hits() != null && !resp.hits().isEmpty()) {
            String labels = resp.hits().stream()
                    .filter(h -> h.ruleId() != null && !h.ruleId().isBlank())
                    .map(h -> h.title() == null || h.title().isBlank()
                            ? h.ruleId()
                            : h.ruleId() + " · " + h.title())
                    .collect(Collectors.joining("、"));
            if (!labels.isBlank()) {
                return truncate("因 " + labels + " 被拦");
            }
        }
        if (resp.reasons() != null && !resp.reasons().isEmpty()) {
            return truncate(String.join("；", resp.reasons()));
        }
        return resp.suggest() == null || resp.suggest().isBlank()
                ? "机审未给出说明"
                : truncate(resp.suggest());
    }

    /** audit_record.reason 是 VARCHAR(500)，超了会插入失败，先截短 */
    private String truncate(String text) {
        if (text == null) {
            return null;
        }
        return text.length() <= REASON_MAX ? text : text.substring(0, REASON_MAX - 1) + "…";
    }

    // ==================== 与 Python 对齐的 DTO ====================
    // 字段名用 @JsonProperty 显式对齐 snake_case：
    // FastAPI/Pydantic 不会自动把 itemId 认成 item_id，不写注解就会静默丢字段。

    private record ModerateReq(
            @JsonProperty("item_id") Long itemId,
            @JsonProperty("title") String title,
            @JsonProperty("description") String description) {
    }

    private record ModerateResp(
            @JsonProperty("risk") String risk,
            @JsonProperty("score") BigDecimal score,
            @JsonProperty("matched_rule_ids") List<String> matchedRuleIds,
            @JsonProperty("reasons") List<String> reasons,
            @JsonProperty("suggest") String suggest,
            @JsonProperty("layer") String layer,
            @JsonProperty("rule_version") String ruleVersion,
            @JsonProperty("hits") List<RuleHit> hits) {
    }

    private record RuleHit(
            @JsonProperty("rule_id") String ruleId,
            @JsonProperty("title") String title,
            @JsonProperty("level") String level) {
    }
}