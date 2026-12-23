package com.yjx.market.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.yjx.market.pojo.entity.Item;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

/**
 * 商品 Mapper。
 */
public interface ItemMapper extends BaseMapper<Item> {

    /**
     * 下单时把商品<b>锁定</b>（乐观锁扣减）。
     * <p>
     * 注意这里改成 LOCKED 而不是 SOLD —— 语义区别很重要：
     * <ul>
     *   <li>{@code LOCKED}：有人占了，别人买不了，但<b>还没成交</b>（没付款/没收货）</li>
     *   <li>{@code SOLD}：交易完成，真正卖掉了</li>
     * </ul>
     * 如果下单就置 SOLD，买家不付款时商品会一直显示「已售出」，
     * 卖家以为卖出去了，其实对方只是在犹豫。
     * <p>
     * <b>为什么必须是一条 UPDATE</b>：两条语句（先查版本再改）之间有窗口，
     * 两个人同时读到 version=3 时都能改成功，一件商品会卖出两次。
     * <p>
     * <b>为什么 WHERE 里同时要 status 和 version</b>：
     * {@code status='ON_SALE'} 是"能不能买"的最终判据；{@code version} 防的是
     * "基于过时快照做决策"（卖家刚好在编辑这件商品，version 已变，这次下单该失败）。
     *
     * @return 影响行数。1 = 抢到了；0 = 不在售 / 版本号已过时（被抢先）
     */
    @Update("""
            UPDATE item
               SET status = 'LOCKED',
                   version = version + 1
             WHERE id = #{id}
               AND status = 'ON_SALE'
               AND version = #{version}
            """)
    int markLocked(@Param("id") Long id, @Param("version") Integer version);

    /**
     * 确认收货：锁定 → 已售出。
     * <p>
     * 不带 version：能走到这一步说明订单已经锁住了这件商品，
     * 不会再有人能改它的在售状态。带上 version 反而要求前端回传一个它并不关心的值。
     *
     * @return 影响行数。0 说明商品不在 LOCKED 状态（数据不一致，调用方要回滚）
     */
    @Update("""
            UPDATE item
               SET status = 'SOLD',
                   version = version + 1
             WHERE id = #{id}
               AND status = 'LOCKED'
            """)
    int markSold(@Param("id") Long id);

    /**
     * 取消 / 超时：锁定 → 重新在售。
     * <p>
     * 条件里必须带 {@code status='LOCKED'}：万一卖家已经手动下架、或者这件商品
     * 被另一笔订单占了，无条件改会把它错误地重新上架。
     *
     * @return 影响行数。0 = 商品已不在锁定状态，不需要（也不应该）还原
     */
    @Update("""
            UPDATE item
               SET status = 'ON_SALE'
             WHERE id = #{id}
               AND status = 'LOCKED'
            """)
    int releaseLock(@Param("id") Long id);

    /**
     * 封禁用户时，把他名下所有在售商品批量下架（Step 20）。
     * <p>
     * <b>为什么只处理 ON_SALE</b>：{@code LOCKED}（订单在途）不能动 ——
     * 那笔订单之后要么 {@link #markSold} 要么 {@link #releaseLock}，
     * 两条路都要求商品还在 LOCKED，提前改成 OFF_SALE 会让订单卡死。
     * 等其他状态（PENDING_AUDIT / DRAFT / SOLD / REJECTED）本来就不挂在货架上。
     * <p>
     * <b>为什么不记原状态</b>：解封后不让商品自动恢复，卖家要自己重新提交审核。
     * 既然没人会去读「原状态」，就不加那个字段了。
     *
     * @return 下架了多少件
     */
    @Update("""
            UPDATE item
               SET status = 'OFF_SALE',
                   version = version + 1
             WHERE seller_id = #{sellerId}
               AND status = 'ON_SALE'
            """)
    int markOffSaleBySeller(@Param("sellerId") Long sellerId);
}