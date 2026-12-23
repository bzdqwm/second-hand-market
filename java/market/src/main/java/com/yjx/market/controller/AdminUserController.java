package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.vo.AdminUserVO;
import com.yjx.market.pojo.vo.PageVO;
import com.yjx.market.service.admin.AdminUserService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

/**
 * 管理端用户管理接口（Step 20）。
 */
@RestController
@RequestMapping("/api/admin/user")
@RequiredArgsConstructor
public class AdminUserController {

    private final AdminUserService adminUserService;

    /**
     * 用户列表。
     *
     * @param keyword 用户名 / 昵称模糊搜
     * @param status  1 正常 / 0 封禁；不传表示全都要
     */
    @GetMapping("/list")
    public Result<PageVO<AdminUserVO>> list(
            @RequestParam(value = "keyword", required = false) String keyword,
            @RequestParam(value = "status", required = false) Integer status,
            @RequestParam(value = "page", defaultValue = "1") long page,
            @RequestParam(value = "size", defaultValue = "10") long size) {
        return Result.ok(adminUserService.list(keyword, status, page, size));
    }

    /**
     * 封禁。连带把名下在售商品全部下架。
     * <p>
     * 效果：该用户<b>下一个请求</b>就会被 UserGuard 拦下（不用等 token 过期）。
     */
    @PostMapping("/{id}/ban")
    public Result<Void> ban(@PathVariable("id") Long id) {
        adminUserService.ban(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 解封。商品不自动恢复，卖家要自己重新上架 */
    @PostMapping("/{id}/unban")
    public Result<Void> unban(@PathVariable("id") Long id) {
        adminUserService.unban(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }
}
