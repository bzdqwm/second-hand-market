package com.yjx.market.pojo.dto;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

/**
 * 文案采纳回写（Step 16）。
 * <p>
 * 只认 logId，不认「用了哪段文本」——采纳率统计要的是「这次 AI 调用有没有被采纳」这个事实，
 * 文本比对做不到（用户改个标点就不一样了）。
 */
@Data
public class DescribeAcceptedDTO {

    /** ai_call_log 主键，来自流式响应结束前那一帧 {"logId": 123} */
    @NotNull(message = "logId 不能为空")
    private Long logId;
}