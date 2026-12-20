package com.yjx.market.pojo.enums;

import com.yjx.market.common.exception.BusinessException;

import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

/**
 * 订单状态 + 合法转移规则（Step 17 第二段）。
 * <p>
 * <b>为什么用枚举 + 静态转移表，而不是在 Service 里写一堆 if</b>：
 * <ul>
 *   <li>规则分散在四个动作方法里，加一个状态要改四处，漏一处就是漏洞；</li>
 *   <li>转移表是唯一事实来源，看一眼就知道全貌；</li>
 *   <li>测试可以直接遍历所有 (from, to) 组合断言，不用一个个场景构造。</li>
 * </ul>
 * <p>
 * 对应计划书的五个词：
 * UNPAID=待付款、PAID=待发货（已付款）、SHIPPED=已发货、COMPLETED=已完成、CANCELLED=已取消。
 * <p>
 * 数据库里存的是字符串（{@code trade_order.status VARCHAR(20)}），
 * 用 {@link #of(String)} 转换，遇到脏值直接报错而不是静默当成某个状态。
 */
public enum OrderStatus {

    /** 待付款：刚下单，等买家付钱 */
    UNPAID,

    /** 待发货：已付款，等卖家发货 */
    PAID,

    /** 已发货：等买家确认收货 */
    SHIPPED,

    /** 已完成：买家确认收货，交易结束。终态 */
    COMPLETED,

    /** 已取消：买家取消 / 超时未付款。终态 */
    CANCELLED;

    /**
     * 合法转移表。没列出来的组合一律非法。
     * <p>
     * 为什么 PAID 也能取消：买家付完款后悔、或者卖家一直不发货，
     * 现实里都得能退。这个项目不接真实支付，所以取消就是简单地退回商品。
     * 如果要接真钱，这里应该再多一个 REFUNDING 状态，等退款成功才到 CANCELLED。
     */
    private static final Map<OrderStatus, Set<OrderStatus>> TRANSITIONS;

    static {
        Map<OrderStatus, Set<OrderStatus>> m = new EnumMap<>(OrderStatus.class);
        m.put(UNPAID, EnumSet.of(PAID, CANCELLED));
        m.put(PAID, EnumSet.of(SHIPPED, CANCELLED));
        m.put(SHIPPED, EnumSet.of(COMPLETED));
        m.put(COMPLETED, Collections.emptySet());
        m.put(CANCELLED, Collections.emptySet());
        TRANSITIONS = Collections.unmodifiableMap(m);
    }

    /** 库里存的字符串 → 枚举。脏数据直接抛，不猜 */
    public static OrderStatus of(String raw) {
        if (raw == null) {
            throw new BusinessException("订单状态为空，数据异常");
        }
        try {
            return valueOf(raw.trim().toUpperCase());
        } catch (IllegalArgumentException e) {
            throw new BusinessException("未知的订单状态：" + raw);
        }
    }

    /** 从当前状态能不能走到 target */
    public boolean canGoTo(OrderStatus target) {
        return TRANSITIONS.getOrDefault(this, Collections.emptySet()).contains(target);
    }

    /**
     * 校验并返回目标状态，非法就直接抛业务异常。
     * <p>
     * 把「校验 + 报错文案」收在一处，四个动作方法里只写
     * {@code OrderStatus next = current.requireCanGoTo(PAID);}，不会有谁忘了校验。
     */
    public OrderStatus requireCanGoTo(OrderStatus target) {
        if (!canGoTo(target)) {
            throw new BusinessException(String.format(
                    "当前订单状态是「%s」，不能执行这个操作", this.label()));
        }
        return target;
    }

    /** 给前端看的中文名 */
    public String label() {
        return switch (this) {
            case UNPAID -> "待付款";
            case PAID -> "待发货";
            case SHIPPED -> "已发货";
            case COMPLETED -> "已完成";
            case CANCELLED -> "已取消";
        };
    }
}