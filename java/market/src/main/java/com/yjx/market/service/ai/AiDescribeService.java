package com.yjx.market.service.ai;

import com.yjx.market.mapper.AiCallLogMapper;
import com.yjx.market.pojo.entity.AiCallLog;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

/**
 * 文案优化的业务动作（Step 16）。
 * <p>
 * 目前只有一件事：把「用户点采用了」这个事实写回 ai_call_log。
 * <p>
 * 为什么不直接在 Controller 里调 Mapper：Controller 只管协议（SSE/JSON），
 * 业务语义（采纳率怎么记）放在 service 层，后面加统计接口时有地方落脚。
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AiDescribeService {

    private final AiCallLogMapper aiCallLogMapper;

    /**
     * 标记某次文案生成被采纳。
     * <p>
     * 只把 accepted 置 1，不动别的字段——MyBatis-Plus 的 updateById 默认只更新非 null 字段。
     * logId 不存在或更新 0 行都不报错：前端多点一次「采用」不该弹错误框。
     */
    public void markAccepted(Long logId) {
        if (logId == null) {
            return;
        }
        AiCallLog row = new AiCallLog();
        row.setId(logId);
        row.setAccepted(1);
        int updated = aiCallLogMapper.updateById(row);
        log.info("文案采纳回写：logId={}, 更新 {} 行", logId, updated);
    }
}