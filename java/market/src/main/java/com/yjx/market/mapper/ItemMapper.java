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
     * 下单时把商品标记为已售出（乐观锁扣减）。
     * <p>
     * <b>为什么必须是一条 UPDATE，而不是"先查版本号再改"</b>：
     * 两条语句之间会有窗口，两个人同时执行时都读到 version=3，然后都能改成功，
     * 结果一件商品卖出两次。
     * <p>
     * <b>为什么 WHERE 里同时要 status 和 version</b>：
     * <ul>
     *   <li>{@code status='ON_SALE'} 才是"能不能买"的最终判据 —— 商品可能已经被下架；</li>
     *   <li>{@code version} 是计划书要求的乐观锁，防的是"基于过时快照做决策"（比如卖家
     *       刚好在编辑这件商品，version 已变，这次下单就该失败重来）。</li>
     * </ul>
     * 两个条件都加上是双保险，缺一个都能出问题。
     *
     * @return 影响行数。1 = 抢到了；0 = 商品已不在售 / 版本号已过时（被别人抢先）
     */
    @Update("""
            UPDATE item
               SET status = 'SOLD',
                   version = version + 1
             WHERE id = #{id}
               AND status = 'ON_SALE'
               AND version = #{version}
            """)
    int markSold(@Param("id") Long id, @Param("version") Integer version);
}