package com.yjx.market.pojo.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 用户收货地址簿。
 * <p>
 * 为什么要单独一张表而不是让用户下单时手打：二手交易一个人会买很多次，
 * 每次重填省市区+详细地址+姓名+手机号，四五个字段敲下来很烦，
 * 而且容易敲错手机号导致快递联系不上。
 */
@Data
@TableName("user_address")
public class UserAddress {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 所属用户 */
    private Long userId;

    /** 收货人 */
    private String receiverName;

    /** 手机号 */
    private String receiverPhone;

    private String province;

    private String city;

    private String district;

    /** 详细地址：道路、小区、单元楼、门牌号 */
    private String detail;

    /** 固定电话（选填） */
    private String telephone;

    /** 邮箱（选填） */
    private String email;

    /** 标签：家 / 公司 / 学校 */
    private String tag;

    /** 1 = 默认地址。一个人最多一个默认 */
    private Integer isDefault;

    private LocalDateTime createTime;
}
