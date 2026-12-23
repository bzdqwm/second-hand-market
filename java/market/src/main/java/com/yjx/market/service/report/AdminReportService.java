package com.yjx.market.service.report;

import com.yjx.market.pojo.dto.AdminReportHandleDTO;
import com.yjx.market.pojo.vo.AdminReportItemVO;
import com.yjx.market.pojo.vo.PageVO;

/**
 * 管理端举报处理（Step 20）。
 */
public interface AdminReportService {

    /**
     * 举报列表，按商品聚合。
     *
     * @param status PENDING（默认，待处理）/ HANDLED / IGNORED
     */
    PageVO<AdminReportItemVO> list(String status, long page, long size);

    /**
     * 处置某件商品的全部待处理举报。
     * <p>
     * {@code OFF_SALE} 会同时把商品下架（商品必须在 ON_SALE，否则报错）；
     * {@code IGNORE} 只关举报，不动商品。
     */
    void handle(Long adminId, AdminReportHandleDTO dto);
}
