package com.yjx.market.service.report;

import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.common.status.ItemStatus;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.ReportDedupMapper;
import com.yjx.market.mapper.ReportMapper;
import com.yjx.market.pojo.dto.ReportSubmitDTO;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.Report;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.EnumSet;
import java.util.Set;

/**
 * 举报提交实现（Step 20）。
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class ReportServiceImpl implements ReportService {

    /**
     * 哪些状态的商品允许被举报。
     * <p>
     * <b>为什么包含 LOCKED 和 SOLD</b>：这两个状态下商品对买家依然可见，
     * 而且恰恰是最容易出问题的时刻 ——
     * <ul>
     *   <li>{@code LOCKED}：刚下单，可能发现卖家描述造假，得让他能举报</li>
     *   <li>{@code SOLD}：收到货发现不对，但订单已完结，只能举报</li>
     * </ul>
     * <b>为什么排除 OFF_SALE / DRAFT / PENDING_AUDIT / REJECTED</b>：
     * 这些状态商品要么不在货架上、要么根本没人看得见，举报没有意义。
     * <p>
     * 注意「能举报」不等于「能下架」：LOCKED 的举报管理员只能忽略，
     * 因为订单在途（见 ItemStatusMachine 的注释）。
     */
    private static final Set<ItemStatus> REPORTABLE = EnumSet.of(
            ItemStatus.ON_SALE, ItemStatus.LOCKED, ItemStatus.SOLD);

    /** 去重窗口：同一人同一商品，3 天内只记一次 */
    private static final int DEDUP_DAYS = 3;

    private final ItemMapper itemMapper;
    private final ReportMapper reportMapper;
    private final ReportDedupMapper dedupMapper;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long submit(Long reporterId, ReportSubmitDTO dto) {

        // ---------- ① 商品存在且可以举报 ----------
        Item item = itemMapper.selectById(dto.getItemId());
        if (item == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "商品不存在");
        }
        ItemStatus status = ItemStatus.of(item.getStatus());
        if (!REPORTABLE.contains(status)) {
            throw new BusinessException(ResultCode.BAD_REQUEST,
                    String.format("这件商品当前是「%s」，无法举报", status.getLabel()));
        }

        // ---------- ② 不能举报自己 ----------
        if (item.getSellerId().equals(reporterId)) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "不能举报自己发布的商品");
        }

        // ---------- ③ 抢去重位 ----------
        //
        // INSERT IGNORE 是并发安全的：主键 (item_id, reporter_id) 保证
        // 同时到达的两个请求只有一个返回 1，另一个返回 0。
        // 如果用「先 select 再 insert」，两个请求可能都查到不存在然后都插入。
        LocalDateTime now = LocalDateTime.now();
        int inserted = dedupMapper.insertIgnore(dto.getItemId(), reporterId, now);

        if (inserted == 0) {
            LocalDateTime last = dedupMapper.selectLastTime(dto.getItemId(), reporterId);
            if (last != null && last.isAfter(now.minusDays(DEDUP_DAYS))) {
                // 3 天内重复举报 —— 静默返回，不写历史
                log.info("举报幂等命中：itemId={}, reporterId={}, 上次={}",
                        dto.getItemId(), reporterId, last);
                return null;
            }
            // 超过 3 天，刷新时间后允许写新历史
            dedupMapper.updateLastTime(dto.getItemId(), reporterId, now);
        }

        // ---------- ④ 写历史 ----------
        Report report = new Report();
        report.setItemId(dto.getItemId());
        report.setReporterId(reporterId);
        report.setReason(dto.getReason().trim());
        report.setStatus(Report.STATUS_PENDING);
        reportMapper.insert(report);

        log.info("举报已受理：reportId={}, itemId={}, reporterId={}",
                report.getId(), dto.getItemId(), reporterId);
        return report.getId();
    }
}
