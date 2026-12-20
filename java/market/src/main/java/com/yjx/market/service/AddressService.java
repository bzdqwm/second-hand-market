package com.yjx.market.service;

import com.yjx.market.pojo.dto.AddressDTO;
import com.yjx.market.pojo.vo.AddressVO;

import java.util.List;

/**
 * 收货地址簿。
 * <p>
 * 所有方法都带 userId：地址是私密数据，<b>不能只按 id 操作</b>，
 * 否则改一下 URL 里的 id 就能看/改别人的地址。
 */
public interface AddressService {

    /** 我的所有地址，默认地址排第一 */
    List<AddressVO> list(Long userId);

    AddressVO create(Long userId, AddressDTO dto);

    AddressVO update(Long userId, Long addressId, AddressDTO dto);

    void delete(Long userId, Long addressId);

    void setDefault(Long userId, Long addressId);
}
