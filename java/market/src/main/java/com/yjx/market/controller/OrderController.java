package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.vo.OrderCreateVO;
import com.yjx.market.pojo.vo.OrderVO;
import com.yjx.market.pojo.vo.PageVO;
import com.yjx.market.service.OrderService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

/**
 * 订单接口（Step 17）。
 * <p>
 * 所有接口都要登录（SecurityConfig 里走 authenticated 兜底）。
 * 角色（买家/卖家）的校验在 Service 里做，不靠前端藏按钮。
 */
@RestController
@RequestMapping("/api/order")
@RequiredArgsConstructor
public class OrderController {

    private final OrderService orderService;

    /**
     * 下单。
     * <p>
     * 重复提交不报错，返回第一次那笔订单——前端按正常成功处理就行。
     */
    @PostMapping
    public Result<OrderCreateVO> create(@Valid @RequestBody OrderCreateDTO dto) {
        Long buyerId = SecurityUtil.getCurrentUserId();
        return Result.ok(orderService.create(buyerId, dto));
    }

    /** 模拟付款（只有买家） */
    @PostMapping("/{id}/pay")
    public Result<Void> pay(@PathVariable("id") Long id) {
        orderService.pay(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 发货（只有卖家） */
    @PostMapping("/{id}/ship")
    public Result<Void> ship(@PathVariable("id") Long id) {
        orderService.ship(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 确认收货（只有买家） */
    @PostMapping("/{id}/confirm")
    public Result<Void> confirm(@PathVariable("id") Long id) {
        orderService.confirm(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 取消订单（买卖双方都能操作） */
    @PostMapping("/{id}/cancel")
    public Result<Void> cancel(@PathVariable("id") Long id) {
        orderService.cancel(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 我买到的。路径是字面量，优先于 /{id} 匹配 */
    @GetMapping("/bought")
    public Result<PageVO<OrderVO>> bought(
            @RequestParam(value = "page", defaultValue = "1") long page,
            @RequestParam(value = "size", defaultValue = "10") long size,
            @RequestParam(value = "status", required = false) String status) {
        return Result.ok(orderService.myBought(SecurityUtil.getCurrentUserId(), page, size, status));
    }

    /** 我卖出的 */
    @GetMapping("/sold")
    public Result<PageVO<OrderVO>> sold(
            @RequestParam(value = "page", defaultValue = "1") long page,
            @RequestParam(value = "size", defaultValue = "10") long size,
            @RequestParam(value = "status", required = false) String status) {
        return Result.ok(orderService.mySold(SecurityUtil.getCurrentUserId(), page, size, status));
    }

    /** 订单详情（只有买卖双方能看） */
    @GetMapping("/{id}")
    public Result<OrderVO> detail(@PathVariable("id") Long id) {
        return Result.ok(orderService.detail(SecurityUtil.getCurrentUserId(), id));
    }
}