package com.yjx.market.security;

import com.yjx.market.mapper.UserMapper;
import com.yjx.market.pojo.entity.User;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

/**
 * 用户状态闸门（Step 20）。
 * <p>
 * <b>为什么需要它</b>：JWT 是无状态的，签名对、没过期服务器就认。
 * 管理员封禁一个用户时，<b>没法让他手里那个已经签发的 token 失效</b>——
 * 配置里 {@code jwt.expire} 是 7 天，也就是说封禁之后他还能用旧 token 干 7 天活。
 * <p>
 * 登录时的 {@code status == 0} 检查只能挡住「重新登录」的人，
 * 挡不住「页面还开着、token 还在手里」的人。所以每个请求进来都要问一句：
 * <b>这个人现在还是正常的吗？</b>
 * <p>
 * <b>代价</b>：每请求一次 MySQL 主键查询（约 0.5ms）。故意不加缓存——
 * 缓存哪怕 30 秒，都会让「封禁立刻生效」变成「最多 30 秒后生效」，
 * 而这个项目 QPS 只有几十，一次主键查询完全不值得为此牺牲准确性。
 * <p>
 * <b>为什么不走 Redis 黑名单</b>：依赖虽然引了，但 6379 一直没起
 * （{@code GuideRateLimiter} 是降级跑的），为一个封禁功能拉 Redis 不划算。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class UserGuard {

    /** sys_user.status 的正常值。0 = 封禁 */
    private static final int STATUS_ACTIVE = 1;

    private final UserMapper userMapper;

    /**
     * 这个人现在能不能正常操作。
     * <p>
     * 用户不存在也返回 false：token 里的 userId 指向一个已删除的账号，
     * 同样不该放行。
     */
    public boolean isActive(Long userId) {
        if (userId == null) {
            return false;
        }
        User user = userMapper.selectById(userId);
        if (user == null) {
            log.debug("UserGuard 拦下：用户不存在 userId={}", userId);
            return false;
        }
        boolean active = user.getStatus() != null && user.getStatus() == STATUS_ACTIVE;
        if (!active) {
            log.info("UserGuard 拦下被封禁账号：userId={}, username={}", userId, user.getUsername());
        }
        return active;
    }
}
