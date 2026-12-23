package com.yjx.market.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.yjx.market.pojo.entity.Report;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDateTime;
import java.util.List;

/**
 * 举报历史表 Mapper（Step 20）。
 * <p>
 * 这张表只增不改（处置时改 status 除外），没有唯一索引。
 * 防重复在 {@link ReportDedupMapper}。
 */
@Mapper
public interface ReportMapper extends BaseMapper<Report> {

    /**
     * 按状态取全部举报，按时间倒序。
     * <p>
     * <b>为什么不直接 SQL 分组分页</b>：这道题的输出是「按商品聚合」的树形结构
     * （一个商品下面挂 N 条举报），SQL 分组只能给出计数，明细还得再查一次。
     * 举报总量只有几十条，一次全取回来在应用层聚合更简单，也不用写复杂 SQL。
     */
    @Select("SELECT * FROM report WHERE status = #{status} "
            + "ORDER BY create_time DESC")
    List<Report> selectByStatus(@Param("status") String status);

    /** 查某件商品的所有举报（不分状态），用于详情展示 */
    @Select("SELECT * FROM report WHERE item_id = #{itemId} ORDER BY create_time DESC")
    List<Report> selectByItemId(@Param("itemId") Long itemId);

    /**
     * 处置某件商品下所有待处理的举报。
     * <p>
     * 按 {@code itemId} 而不是 reportId：管理员下架时报废的是<b>商品</b>，
     * 不是某一条举报。一次操作把该商品所有 PENDING 一起结掉，
     * 否则列表里会残留一堆「这件商品的举报」。
     *
     * @return 影响了多少条
     */
    @Update("UPDATE report SET status = #{status}, handle_result = #{result}, "
            + "handler_id = #{handlerId}, handle_time = #{handleTime} "
            + "WHERE item_id = #{itemId} AND status = 'PENDING'")
    int handleByItemId(@Param("itemId") Long itemId,
                       @Param("status") String status,
                       @Param("result") String result,
                       @Param("handlerId") Long handlerId,
                       @Param("handleTime") LocalDateTime handleTime);
}
