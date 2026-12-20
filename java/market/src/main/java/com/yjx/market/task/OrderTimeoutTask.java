package com.yjx.market.task;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.TradeOrderMapper;
import com.yjx.market.pojo.entity.TradeOrder;
import com.yjx.market.pojo.enums.OrderStatus;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.LocalDateTime;
import java.util.List;

/**
 * 超时未付款自动关闭（Step 17 第二段）。
 * <p>
 * <b>为什么用「巡逻」而不是「闹钟」</b>：
 * 直觉做法是下单时开个线程睡 15 分钟再关，但服务一重启线程就没了，
 * 那些单会永远卡在待付款。延迟队列也类似——任务丢了就得再写一个扫表兜底。
 * 所以直接扫表：不记「谁该关了」，每次重新问「谁现在该关」，重启/漏跑都不怕。
 * <p>
 * <b>为什么不精确</b>：轮询间隔 60 秒，所以最多晚 1 分钟关单。
 * 这个误差无所谓——关单的目的是把商品放回在售，不是惩罚谁，
 * 晚 40 秒关没有实际影响，而复杂度能省掉一大截。
 */
@Slf4j
@Component
public class OrderTimeoutTask {

    /** 每次最多处理多少条。没上限的话积压几万条会锁表，整个站都卡 */
    private static final int BATCH_SIZE = 100;

    private final TradeOrderMapper orderMapper;
    private final ItemMapper itemMapper;
    private final TransactionTemplate transactionTemplate;

    /** 未付款超时分钟数，可配置 */
    private final long timeoutMinutes;

    public OrderTimeoutTask(TradeOrderMapper orderMapper,
                            ItemMapper itemMapper,
                            PlatformTransactionManager transactionManager,
                            @Value("${market.order.unpaid-timeout-minutes:15}") long timeoutMinutes) {
        this.orderMapper = orderMapper;
        this.itemMapper = itemMapper;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.timeoutMinutes = timeoutMinutes;
    }

    /**
     * 每 60 秒扫一次。
     * <p>
     * 用 {@code fixedDelay} 而不是 {@code fixedRate}：这一轮如果处理了 100 条花了 70 秒，
     * fixedRate 会立刻接着跑下一轮，任务越叠越多；fixedDelay 是「跑完再等 60 秒」。
     */
    @Scheduled(fixedDelayString = "${market.order.timeout-scan-delay-ms:60000}")
    public void closeExpiredOrders() {
        LocalDateTime deadline = LocalDateTime.now().minusMinutes(timeoutMinutes);

        // 只捞 id：先拿候选，再逐条处理，避免一次性把实体全加载进内存
        List<Long> expiredIds = orderMapper.selectList(
                        new LambdaQueryWrapper<TradeOrder>()
                                .select(TradeOrder::getId)
                                .eq(TradeOrder::getStatus, OrderStatus.UNPAID.name())
                                .lt(TradeOrder::getCreateTime, deadline)
                                .orderByAsc(TradeOrder::getId)
                                .last("LIMIT " + BATCH_SIZE))
                .stream()
                .map(TradeOrder::getId)
                .toList();

        if (expiredIds.isEmpty()) {
            return;
        }

        int closed = 0;
        int skipped = 0;
        for (Long orderId : expiredIds) {
            // 每条一个独立事务：一条失败（比如商品状态被人改过）不影响其他 99 条
            Boolean done = transactionTemplate.execute(status -> closeOne(orderId));
            if (Boolean.TRUE.equals(done)) {
                closed++;
            } else {
                skipped++;
            }
        }

        log.info("超时关单：候选 {} 条，关闭 {} 条，跳过 {} 条（已付款/已取消等）",
                expiredIds.size(), closed, skipped);
    }

    /**
     * 关一单，返回是否真的关了。
     * <p>
     * 状态更新带 {@code status='UNPAID'} 条件：万一这一轮扫描之后、处理之前
     * 买家刚好付了款，这里影响 0 行，跳过即可——不会把已付款的单错关掉。
     */
    private boolean closeOne(Long orderId) {
        TradeOrder order = orderMapper.selectById(orderId);
        if (order == null) {
            return false;
        }

        int rows = orderMapper.transit(orderId, OrderStatus.UNPAID.name(),
                OrderStatus.CANCELLED.name(), null, null);
        if (rows == 0) {
            return false;
        }

        // 商品还回在售。带 status='LOCKED' 条件，卖家已下架的不动
        int released = itemMapper.releaseLock(order.getItemId());
        log.info("超时关单：orderNo={}, itemId={}, 商品还原 {} 行",
                order.getOrderNo(), order.getItemId(), released);
        return true;
    }

    /** 给测试用：手动触发一轮（不改数据库，只是复用逻辑） */
    public int pendingCount() {
        LocalDateTime deadline = LocalDateTime.now().minusMinutes(timeoutMinutes);
        return orderMapper.selectCount(new LambdaQueryWrapper<TradeOrder>()
                .eq(TradeOrder::getStatus, OrderStatus.UNPAID.name())
                .lt(TradeOrder::getCreateTime, deadline)).intValue();
    }
}