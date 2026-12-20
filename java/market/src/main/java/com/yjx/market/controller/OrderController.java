package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.vo.OrderCreateVO;
import com.yjx.market.service.OrderService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 订单接口（Step 17 第一段只做下单）。
 */
@RestController
@RequestMapping("/api/order")
@RequiredArgsConstructor
public class OrderController {

    private final OrderService orderService;

    /**
     * 下单。
     * <p>
     * 必须登录（SecurityConfig 里走 anyRequest().authenticated() 兜底）。
     * 重复提交不会报错，返回的是第一次那笔订单——前端按正常成功处理就行。
     */
    @PostMapping
    public Result<OrderCreateVO> create(@Valid @RequestBody OrderCreateDTO dto) {
        Long buyerId = SecurityUtil.getCurrentUserId();
        return Result.ok(orderService.create(buyerId, dto));
    }
}