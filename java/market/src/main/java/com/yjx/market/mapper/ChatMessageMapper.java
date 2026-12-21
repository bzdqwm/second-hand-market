package com.yjx.market.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.yjx.market.pojo.entity.ChatMessage;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Collection;
import java.util.List;
import java.util.Map;

@Mapper
public interface ChatMessageMapper extends BaseMapper<ChatMessage> {

    /**
     * 一次查出多个会话的未读数。
     * <p>
     * <b>为什么单独写这条 SQL：</b>会话列表有 N 个会话，如果每个都查一次未读数，
     * 就是教科书式的 N+1 查询（20 个会话 = 21 次 SQL）。
     * 这里用一次 GROUP BY 全拿回来，再在内存里拼。
     *
     * @param sessionIds 会话 id 列表
     * @param userId     当前用户——只统计「别人发给我且我没读」的
     * @return 每行 { session_id, cnt }
     */
    @Select("""
            <script>
            SELECT session_id AS sessionId, COUNT(*) AS cnt
            FROM chat_message
            WHERE session_id IN
            <foreach collection="sessionIds" item="sid" open="(" separator="," close=")">#{sid}</foreach>
              AND sender_id &lt;&gt; #{userId}
              AND is_read = 0
            GROUP BY session_id
            </script>
            """)
    List<Map<String, Object>> countUnreadGroupBySession(@Param("sessionIds") Collection<Long> sessionIds,
                                                        @Param("userId") Long userId);

    /**
     * 幂等插入消息。
     * <p>
     * {@code ON DUPLICATE KEY UPDATE id = id} 的意思是「撞了唯一键就什么也不做」，
     * 靠的是 {@code uk_client_msg (session_id, client_msg_id)} 这条唯一索引。
     * <p>
     * 为什么不先 SELECT 再 INSERT：两个请求同时到达时，都查到「没有」，
     * 然后都去插——这叫 check-then-act 竞态。交给数据库的唯一索引判断才是原子的。
     *
     * @return 1 = 新插入；0 = 幂等键已存在（重复发送）
     */
    @Insert("""
            INSERT INTO chat_message
                (session_id, sender_id, content, client_msg_id, flagged, is_read)
            VALUES
                (#{sessionId}, #{senderId}, #{content}, #{clientMsgId}, #{flagged}, #{isRead})
            ON DUPLICATE KEY UPDATE id = id
            """)
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insertIgnoreDuplicate(ChatMessage message);
}
