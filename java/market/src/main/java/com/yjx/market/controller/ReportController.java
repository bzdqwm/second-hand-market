package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.ReportSubmitDTO;
import com.yjx.market.service.report.ReportService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 举报接口（Step 20）。
 * <p>
 * 只有提交一个接口，而且<b>不返回举报 ID</b>——
 * 前端不需要知道自己的举报排第几，也不该知道别人举报过同一件商品。
 */
@RestController
@RequestMapping("/api/report")
@RequiredArgsConstructor
public class ReportController {

    private final ReportService reportService;

    /**
     * 提交举报。
     * <p>
     * 同一人 3 天内重复举报同一件商品：不报错、不写库，返回同样的成功响应。
     * 用户端看不出区别（这是故意的，见设计方案 3.2）。
     */
    @PostMapping
    public Result<Void> submit(@Valid @RequestBody ReportSubmitDTO dto) {
        Long reporterId = SecurityUtil.getCurrentUserId();
        reportService.submit(reporterId, dto);
        return Result.ok();
    }
}
