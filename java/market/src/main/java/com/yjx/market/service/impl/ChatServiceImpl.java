package com.yjx.market.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.yjx.market.common.chat.ChatSensitiveWordFilter;
import com.yjx.market.common.chat.OnlineUserRegistry;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.oss.ItemCoverResolver;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.mapper.ChatMessageMapper;
import com.yjx.market.mapper.ChatSessionMapper;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.UserMapper;
import com.yjx.market.pojo.dto.ChatSendDTO;
import com.yjx.market.pojo.entity.ChatMessage;
import com.yjx.market.pojo.entity.ChatSession;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.User;
import com.yjx.market.pojo.vo.ChatMessageVO;
import com.yjx.market.pojo.vo.ChatSessionVO;
import com.yjx.market.service.ChatService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;
import java.util.function.Function;
import java.util.stream.Collectors;

@Slf4j
@Service
@RequiredArgsConstructor
public class ChatServiceImpl implements ChatService {

    /** 一次最多拉多少条历史消息 */
    private static final int MAX_PAGE = 100;
    private static final int DEFAULT_PAGE = 30;

    /** 会话列表里最后一条消息摘要最多存多少字（够显示一行就行） */
    private static final int SUMMARY_MAX = 60;

    private final ChatSessionMapper sessionMapper;
    private final ChatMessageMapper messageMapper;
    private final ItemMapper itemMapper;
    private final UserMapper userMapper;
    private final ChatSensitiveWordFilter sensitiveFilter;
    private final OnlineUserRegistry onlineRegistry;
    private final ItemCoverResolver coverResolver;

    // ==================== 开会话 ====================

    @Override
    public Long openSession(Long userId, Long itemId) {
        Item item = itemMapper.selectById(itemId);
        if (item == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "商品不存在");
        }
        if (Objects.equals(item.getSellerId(), userId)) {
            // 自己跟自己聊天没有意义，而且会让「我的会话」列表里出现一条自己的
            throw new BusinessException(ResultCode.BAD_REQUEST, "不能和自己聊天");
        }

        // 先查：绝大多数情况下会话已经存在，走这条快路径
        ChatSession exist = findSession(itemId, userId);
        if (exist != null) {
            return exist.getId();
        }

        ChatSession session = new ChatSession();
        session.setItemId(itemId);
        session.setBuyerId(userId);
        session.setSellerId(item.getSellerId());
        // 同 ChatMessage.createTime：数据库默认值不会回读到实体上，自己赋
        session.setCreateTime(LocalDateTime.now());
        try {
            sessionMapper.insert(session);
            log.info("新建会话：sessionId={}, itemId={}, buyerId={}", session.getId(), itemId, userId);
            return session.getId();
        } catch (DuplicateKeyException e) {
            // 并发：两个请求同时点「联系卖家」，另一个先插进去了。
            // 唯一键 uk_item_buyer 挡住了这次，重新查出已存在的那个即可。
            ChatSession again = findSession(itemId, userId);
            if (again != null) {
                return again.getId();
            }
            throw e;
        }
    }

    private ChatSession findSession(Long itemId, Long buyerId) {
        return sessionMapper.selectOne(new LambdaQueryWrapper<ChatSession>()
                .eq(ChatSession::getItemId, itemId)
                .eq(ChatSession::getBuyerId, buyerId)
                .last("LIMIT 1"));
    }

    // ==================== 会话列表 ====================

    @Override
    public List<ChatSessionVO> listSessions(Long userId) {
        List<ChatSession> sessions = sessionMapper.selectList(new LambdaQueryWrapper<ChatSession>()
                .and(w -> w.eq(ChatSession::getBuyerId, userId).or().eq(ChatSession::getSellerId, userId))
                // 最近聊过的排最上面；还没说过话的（last_msg_time 为 null）按创建时间兜底
                .orderByDesc(ChatSession::getLastMsgTime)
                .orderByDesc(ChatSession::getId));
        if (sessions.isEmpty()) {
            return List.of();
        }

        List<Long> sessionIds = sessions.stream().map(ChatSession::getId).toList();

        // ① 未读数：一次 GROUP BY 全拿回来，不要每个会话查一次（那是 N+1）
        Map<Long, Long> unreadMap = new HashMap<>();
        for (Map<String, Object> row : messageMapper.countUnreadGroupBySession(sessionIds, userId)) {
            Long sid = ((Number) row.get("sessionId")).longValue();
            Long cnt = ((Number) row.get("cnt")).longValue();
            unreadMap.put(sid, cnt);
        }

        // ② 商品信息：批量查，不要循环单查
        Set<Long> itemIds = sessions.stream().map(ChatSession::getItemId).collect(Collectors.toSet());
        Map<Long, Item> itemMap = batchLoad(itemIds, itemMapper::selectBatchIds, Item::getId);

        // ③ 对端用户：买家看卖家，卖家看买家
        Set<Long> otherIds = new HashSet<>();
        for (ChatSession s : sessions) {
            otherIds.add(otherUserId(s, userId));
        }
        Map<Long, User> userMap = batchLoad(otherIds, userMapper::selectBatchIds, User::getId);

        List<ChatSessionVO> result = new ArrayList<>(sessions.size());
        for (ChatSession s : sessions) {
            ChatSessionVO vo = new ChatSessionVO();
            vo.setId(s.getId());
            vo.setItemId(s.getItemId());
            vo.setIAmBuyer(Objects.equals(s.getBuyerId(), userId));
            vo.setLastMsgContent(s.getLastMsgContent());
            vo.setLastMsgTime(s.getLastMsgTime());
            vo.setUnread(unreadMap.getOrDefault(s.getId(), 0L));

            Item item = itemMap.get(s.getItemId());
            if (item != null) {
                vo.setItemTitle(item.getTitle());
                // 封面存的是 OSS object key，必须签名才能访问，直接给前端就是破图
                vo.setItemCover(coverResolver.thumbUrl(item.getCoverUrl()));
            } else {
                vo.setItemTitle("（商品已删除）");
            }

            Long otherId = otherUserId(s, userId);
            vo.setOtherUserId(otherId);
            User other = userMap.get(otherId);
            if (other != null) {
                vo.setOtherNickname(other.getNickname() != null ? other.getNickname() : other.getUsername());
                vo.setOtherAvatar(other.getAvatar());
            }
            result.add(vo);
        }
        return result;
    }

    /** 会话里的「对端」是谁：我是买家就对端是卖家，反之亦然 */
    private Long otherUserId(ChatSession s, Long userId) {
        return Objects.equals(s.getBuyerId(), userId) ? s.getSellerId() : s.getBuyerId();
    }

    /** 批量查询后转成 id → 实体 的 Map，避免循环里查数据库 */
    private <T> Map<Long, T> batchLoad(Collection<Long> ids,
                                       Function<Collection<Long>, List<T>> loader,
                                       Function<T, Long> idGetter) {
        if (ids == null || ids.isEmpty()) {
            return Map.of();
        }
        List<T> rows = loader.apply(ids);
        Map<Long, T> map = new HashMap<>(rows.size());
        for (T row : rows) {
            map.put(idGetter.apply(row), row);
        }
        return map;
    }

    // ==================== 历史消息 ====================

    @Override
    public List<ChatMessageVO> listMessages(Long userId, Long sessionId, Long afterId, int limit) {
        ChatSession session = loadOwned(userId, sessionId);
        int size = limit <= 0 ? DEFAULT_PAGE : Math.min(limit, MAX_PAGE);

        List<ChatMessage> rows;
        boolean ascending;
        if (afterId != null && afterId > 0) {
            // 断线重连补消息：只要 id 比本地最大 id 大的，正序返回
            rows = messageMapper.selectList(new LambdaQueryWrapper<ChatMessage>()
                    .eq(ChatMessage::getSessionId, sessionId)
                    .gt(ChatMessage::getId, afterId)
                    // 按 id 排序而不是 create_time：create_time 只有秒级精度，
                    // 聊得快时同一秒好几条，排序结果不稳定，每次查出来顺序都可能不一样
                    .orderByAsc(ChatMessage::getId)
                    .last("LIMIT " + size));
            ascending = true;
        } else {
            // 首屏：取最新的 N 条，倒序查完再翻正，这样「最近的消息」优先
            rows = messageMapper.selectList(new LambdaQueryWrapper<ChatMessage>()
                    .eq(ChatMessage::getSessionId, sessionId)
                    .orderByDesc(ChatMessage::getId)
                    .last("LIMIT " + size));
            ascending = false;
        }

        List<ChatMessage> ordered = new ArrayList<>(rows);
        if (!ascending) {
            Collections.reverse(ordered);
        }
        return ordered.stream().map(m -> toVO(m, userId)).toList();
    }

    // ==================== 发消息 ====================

    @Override
    @Transactional
    public ChatMessageVO send(Long userId, Long sessionId, ChatSendDTO dto) {
        ChatSession session = loadOwned(userId, sessionId);

        String content = dto.getContent().trim();
        if (content.isEmpty()) {
            throw new BusinessException(ResultCode.BAD_REQUEST, "消息内容不能为空");
        }

        ChatMessage msg = new ChatMessage();
        msg.setSessionId(sessionId);
        msg.setSenderId(userId);
        msg.setContent(content);
        msg.setClientMsgId(dto.getClientMsgId());
        // 命中引流词只打标记，不拦。为什么要提示而不是拦截，见类末尾的注释
        msg.setFlagged(sensitiveFilter.hit(content) ? 1 : 0);
        msg.setIsRead(0);
        // 必须自己赋时间，不能指望数据库的 DEFAULT CURRENT_TIMESTAMP：
        // 那条默认值只在数据库内部生效，MyBatis 不会回读它，
        // 于是接口返回给前端的 createTime 是 null，前端拿到的时间就是空的。
        // withNano(0) 是为了和库里的精度对齐：DATETIME 只到秒，
        // 不抹掉纳秒的话，同一条消息「刚发出」和「之后从库里查」返回的时间会不一样。
        msg.setCreateTime(LocalDateTime.now().withNano(0));

        messageMapper.insertIgnoreDuplicate(msg);

        // ⚠️ 这里不能用 inserted == 0 判断「是否重复插入」。
        // MySQL Connector/J 默认 useAffectedRows=false，执行
        // INSERT ... ON DUPLICATE KEY UPDATE 时驱动返回的是「找到的行数」而不是
        // 「影响的行数」，所以重复命中时它照样返回 1，判断不出来。
        // 可靠的信号是自增主键有没有被回填：真的插进去了才有 id。
        if (msg.getId() == null) {
            // 幂等键重复：用户双击 / 重试。返回已有的那条，让对方不会收到两遍
            //
            // 但这里有个并发窗口：如果同一个 clientMsgId 的两条请求几乎同时到达，
            // 先到那条的事务可能还没提交，这里会查不到（未提交对其他事务不可见）。
            // 直接抛「发送失败」的话，用户看到失败、其实消息已经发出去了，
            // 再点一次才成功——所以查不到时短暂重试几次，别把并发当成失败。
            ChatMessage exist = null;
            for (int attempt = 0; attempt < 4 && exist == null; attempt++) {
                exist = messageMapper.selectOne(new LambdaQueryWrapper<ChatMessage>()
                        .eq(ChatMessage::getSessionId, sessionId)
                        .eq(ChatMessage::getClientMsgId, dto.getClientMsgId())
                        .last("LIMIT 1"));
                if (exist == null && attempt < 3) {
                    // 让出 40ms 等对方事务提交。这里不能用 Thread.sleep（会响应中断、
                    // 还得处理 InterruptedException），parkNanos 是纯等待、不抛异常
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(40));
                }
            }
            if (exist == null) {
                throw new BusinessException(ResultCode.BUSINESS_ERROR, "消息发送失败，请重试");
            }
            log.info("消息幂等命中：sessionId={}, clientMsgId={}", sessionId, dto.getClientMsgId());
            return toVO(exist, userId);
        }

        // 更新会话摘要：会话列表靠这两个字段排序和显示，不靠子查询
        ChatSession patch = new ChatSession();
        patch.setId(sessionId);
        patch.setLastMsgContent(summary(content));
        patch.setLastMsgTime(LocalDateTime.now());
        sessionMapper.updateById(patch);

        ChatMessageVO vo = toVO(msg, userId);

        // 落库成功之后才推送。顺序反了的话，推送成功但落库失败，
        // 对方会看到一条刷新就消失的消息，比收不到更让人怀疑平台。
        Long receiverId = otherUserId(session, userId);
        // 注意：给接收者的 VO 要按【接收者】的视角重新算 mine，
        // 不能直接把发送方那份塞过去。否则接收方看到的消息会标记成「我发的」，
        // 前端就会把它排在右边（自己那一侧）。
        ChatMessageVO forReceiver = toVO(msg, receiverId);
        int pushed = onlineRegistry.pushTo(receiverId, wsPayload(forReceiver));
        log.info("消息已发送：sessionId={}, senderId={}, receiverId={}, flagged={}, 推送到 {} 个连接",
                sessionId, userId, receiverId, vo.isFlagged(), pushed);

        return vo;
    }

    @Override
    public void markRead(Long userId, Long sessionId) {
        loadOwned(userId, sessionId); // 顺带校验归属
        messageMapper.update(null, new LambdaUpdateWrapper<ChatMessage>()
                .eq(ChatMessage::getSessionId, sessionId)
                .ne(ChatMessage::getSenderId, userId)
                .eq(ChatMessage::getIsRead, 0)
                .set(ChatMessage::getIsRead, 1));
    }

    // ==================== 工具 ====================

    /** 查会话并确认当前用户是参与方之一（买家或卖家） */
    private ChatSession loadOwned(Long userId, Long sessionId) {
        ChatSession session = sessionMapper.selectById(sessionId);
        if (session == null
                || !(Objects.equals(session.getBuyerId(), userId)
                     || Objects.equals(session.getSellerId(), userId))) {
            // 统一报「会话不存在」，不泄露「这个 id 存在但不是你的」
            throw new BusinessException(ResultCode.NOT_FOUND, "会话不存在");
        }
        return session;
    }

    private ChatMessageVO toVO(ChatMessage m, Long userId) {
        ChatMessageVO vo = new ChatMessageVO();
        vo.setId(m.getId());
        vo.setSessionId(m.getSessionId());
        vo.setSenderId(m.getSenderId());
        vo.setContent(m.getContent());
        vo.setMine(Objects.equals(m.getSenderId(), userId));
        boolean flagged = Objects.equals(m.getFlagged(), 1);
        vo.setFlagged(flagged);
        vo.setFlagTip(flagged ? ChatSensitiveWordFilter.WARN_TIP : null);
        vo.setRead(Objects.equals(m.getIsRead(), 1));
        vo.setCreateTime(m.getCreateTime());
        return vo;
    }

    /** 抽一句话塞进会话列表，太长就截断加省略号 */
    private String summary(String content) {
        if (content.length() <= SUMMARY_MAX) {
            return content;
        }
        return content.substring(0, SUMMARY_MAX) + "…";
    }

    /**
     * WebSocket 推送的消息格式。
     * <p>
     * 用 {@code type} 区分事件类型，前端一个 ws.onmessage 就能分发：
     * 以后加「对方正在输入」「消息已读回执」都只是新的 type，不用改通道。
     */
    private Map<String, Object> wsPayload(ChatMessageVO vo) {
        return Map.of("type", "CHAT_MESSAGE", "data", vo);
    }
}
