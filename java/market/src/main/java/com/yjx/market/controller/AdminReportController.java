package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.AdminReportHandleDTO;
import com.yjx.market.pojo.vo.AdminReportItemVO;
import com.yjx.market.pojo.vo.PageVO;
import com.yjx.market.service.report.AdminReportService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

/**
 * 管理端举报处理接口（Step 20）。
 * <p>
 * 整个 {@code /api/admin/**} 已由 SecurityConfig 限定 ADMIN，这里不再重复校验。
 */
@RestController
@RequestMapping("/api/admin/report")
@RequiredArgsConstructor
public class AdminReportController {

    private final AdminReportService adminReportService;

    /**
     * 举报列表（按商品聚合）。
     *
     * @param status PENDING（默认）/ HANDLED / IGNORED
     */
    @GetMapping("/list")
    public Result<PageVO<AdminReportItemVO>> list(
            @RequestParam(value = "status", required = false) String status,
            @RequestParam(value = "page", defaultValue = "1") long page,
            @RequestParam(value = "size", defaultValue = "10") long size) {
        return Result.ok(adminReportService.list(status, page, size));
    }

    /** 处置：{@code action = OFF_SALE} 下架 / {@code IGNORE} 忽略 */
    @PostMapping("/handle")
    public Result<Void> handle(@Valid @RequestBody AdminReportHandleDTO dto) {
        adminReportService.handle(SecurityUtil.getCurrentUserId(), dto);
        return Result.ok();
    }
}
