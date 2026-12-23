package com.yjx.market.pojo.vo;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 商品详情出参。
 */
@Data
public class ItemDetailVO {

    private Long id;

    private String title;

    private String description;

    private BigDecimal price;

    private Long categoryId;

    /** 类目全路径，如「数码 / 平板」 */
    private String categoryName;

    private String status;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    /** 图片列表，顺序即 sort 顺序（0 是封面） */
    private List<ItemImageVO> images;

    /** 卖家信息（裁剪过的） */
    private SellerVO seller;

    /** 当前查看者是不是卖家本人 */
    private Boolean owner;

    /**
     * 商品被举报下架的原因（Step 20）。
     * <p>
     * <b>只在「商品状态是 OFF_SALE 且确实是被举报处置下架的」时才有值</b>，
     * 其余情况为 null。数据来自 {@code item.off_sale_reason}：
     * 管理员下架时写入，卖家重新上架时清空。
     * <p>
     * <b>只填充给卖家本人看</b>：其他买家看到「已下架」就够了，
     * 没必要知道下架原因（可能涉及举报人）。所以 Service 里会判断 owner 再填。
     * <p>
     * 注意和 {@code rejectReason} 的区别：那个是<b>审核驳回</b>的原因（Step 17），
     * 这个是<b>举报核实后下架</b>的原因，两条完全不同的链路。
     */
    private String offSaleReason;
}