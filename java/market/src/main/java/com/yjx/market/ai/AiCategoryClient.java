package com.yjx.market.ai;

import com.yjx.market.common.exception.AiUnavailableException;
import com.yjx.market.pojo.dto.AiCategoryDTO;
import com.yjx.market.pojo.vo.AiCategoryVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

/**
 * 类目识别：调 Python /ai/category。
 * <p>
 * 降级策略（Step 12）：AI 不可用时返回 null。
 * 类目是「用户本来就能自己选」的字段，AI 只是帮个忙 ——
 * 这时弹错误框反而打断发布。前端拿到 null 就静默不显示提示。
 * <p>
 * 超时 / 重试 / 落库都在 {@link AiGateway} 里，这里只负责「路径 + 降级」。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class AiCategoryClient {

    private final AiGateway aiGateway;

    /**
     * @return 识别结果；AI 不可用时返回 {@code null}（调用方按「无建议」处理）
     */
    public AiCategoryVO recognize(AiCategoryDTO dto) {
        try {
            return aiGateway.post(AiCallType.CATEGORY, null, "/ai/category", dto, AiCategoryVO.class);
        } catch (AiUnavailableException e) {
            // 不抛给用户，也不记 error：这次降级已经写进 ai_call_log 了
            log.warn("类目识别降级（前端不显示 AI 建议）：title={}, err={}", dto.getTitle(), e.getMessage());
            return null;
        }
    }
}