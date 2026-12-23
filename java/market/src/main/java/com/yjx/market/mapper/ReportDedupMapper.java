package com.yjx.market.mapper;

import com.yjx.market.pojo.entity.ReportDedup;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDateTime;

/**
 * 举报防重表 Mapper（Step 20）。
 * <p>
 * 不用 BaseMapper：这张表没有 id 自增主键，主键是 (item_id, reporter_id) 复合键，
 * MyBatis-Plus 的通用方法都基于单主键，用不上。
 * <p>
 * <b>并发安全的关键在 {@link #insertIgnore}</b>：
 * 用 {@code INSERT IGNORE} 而不是先查再插。两个请求同时到达时，
 * 数据库层保证只有一个能插入成功（返回 1），另一个返回 0 且不抛异常。
 * 如果用「先 select 再 insert」，两个请求可能都查到「不存在」，然后都插入。
 */
@Mapper
public interface ReportDedupMapper {

    /**
     * 占去重位。已有记录时不报错，返回 0。
     *
     * @return 1 = 首次举报；0 = 已有人举报过（3 天内还是 3 天外要看 last_time）
     */
    @Insert("INSERT IGNORE INTO report_dedup (item_id, reporter_id, last_time) "
            + "VALUES (#{itemId}, #{reporterId}, #{lastTime})")
    int insertIgnore(@Param("itemId") Long itemId,
                     @Param("reporterId") Long reporterId,
                     @Param("lastTime") LocalDateTime lastTime);

    /** 查最后一次举报时间；没举报过返回 null */
    @Select("SELECT last_time FROM report_dedup "
            + "WHERE item_id = #{itemId} AND reporter_id = #{reporterId}")
    LocalDateTime selectLastTime(@Param("itemId") Long itemId,
                                 @Param("reporterId") Long reporterId);

    /** 3 天后再举报时刷新时间 */
    @Update("UPDATE report_dedup SET last_time = #{lastTime} "
            + "WHERE item_id = #{itemId} AND reporter_id = #{reporterId}")
    int updateLastTime(@Param("itemId") Long itemId,
                       @Param("reporterId") Long reporterId,
                       @Param("lastTime") LocalDateTime lastTime);

    /** 查整行（需要判断更多字段时用） */
    @Select("SELECT item_id, reporter_id, last_time FROM report_dedup "
            + "WHERE item_id = #{itemId} AND reporter_id = #{reporterId}")
    ReportDedup selectOne(@Param("itemId") Long itemId,
                          @Param("reporterId") Long reporterId);
}
