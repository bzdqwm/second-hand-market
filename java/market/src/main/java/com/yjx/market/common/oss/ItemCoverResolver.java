package com.yjx.market.common.oss;

import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

/**
 * 封面图 key → 可访问 URL 的转换器。
 * <p>
 * <b>为什么需要它：</b>{@code item.cover_url} 里存的是 OSS 的 object key
 * （比如 {@code item/2026/12/abc.jpg}），<b>不是</b>可以直接放进 {@code <img src>} 的地址。
 * 这个桶是私有的，必须签名才能访问，而且签名有有效期。
 * <p>
 * 直接把这个 key 塞给前端，浏览器会当成相对路径去请求
 * {@code http://当前域名/item/2026/12/abc.jpg}，必然 404 —— 表现就是一张破图。
 * 这个 bug 在订单列表上真出现过：商品详情页和列表页都调了签名，
 * 唯独订单列表直接返回了原始 key。
 * <p>
 * <b>以后凡是返回封面图的地方，都走这里，不要再直接读 {@code coverUrl}。</b>
 */
@Component
@RequiredArgsConstructor
public class ItemCoverResolver {

    private final OssTemplate ossTemplate;

    /**
     * 列表卡片用的缩略图地址。
     * <p>
     * 数据库存的是原图 key，缩略图是同目录下同名的 {@code _thumb.jpg}
     * （上传时生成的，见 ItemServiceImpl）。
     * 用缩略图能省一个数量级的流量，列表场景很划算。
     *
     * @param coverKey 原图 object key
     * @return 签名后的缩略图 URL；key 为空时返回 null
     */
    public String thumbUrl(String coverKey) {
        if (coverKey == null || coverKey.isBlank()) {
            return null;
        }
        String thumbKey = coverKey.replaceAll("\\.jpg$", "_thumb.jpg");
        return ossTemplate.signedUrl(thumbKey, false);
    }

    /**
     * 原图地址（带水印），详情页大图用。
     */
    public String originalUrl(String coverKey) {
        if (coverKey == null || coverKey.isBlank()) {
            return null;
        }
        return ossTemplate.signedUrl(coverKey, true);
    }
}
