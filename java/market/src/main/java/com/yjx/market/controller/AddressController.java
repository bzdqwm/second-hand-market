package com.yjx.market.controller;

import com.yjx.market.common.result.Result;
import com.yjx.market.common.util.SecurityUtil;
import com.yjx.market.pojo.dto.AddressDTO;
import com.yjx.market.pojo.vo.AddressVO;
import com.yjx.market.service.AddressService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 收货地址簿接口。
 * <p>
 * 所有接口都用 {@link SecurityUtil#getCurrentUserId()} 取当前用户，
 * 并且 Service 层会校验「这条地址是不是你的」——不能只靠前端传的 id。
 */
@RestController
@RequestMapping("/api/address")
@RequiredArgsConstructor
public class AddressController {

    private final AddressService addressService;

    /** 我的地址列表（默认地址排第一） */
    @GetMapping("/list")
    public Result<List<AddressVO>> list() {
        return Result.ok(addressService.list(SecurityUtil.getCurrentUserId()));
    }

    @PostMapping
    public Result<AddressVO> create(@Valid @RequestBody AddressDTO dto) {
        return Result.ok(addressService.create(SecurityUtil.getCurrentUserId(), dto));
    }

    @PutMapping("/{id}")
    public Result<AddressVO> update(@PathVariable("id") Long id, @Valid @RequestBody AddressDTO dto) {
        return Result.ok(addressService.update(SecurityUtil.getCurrentUserId(), id, dto));
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable("id") Long id) {
        addressService.delete(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }

    /** 设为默认地址 */
    @PostMapping("/{id}/default")
    public Result<Void> setDefault(@PathVariable("id") Long id) {
        addressService.setDefault(SecurityUtil.getCurrentUserId(), id);
        return Result.ok();
    }
}
