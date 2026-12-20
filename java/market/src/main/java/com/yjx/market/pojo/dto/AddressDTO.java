package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 收货地址的新增/修改入参。
 * <p>
 * 省市区为什么用三个独立字段而不是一个大字符串：将来要做筛选（「同城交易」）
 * 或者统计，拆开的比切字符串靠谱。现在前端也是分三个框填，不折腾级联选择器
 * ——那需要一大份省市区字典数据，跟这个项目的目的不匹配。
 */
@Data
public class AddressDTO {

    @NotBlank(message = "请填写收货人姓名")
    @Size(max = 50, message = "收货人姓名过长")
    private String receiverName;

    @NotBlank(message = "请填写手机号")
    @Pattern(regexp = "^1[3-9]\\d{9}$", message = "手机号格式不正确")
    private String receiverPhone;

    @Size(max = 30, message = "省份名称过长")
    private String province;

    @Size(max = 30, message = "城市名称过长")
    private String city;

    @Size(max = 30, message = "区县名称过长")
    private String district;

    @NotBlank(message = "请填写详细地址")
    @Size(max = 200, message = "详细地址过长")
    private String detail;

    @Size(max = 20, message = "固定电话过长")
    private String telephone;

    @Size(max = 100, message = "邮箱过长")
    private String email;

    /** 家 / 公司 / 学校，选填 */
    @Size(max = 10, message = "标签过长")
    private String tag;

    /** 是否设为默认地址 */
    private Boolean isDefault;
}
