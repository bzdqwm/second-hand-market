package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.pojo.dto.AiCategoryDTO;
import com.yjx.market.pojo.vo.AiCategoryVO;
import com.yjx.market.ai.AiCategoryClient;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
@RequiredArgsConstructor
public class AiController {

    private final AiCategoryClient aiCategoryClient;

    /** 根据标题猜类目。发布页输入标题时调。 */
    @PostMapping("/category")
    public Result<AiCategoryVO> category(@Valid @RequestBody AiCategoryDTO dto) {
        // AI 不可用时 recognize 返回 null，这里仍返回 200 + data:null，
        // 前端按「没有建议」处理、不弹错误框（Step 12 的降级口径）
        return Result.ok(aiCategoryClient.recognize(dto));
    }
}