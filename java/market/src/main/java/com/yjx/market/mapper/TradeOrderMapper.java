package com.yjx.market.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.yjx.market.pojo.entity.TradeOrder;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;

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
     * 注意它只对 {@code uk_idem_key} 生效；{@code order_no} 也唯一，但订单号是
     * 时间戳+随机数生成的，撞的概率可以忽略（真撞了当成重复提交处理，也没错）。
     *
     * @return 1 = 新插入；0 = 幂等键已存在（重复提交）
     */
    @Insert("""
            INSERT INTO trade_order
                (order_no, item_id, buyer_id, seller_id, amount, status, idem_key)
            VALUES
                (#{orderNo}, #{itemId}, #{buyerId}, #{sellerId}, #{amount}, #{status}, #{idemKey})
            ON DUPLICATE KEY UPDATE id = id
            """)
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insertIgnoreDuplicate(TradeOrder order);
}