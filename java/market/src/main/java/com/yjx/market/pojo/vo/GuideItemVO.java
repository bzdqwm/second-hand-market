package com.yjx.market.pojo.vo;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 智能找货命中的商品卡片（Step 19）。
 * <p>
 * 为什么不在 Python 侧组装：Python 不碰业务库（MySQL），
 * 它只能返回 item_id。标题、封面、卖家这些都得 Java 回查后补上。
 * <p>
 * 和普通商品列表 VO 的区别：多一个 {@code matched} 说明，
 * 用来标注「这件为什么符合」或「⚠️ 描述未提及」——
 * 不写清楚的话，用户会以为「没写参数」等于「没有这个功能」。
 */
@Data
public class GuideItemVO {

    private Long id;

    private String title;

    private BigDecimal price;

    /**
     * 封面缩略图的<b>签名 URL</b>（带时效），可以直接放进 {@code <img src>}。
     * <p>
     * 注意：不是数据库里的 object key。私有桶必须签名才能访问，
     * 直接把 key 给前端会变成「当前域名/items/xxx.jpg」→ 404 → 破图。
     */
    private String coverUrl;

    /** ON_SALE / SOLD / OFF_SALE… */
    private String status;

    /** 冗余字段：前端跳详情页要用 */
    private Long sellerId;

    /**
     * 「已确认符合」/ 「⚠️ 描述未提及」这类说明，来自 Python 的判定。
     * 前端直接展示，不要再自己编文案。
     */
    private String matchNote;
}
