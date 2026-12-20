package com.yjx.market.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.yjx.market.pojo.entity.TradeOrder;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDateTime;

/**
 * 订单 Mapper。
 */
public interface TradeOrderMapper extends BaseMapper<TradeOrder> {

    /**
     * 插入订单，<b>幂等键冲突时静默失败而不是抛异常</b>。
     * <p>
     * {@code ON DUPLICATE KEY UPDATE id = id} 是个常用技巧：撞唯一键时什么也不改，
     * 返回影响行数 0。比起让 MySQL 抛 {@code DuplicateKeyException} 再捕获，
     * 好处是<b>不会把当前事务标记成 rollback-only</b>——
     * 一旦事务被标记回滚，后面想再查一次已有订单都会报 UnexpectedRollbackException。
     * <p>
     * ⚠️ <b>这是手写 SQL：TradeOrder 实体加字段时必须同步改这里</b>，
     * 否则字段会静默丢掉（实体有值、库里是默认值），编译期完全发现不了。
     *
     * @return 1 = 新插入；0 = 幂等键已存在（重复提交）
     */
    @Insert("""
            INSERT INTO trade_order
                (order_no, item_id, buyer_id, seller_id, amount, status, idem_key,
                 receiver_name, receiver_phone, receiver_address, buyer_note)
            VALUES
                (#{orderNo}, #{itemId}, #{buyerId}, #{sellerId}, #{amount}, #{status}, #{idemKey},
                 #{receiverName}, #{receiverPhone}, #{receiverAddress}, #{buyerNote})
            ON DUPLICATE KEY UPDATE id = id
            """)
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insertIgnoreDuplicate(TradeOrder order);

    /**
     * 状态流转（带旧状态条件，防并发覆盖）。
     * <p>
     * {@code WHERE ... AND status = #{from}} 是关键：如果在我读完状态到写之间
     * 别人先改了（买家点取消的同时卖家点发货），影响行数会是 0，
     * 调用方据此抛「状态已变更」，而不是让两个操作都成功。
     * <p>
     * 时间和状态一样，用 {@code COALESCE} 实现「传了才改」：
     * 发货操作不关心 pay_time，传 null 就不会把已有的付款时间冲掉。
     */
    @Update("""
            UPDATE trade_order
               SET status      = #{to},
                   pay_time    = COALESCE(#{payTime}, pay_time),
                   finish_time = COALESCE(#{finishTime}, finish_time)
             WHERE id = #{id}
               AND status = #{from}
            """)
    int transit(@Param("id") Long id,
                @Param("from") String from,
                @Param("to") String to,
                @Param("payTime") LocalDateTime payTime,
                @Param("finishTime") LocalDateTime finishTime);
}