package com.yjx.market.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.mapper.UserAddressMapper;
import com.yjx.market.pojo.dto.AddressDTO;
import com.yjx.market.pojo.entity.UserAddress;
import com.yjx.market.pojo.vo.AddressVO;
import com.yjx.market.service.AddressService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Objects;

@Slf4j
@Service
@RequiredArgsConstructor
public class AddressServiceImpl implements AddressService {

    /** 一个人最多存这么多个地址，防止刷 */
    private static final int MAX_ADDRESSES = 20;

    private final UserAddressMapper addressMapper;

    @Override
    public List<AddressVO> list(Long userId) {
        List<UserAddress> rows = addressMapper.selectList(new LambdaQueryWrapper<UserAddress>()
                .eq(UserAddress::getUserId, userId)
                // 默认地址永远排第一，其余按新建时间倒序（最近加的在上）
                .orderByDesc(UserAddress::getIsDefault)
                .orderByDesc(UserAddress::getId));
        return rows.stream().map(this::toVO).toList();
    }

    @Override
    @Transactional
    public AddressVO create(Long userId, AddressDTO dto) {
        Long count = addressMapper.selectCount(
                new LambdaQueryWrapper<UserAddress>().eq(UserAddress::getUserId, userId));
        if (count != null && count >= MAX_ADDRESSES) {
            throw new BusinessException(ResultCode.BAD_REQUEST,
                    "最多只能保存 " + MAX_ADDRESSES + " 个收货地址");
        }

        UserAddress entity = new UserAddress();
        entity.setUserId(userId);
        applyDto(entity, dto);

        // 第一条地址自动设成默认——否则新用户看到的是一片没有选中项的列表
        boolean first = count == null || count == 0;
        boolean wantDefault = first || Boolean.TRUE.equals(dto.getIsDefault());
        entity.setIsDefault(wantDefault ? 1 : 0);

        if (wantDefault) {
            clearDefault(userId);
        }
        addressMapper.insert(entity);

        log.info("新增收货地址：userId={}, addressId={}, default={}", userId, entity.getId(), wantDefault);
        return toVO(entity);
    }

    @Override
    @Transactional
    public AddressVO update(Long userId, Long addressId, AddressDTO dto) {
        UserAddress entity = loadOwned(userId, addressId);
        applyDto(entity, dto);

        if (Boolean.TRUE.equals(dto.getIsDefault())) {
            clearDefault(userId);
            entity.setIsDefault(1);
        }
        addressMapper.updateById(entity);
        return toVO(addressMapper.selectById(addressId));
    }

    @Override
    @Transactional
    public void delete(Long userId, Long addressId) {
        UserAddress entity = loadOwned(userId, addressId);
        addressMapper.deleteById(addressId);

        // 删掉的正好是默认地址：把最早那条补成默认，别让用户下次下单没有默认可选
        if (Objects.equals(entity.getIsDefault(), 1)) {
            List<UserAddress> rest = addressMapper.selectList(new LambdaQueryWrapper<UserAddress>()
                    .eq(UserAddress::getUserId, userId)
                    .orderByAsc(UserAddress::getId)
                    .last("LIMIT 1"));
            if (!rest.isEmpty()) {
                rest.get(0).setIsDefault(1);
                addressMapper.updateById(rest.get(0));
            }
        }
    }

    @Override
    @Transactional
    public void setDefault(Long userId, Long addressId) {
        loadOwned(userId, addressId); // 顺带校验归属
        clearDefault(userId);
        UserAddress patch = new UserAddress();
        patch.setId(addressId);
        patch.setIsDefault(1);
        addressMapper.updateById(patch);
    }

    /** 按 id 查，同时确认是当前用户的——查不到就当不存在，别泄露「这个 id 存在但不是你的」 */
    private UserAddress loadOwned(Long userId, Long addressId) {
        UserAddress entity = addressMapper.selectById(addressId);
        if (entity == null || !Objects.equals(entity.getUserId(), userId)) {
            throw new BusinessException(ResultCode.NOT_FOUND, "收货地址不存在");
        }
        return entity;
    }

    /** 把这个用户所有地址的默认标记清掉 */
    private void clearDefault(Long userId) {
        addressMapper.update(null, new LambdaUpdateWrapper<UserAddress>()
                .eq(UserAddress::getUserId, userId)
                .eq(UserAddress::getIsDefault, 1)
                .set(UserAddress::getIsDefault, 0));
    }

    private void applyDto(UserAddress entity, AddressDTO dto) {
        entity.setReceiverName(dto.getReceiverName() == null ? null : dto.getReceiverName().trim());
        entity.setReceiverPhone(dto.getReceiverPhone() == null ? null : dto.getReceiverPhone().trim());
        entity.setProvince(blankToEmpty(dto.getProvince()));
        entity.setCity(blankToEmpty(dto.getCity()));
        entity.setDistrict(blankToEmpty(dto.getDistrict()));
        entity.setDetail(dto.getDetail() == null ? null : dto.getDetail().trim());
        entity.setTelephone(blankToNull(dto.getTelephone()));
        entity.setEmail(blankToNull(dto.getEmail()));
        entity.setTag(blankToNull(dto.getTag()));
    }

    private AddressVO toVO(UserAddress e) {
        AddressVO vo = new AddressVO();
        vo.setId(e.getId());
        vo.setReceiverName(e.getReceiverName());
        vo.setReceiverPhone(e.getReceiverPhone());
        vo.setProvince(e.getProvince());
        vo.setCity(e.getCity());
        vo.setDistrict(e.getDistrict());
        vo.setDetail(e.getDetail());
        vo.setTelephone(e.getTelephone());
        vo.setEmail(e.getEmail());
        vo.setTag(e.getTag());
        vo.setIsDefault(Objects.equals(e.getIsDefault(), 1));

        // 拼完整地址，前端直接显示，不用在每个地方重复拼一遍
        StringBuilder sb = new StringBuilder();
        for (String part : new String[]{e.getProvince(), e.getCity(), e.getDistrict()}) {
            if (part != null && !part.isBlank()) {
                sb.append(part).append(' ');
            }
        }
        if (e.getDetail() != null) {
            sb.append(e.getDetail());
        }
        vo.setFullAddress(sb.toString().trim());
        return vo;
    }

    private String blankToEmpty(String v) {
        return v == null ? "" : v.trim();
    }

    private String blankToNull(String v) {
        if (v == null || v.isBlank()) {
            return null;
        }
        return v.trim();
    }
}
