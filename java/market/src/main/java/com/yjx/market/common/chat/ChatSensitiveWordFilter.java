package com.yjx.market.common.chat;

import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.text.Normalizer;
import java.util.List;

/**
 * 聊天内容里的「引流词」检测。
 * <p>
 * <b>检测目的不是拦截，是提示。</b>用户发「加我微信 xxx」时消息照常存、照常送达，
 * 只是打上 {@code flagged} 标记，前端在消息上方弹一条
 * 「请勿脱离平台私下交易」。为什么不做硬拦截见 {@code ChatServiceImpl} 的注释。
 * <p>
 * <b>为什么要归一化再匹配：</b>直接 {@code text.contains("wx")} 会被这几种写法绕过——
 * <pre>
 *   WX       大写
 *   微 信     中间加空格
 *   ＷＸ      全角
 *   w x      中间加空格 + 小写
 * </pre>
 * 所以先做 NFKC 归一（全角→半角）、转小写、去掉所有空白，再匹配。
 */
@Slf4j
@Component
public class ChatSensitiveWordFilter {

    /**
     * 引流关键词。命中任意一个就算。
     * <p>
     * 这份表是「联系方式 + 引导私下交易的行为词」，<b>不是违禁品词表</b>——
     * 违禁品那套在 Python 审核服务里，两边互不干扰。
     * <p>
     * 注意全部写成小写、不含空格，因为匹配前已经归一化过了。
     */
    private static final List<String> KEYWORDS = List.of(
            // 微信的各种写法
            "微信", "weixin", "wechat", "wx", "vx", "威信", "薇信", "徽信",
            // QQ
            "qq", "扣扣", "企鹅号",
            // 支付宝
            "支付宝", "alipay", "zfb",
            // 引导私下交易的行为词
            "加我", "私聊", "私信", "加v", "线下交易", "走私下", "直接转账"
    );

    /**
     * 命中提示文案。放后端而不是前端，改措辞不用重新发版。
     */
    public static final String WARN_TIP =
            "温馨提示：请勿脱离平台私下交易，脱离平台交易无法获得平台保障，谨防受骗！";

    /**
     * 这段文字里有没有引流词。
     *
     * @param text 原始消息内容，可以为 null
     * @return 命中返回 true
     */
    public boolean hit(String text) {
        if (text == null || text.isBlank()) {
            return false;
        }
        String normalized = normalize(text);
        for (String kw : KEYWORDS) {
            if (normalized.contains(kw)) {
                // 只记「命中了哪个词」用于排查，不打印完整消息内容——
                // 聊天是私密内容，日志里不该出现全文
                log.debug("聊天内容命中引流词：{}", kw);
                return true;
            }
        }
        return false;
    }

    /**
     * 归一化：全角转半角 → 转小写 → 去掉所有空白。
     * <p>
     * NFKC 能把 {@code ＷＸ} 变成 {@code WX}，也能把全角数字、全角空格处理掉。
     */
    String normalize(String text) {
        String halfWidth = Normalizer.normalize(text, Normalizer.Form.NFKC);
        return halfWidth.toLowerCase().replaceAll("\\s+", "");
    }
}
