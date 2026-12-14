package com.yjx.market.service.audit;

import java.math.BigDecimal;
import java.util.List;

/**
 * 机审结论。对应 audit_record 里的 risk / score / reason / matched_rule_ids / rule_ver 五个字段。
 * <p>
 * risk / score / reason 是「结论本身」；matchedRuleIds / ruleVersion 是「结论的依据」——
 * 光说「高风险」没法回溯，得能说清「因为哪条规则、用的哪一版规则库判的」。
 */
public record AuditResult(RiskLevel risk, BigDecimal score, String reason,
                          List<String> matchedRuleIds, String ruleVersion) {

    /** 紧凑构造器：所有实例都必须过这一道校验 */
    public AuditResult {
        if (risk == null) {
            throw new IllegalArgumentException("risk 不能为空");
        }
        if (score != null
                && (score.compareTo(BigDecimal.ZERO) < 0 || score.compareTo(BigDecimal.ONE) > 0)) {
            throw new IllegalArgumentException("score 必须在 0~1 之间：" + score);
        }
        // 防御性拷贝：record 不可变，但传进来的 List 不是
        matchedRuleIds = matchedRuleIds == null ? List.of() : List.copyOf(matchedRuleIds);
    }

    /**
     * 不带依据的构造：给 Mock 和「服务不可用」这类没有条款可引用的场景用。
     */
    public AuditResult(RiskLevel risk, BigDecimal score, String reason) {
        this(risk, score, reason, List.of(), null);
    }

    /** 是否可以直接上架 */
    public boolean autoPass() {
        return risk.isAutoPass();
    }

    /** matched_rule_ids 落库用：逗号分隔，空列表返回 null（别存空字符串） */
    public String matchedRuleIdsAsText() {
        return matchedRuleIds.isEmpty() ? null : String.join(",", matchedRuleIds);
    }

    public static AuditResult low(String reason) {
        return new AuditResult(RiskLevel.LOW, new BigDecimal("0.05"), reason);
    }

    public static AuditResult high(String reason) {
        return new AuditResult(RiskLevel.HIGH, new BigDecimal("0.95"), reason);
    }
}