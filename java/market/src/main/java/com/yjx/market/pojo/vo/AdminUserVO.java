package com.yjx.market.pojo.vo;

import lombok.Data;

import java.time.LocalDateTime;

/**
 * 管理端用户列表的一行（Step 20）。
 * <p>
 * 不返回密码（实体上已 {@code @JsonIgnore}，这里再确认一次：VO 里根本不放这个字段）。
 */
@Data
public class AdminUserVO {

    private Long id;

    private String username;

    private String nickname;

    private String avatar;

    /** USER / ADMIN */
    private String role;

    /** 1 正常 / 0 封禁 */
    private Integer status;

    private LocalDateTime createTime;

    /** 名下在售商品数。封禁前让管理员知道会下架几件 */
    private Integer onSaleCount;
}
