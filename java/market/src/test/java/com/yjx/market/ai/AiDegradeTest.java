package com.yjx.market.ai;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.yjx.market.mapper.AiCallLogMapper;
import com.yjx.market.pojo.dto.AiCategoryDTO;
import com.yjx.market.pojo.entity.AiCallLog;
import com.yjx.market.pojo.vo.AiCategoryVO;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Step 12 的降级契约测试：Python 不可用时，系统必须照常可用。
 * <p>
 * 把 base-url 指到一个没人监听的端口（8999），模拟「Python 进程挂了」。
 * 这里不测「结果好不好」，只测三件事：
 * <ol>
 *   <li>类目识别返回 null，不抛异常（前端才能静默）</li>
 *   <li>建索引不抛异常（不能把上架搞挂）</li>
 *   <li>失败会落进 ai_call_log，status=FAIL 且 retry_count=1</li>
 * </ol>
 */
@SpringBootTest(properties = "ai.python.base-url=http://127.0.0.1:8999")
class AiDegradeTest {

    @Autowired
    private AiCategoryClient aiCategoryClient;

    @Autowired
    private AiIndexClient aiIndexClient;

    @Autowired
    private AiCallLogMapper aiCallLogMapper;

    @Test
    void categoryFallsBackToNullWhenPythonDown() {
        AiCategoryDTO dto = new AiCategoryDTO();
        dto.setTitle("iPad 2019 95新 无划痕");

        AiCategoryVO result = aiCategoryClient.recognize(dto);

        assertNull(result, "AI 不可用时类目识别应返回 null，而不是抛异常");
    }

    @Test
    void indexingDoesNotThrowWhenPythonDown() {
        // Step 19 给 indexItem 加了 price / categoryId / status 三个参数
        // （向量库要按这些字段做预算和类目过滤），测试这里跟着补齐
        assertDoesNotThrow(
                () -> aiIndexClient.indexItem(999999L, "测试商品", "测试描述",
                        new java.math.BigDecimal("100.00"), 2L, "ON_SALE"),
                "建索引失败不能把上架流程搞挂");
    }

    @Test
    void failuresAreRecordedInAiCallLog() {
        long before = aiCallLogMapper.selectCount(
                new QueryWrapper<AiCallLog>().eq("status", "FAIL"));

        AiCategoryDTO dto = new AiCategoryDTO();
        dto.setTitle("iPhone 13 128G");
        aiCategoryClient.recognize(dto);

        long after = aiCallLogMapper.selectCount(
                new QueryWrapper<AiCallLog>().eq("status", "FAIL"));

        assertTrue(after > before, "降级必须在 ai_call_log 里留一条 FAIL，否则失败率无从统计");

        AiCallLog row = aiCallLogMapper.selectList(
                new QueryWrapper<AiCallLog>().eq("status", "FAIL")
                        .orderByDesc("id").last("limit 1")).get(0);

        assertTrue(row.getRetryCount() != null && row.getRetryCount() == 1,
                "应该是「尝试 2 次」，即 retry_count=1");
        assertTrue(row.getCostMs() != null && row.getCostMs() >= 0, "耗时要落库");
        assertTrue(row.getErrorMsg() != null && !row.getErrorMsg().isBlank(), "失败原因要落库");
    }
}