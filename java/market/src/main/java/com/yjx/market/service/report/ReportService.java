package com.yjx.market.service.report;

import com.yjx.market.pojo.dto.ReportSubmitDTO;

/**
 * 举报提交服务（Step 20）。
 */
public interface ReportService {

    /**
     * 提交举报。
     * <p>
     * <b>幂等</b>：同一人对同一件商品，3 天内重复提交不报错、也不写库，
     * 直接返回成功（调用方看到的效果和首次举报一样）。
     *
     * @param reporterId 举报人（当前登录用户）
     * @param dto        举报内容
     * @return 新举报记录 ID；幂等命中时返回 null
     */
    Long submit(Long reporterId, ReportSubmitDTO dto);
}
