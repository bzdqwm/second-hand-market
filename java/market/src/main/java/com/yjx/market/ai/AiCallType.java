package com.yjx.market.ai;

/**
 * AI 调用场景，落库到 ai_call_log.type。
 * <p>
 * 用枚举而不是字符串常量：写错立刻编译不过，也不会出现 "categroy" 这种脏数据。
 */
public enum AiCallType {
    /** 类目识别 */
    CATEGORY,
    /** 商品向量索引（后台） */
    INDEX,
    /** 内容机审（Step 14 接入） */
    MODERATE,
    /** 文案优化（Step 16 接入，流式） */
    DESCRIBE,
    /** 智能找货（Step 19 接入，流式） */
    GUIDE
}