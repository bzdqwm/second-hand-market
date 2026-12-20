package com.yjx.market.pojo.vo;

import lombok.Data;

/**
 * 收货地址（回给前端）。
 */
@Data
public class AddressVO {

    private Long id;

    private String receiverName;

    private String receiverPhone;

    private String province;

    private String city;

    private String district;

    private String detail;

    private String telephone;

    private String email;

    private String tag;

    /** 是否默认地址 */
    private Boolean isDefault;

    /** 拼好的完整地址，"省 市 区 详细地址"，前端不用自己拼 */
    private String fullAddress;
}
