package com.yjx.market.common.event;

/**
 * 商品上架事件。
 * <p>
 * 为什么用事件而不是直接在 create() 里调 Python：
 * 上架是主流程，建索引是旁路。用事件把两者解耦后，
 * 将来加「上架发通知」「上架刷缓存」都只是再挂一个监听器，不用再改商品服务。
 * <p>
 * <b>price / categoryId / status 是 Step 19 补的。</b>
 * 之前只传了 id/标题/描述，导致 {@code item_vec} 里这三列永远是 NULL，
 * 后果不只是「参考价算不出来」，还让智能找货的预算过滤和价位分档完全失效
 * （分档要靠 price 排序，过滤要靠 price 比较）。商品数据只存在于 MySQL，
 * Python 不连业务库，所以必须在建索引时把这份冗余带过去。
 *
 * @param itemId      商品 ID
 * @param title       标题（送给 embedding）
 * @param description 描述（送给 embedding，可为空）
 * @param price       标价（元）。参考价统计、预算过滤、价位分档都要用
 * @param categoryId  类目 ID。参考价按类目收窄，智能找货按类目限定
 * @param status      商品状态（ON_SALE 等）。检索时只取在售的
 */
public record ItemOnSaleEvent(Long itemId,
                               String title,
                               String description,
                               java.math.BigDecimal price,
                               Long categoryId,
                               String status) {
}
