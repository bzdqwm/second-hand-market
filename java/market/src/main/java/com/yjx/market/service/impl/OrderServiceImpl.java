package com.yjx.market.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.oss.ItemCoverResolver;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.UserMapper;
import com.yjx.market.mapper.TradeOrderMapper;
import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.User;
import com.yjx.market.pojo.entity.TradeOrder;
import com.yjx.market.pojo.enums.OrderStatus;
import com.yjx.market.pojo.vo.OrderCreateVO;
import com.yjx.market.pojo.vo.OrderVO;
import com.yjx.market.pojo.vo.PageVO;
import com.yjx.market.service.OrderService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 订单实现（Step 17 第一段 + 第二段）。
 * <p>
 * 要防的三件事：超卖、重复提交、价格篡改；再加上状态流转的并发覆盖。
 * <p>
 * <b>为什么用 TransactionTemplate 而不是 @Transactional</b>：
 * 撞到幂等键时，本次事务必须回滚（把已经锁掉的商品还回去），
 * 但紧接着还要<b>在事务外</b>查一次第一次那笔订单返回给用户。
 * @Transactional 方法一旦抛异常，方法体后半段就不会执行了，
 * 只能靠调用方去 catch——而调用方如果在同一个类，自调用不走代理、事务直接失效。
 */
@Slf4j
@Service
public class OrderServiceImpl implements OrderService {

    /** 商品可下单的状态 */
    private static final String ITEM_ON_SALE = "ON_SALE";

    private static final DateTimeFormatter ORDER_NO_FMT =
            DateTimeFormatter.ofPattern("yyyyMMddHHmmss");

    /** 分页大小上限，防止前端传 100000 */
    private static final long MAX_PAGE_SIZE = 50;

    private final ItemMapper itemMapper;
    private final TradeOrderMapper orderMapper;
    private final UserMapper userMapper;
    private final TransactionTemplate transactionTemplate;
    private final ItemCoverResolver coverResolver;

    public OrderServiceImpl(ItemMapper itemMapper,
                            TradeOrderMapper orderMapper,
                            UserMapper userMapper,
                            PlatformTransactionManager transactionManager,
                            ItemCoverResolver coverResolver) {
        this.itemMapper = itemMapper;
        this.orderMapper = orderMapper;
        this.userMapper = userMapper;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.coverResolver = coverResolver;
    }

    // ==================== 下单 ====================

    @Override
    public OrderCreateVO create(Long buyerId, OrderCreateDTO dto) {
        // ① 幂等预检查：用户狂点时第 2~5 个请求在这就被拦下，不用白跑一遍 UPDATE
        TradeOrder exist = findByIdemKey(dto.getIdemKey());
        if (exist != null) {
            log.info("幂等命中，返回已有订单：idemKey={}, orderNo={}",
                    dto.getIdemKey(), exist.getOrderNo());
            return toCreateVO(exist);
        }

        // ② 事务内：查商品 → 校验 → 锁定 → 写订单
        try {
            return transactionTemplate.execute(status -> doCreate(buyerId, dto));
        } catch (DuplicateOrderException e) {
            // 真并发：两个请求同时通过了①，一个先插成功，这个撞了唯一键。
            // 此刻本次事务已回滚（商品锁定也撤销了），把第一次那笔查出来返回。
            TradeOrder first = findByIdemKey(dto.getIdemKey());
            if (first == null) {
                throw new BusinessException("下单失败，请重试");
            }
            log.info("并发重复提交，返回首次订单：idemKey={}, orderNo={}",
                    dto.getIdemKey(), first.getOrderNo());
            return toCreateVO(first);
        }
    }

    private OrderCreateVO doCreate(Long buyerId, OrderCreateDTO dto) {
        Item item = itemMapper.selectById(dto.getItemId());
        if (item == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "商品不存在");
        }
        if (item.getSellerId().equals(buyerId)) {
            throw new BusinessException("不能购买自己发布的商品");
        }
        if (!ITEM_ON_SALE.equals(item.getStatus())) {
            throw new BusinessException("商品已下架或已售出");
        }

        // 乐观锁锁定（不是 SOLD：还没付款，不能算卖掉）
        int affected = itemMapper.markLocked(item.getId(), item.getVersion());
        if (affected == 0) {
            throw new BusinessException("手慢了，商品刚被别人买走");
        }

        TradeOrder order = new TradeOrder();
        order.setOrderNo(generateOrderNo());
        order.setItemId(item.getId());
        order.setBuyerId(buyerId);
        order.setSellerId(item.getSellerId());
        // ★ 金额只认库里的价格，DTO 里根本没有金额字段
        order.setAmount(item.getPrice());
        order.setStatus(OrderStatus.UNPAID.name());
        order.setIdemKey(dto.getIdemKey());
        // 收货信息在下单时就落库：没地址没电话，卖家根本发不了货
        order.setReceiverName(dto.getReceiverName());
        order.setReceiverPhone(dto.getReceiverPhone());
        order.setReceiverAddress(dto.getReceiverAddress());
        order.setBuyerNote(dto.getBuyerNote());

        int rows = orderMapper.insertIgnoreDuplicate(order);
        if (rows == 0) {
            throw new DuplicateOrderException();
        }

        log.info("下单成功：orderNo={}, itemId={}, buyerId={}, amount={}",
                order.getOrderNo(), item.getId(), buyerId, item.getPrice());
        return toCreateVO(order);
    }

    // ==================== 状态流转 ====================

    @Override
    public void pay(Long buyerId, Long orderId) {
        TradeOrder order = loadForAction(orderId, buyerId, Actor.BUYER);
        OrderStatus current = OrderStatus.of(order.getStatus());
        OrderStatus next = current.requireCanGoTo(OrderStatus.PAID);

        // 状态和付款时间一起写，带旧状态条件防并发覆盖
        applyTransit(order, next, LocalDateTime.now(), null);
        log.info("订单付款：orderNo={}, buyerId={}", order.getOrderNo(), buyerId);
    }

    @Override
    public void ship(Long sellerId, Long orderId) {
        TradeOrder order = loadForAction(orderId, sellerId, Actor.SELLER);
        OrderStatus current = OrderStatus.of(order.getStatus());
        OrderStatus next = current.requireCanGoTo(OrderStatus.SHIPPED);

        applyTransit(order, next, null, null);
        log.info("订单发货：orderNo={}, sellerId={}", order.getOrderNo(), sellerId);
    }

    @Override
    public void confirm(Long buyerId, Long orderId) {
        TradeOrder order = loadForAction(orderId, buyerId, Actor.BUYER);
        OrderStatus current = OrderStatus.of(order.getStatus());
        OrderStatus next = current.requireCanGoTo(OrderStatus.COMPLETED);

        // 收货要同时动两样东西：订单完成 + 商品真正卖出。
        // 必须在同一个事务里——否则可能出现「订单完成了但商品还锁着」。
        transactionTemplate.executeWithoutResult(status -> {
            applyTransit(order, next, null, LocalDateTime.now());

            int rows = itemMapper.markSold(order.getItemId());
            if (rows == 0) {
                // 商品不在 LOCKED 状态，数据不一致，回滚整笔
                throw new BusinessException("商品状态异常，无法完成交易");
            }
            log.info("订单收货完成：orderNo={}, itemId={}", order.getOrderNo(), order.getItemId());
        });
    }

    @Override
    public void cancel(Long userId, Long orderId) {
        // 买家、卖家都能取消（卖家不发货、买家后悔）
        TradeOrder order = loadForAction(orderId, userId, Actor.ANY);
        OrderStatus current = OrderStatus.of(order.getStatus());
        OrderStatus next = current.requireCanGoTo(OrderStatus.CANCELLED);

        transactionTemplate.executeWithoutResult(status -> {
            applyTransit(order, next, null, null);
            // 商品还回在售。update 带 status='LOCKED' 条件，
            // 万一卖家已经手动下架了，这里不会把它错误地重新上架。
            int rows = itemMapper.releaseLock(order.getItemId());
            log.info("订单取消：orderNo={}, operator={}, 商品还原 {} 行",
                    order.getOrderNo(), userId, rows);
        });
    }

    /** 谁能操作这笔订单 */
    private enum Actor {
        /** 只有买家 */
        BUYER,
        /** 只有卖家 */
        SELLER,
        /** 买卖双方都行 */
        ANY
    }

    /**
     * 加载订单 + 校验权限 + 校验状态。
     * <p>
     * 三个动作（付款/发货/收货/取消）共用这一段，保证不会有谁忘了校验角色或状态。
     */
    private TradeOrder loadForAction(Long orderId, Long userId, Actor actor) {
        TradeOrder order = orderMapper.selectById(orderId);
        if (order == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "订单不存在");
        }

        boolean isBuyer = order.getBuyerId().equals(userId);
        boolean isSeller = order.getSellerId().equals(userId);

        boolean allowed = switch (actor) {
            case BUYER -> isBuyer;
            case SELLER -> isSeller;
            case ANY -> isBuyer || isSeller;
        };
        if (!allowed) {
            throw new BusinessException(ResultCode.FORBIDDEN, "无权操作这笔订单");
        }
        return order;
    }

    /**
     * 执行状态流转。影响 0 行 = 在我读完状态到写之间别人改了，直接拒绝。
     */
    private void applyTransit(TradeOrder order, OrderStatus to,
                              LocalDateTime payTime, LocalDateTime finishTime) {
        OrderStatus from = OrderStatus.of(order.getStatus());
        int rows = orderMapper.transit(order.getId(), from.name(), to.name(), payTime, finishTime);
        if (rows == 0) {
            throw new BusinessException("订单状态已变更，请刷新后重试");
        }
    }

    // ==================== 查询 ====================

    @Override
    public PageVO<OrderVO> myBought(Long buyerId, long page, long size, String status) {
        PageVO<OrderVO> vo = pageOrders(page, size, status,
                w -> w.eq(TradeOrder::getBuyerId, buyerId));
        vo.getRecords().forEach(r -> r.setMyRole("BUYER"));
        return vo;
    }

    @Override
    public PageVO<OrderVO> mySold(Long sellerId, long page, long size, String status) {
        PageVO<OrderVO> vo = pageOrders(page, size, status,
                w -> w.eq(TradeOrder::getSellerId, sellerId));
        vo.getRecords().forEach(r -> r.setMyRole("SELLER"));
        return vo;
    }

    private PageVO<OrderVO> pageOrders(long page, long size, String status,
                                       Function<LambdaQueryWrapper<TradeOrder>, LambdaQueryWrapper<TradeOrder>> scoped) {
        long safePage = Math.max(1, page);
        long safeSize = Math.min(Math.max(1, size), MAX_PAGE_SIZE);

        LambdaQueryWrapper<TradeOrder> wrapper = new LambdaQueryWrapper<>();
        if (status != null && !status.isBlank()) {
            // 前端传脏值就不加条件，别因为一个筛选把整个列表搞成空的
            try {
                wrapper.eq(TradeOrder::getStatus, OrderStatus.of(status).name());
            } catch (BusinessException ignored) {
                // 忽略非法状态筛选
            }
        }
        scoped.apply(wrapper);
        wrapper.orderByDesc(TradeOrder::getCreateTime).orderByDesc(TradeOrder::getId);

        IPage<TradeOrder> result = orderMapper.selectPage(new Page<>(safePage, safeSize), wrapper);
        if (result.getRecords().isEmpty()) {
            return PageVO.of(result, Collections.emptyList());
        }
        return PageVO.of(result, toVOList(result.getRecords()));
    }

    @Override
    public OrderVO detail(Long userId, Long orderId) {
        TradeOrder order = orderMapper.selectById(orderId);
        if (order == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "订单不存在");
        }
        // 只有买卖双方能看
        if (!order.getBuyerId().equals(userId) && !order.getSellerId().equals(userId)) {
            throw new BusinessException(ResultCode.FORBIDDEN, "无权查看这笔订单");
        }
        OrderVO vo = toVOList(List.of(order)).get(0);
        vo.setMyRole(order.getBuyerId().equals(userId) ? "BUYER" : "SELLER");
        return vo;
    }

    // ==================== 转换 ====================

    /**
     * 批量转 VO：一次性把商品和用户捞出来，避免每行查三次库（N+1）。
     */
    private List<OrderVO> toVOList(List<TradeOrder> orders) {
        Set<Long> itemIds = orders.stream().map(TradeOrder::getItemId).collect(Collectors.toSet());
        Set<Long> userIds = orders.stream()
                .flatMap(o -> java.util.stream.Stream.of(o.getBuyerId(), o.getSellerId()))
                .collect(Collectors.toSet());

        Map<Long, Item> itemMap = itemIds.isEmpty() ? Map.of()
                : itemMapper.selectBatchIds(itemIds).stream()
                        .collect(Collectors.toMap(Item::getId, Function.identity()));
        Map<Long, User> userMap = userIds.isEmpty() ? Map.of()
                : userMapper.selectBatchIds(userIds).stream()
                        .collect(Collectors.toMap(User::getId, Function.identity()));

        return orders.stream().map(o -> {
            OrderVO vo = new OrderVO();
            vo.setOrderId(o.getId());
            vo.setOrderNo(o.getOrderNo());
            vo.setStatus(o.getStatus());
            vo.setStatusLabel(OrderStatus.of(o.getStatus()).label());
            vo.setAmount(o.getAmount());
            vo.setCreateTime(o.getCreateTime());
            vo.setPayTime(o.getPayTime());
            vo.setFinishTime(o.getFinishTime());
            vo.setBuyerId(o.getBuyerId());
            vo.setSellerId(o.getSellerId());

            Item item = itemMap.get(o.getItemId());
            vo.setItemId(o.getItemId());
            vo.setItemTitle(item == null ? "（商品已删除）" : item.getTitle());
            // 封面必须签名：cover_url 存的是 OSS object key，不是可访问的 URL。
            // 直接塞给前端就是一张破图（订单列表之前就是这个 bug）。
            vo.setItemCover(item == null ? null : coverResolver.thumbUrl(item.getCoverUrl()));

            User buyer = userMap.get(o.getBuyerId());
            User seller = userMap.get(o.getSellerId());
            vo.setBuyerNickname(buyer == null ? "（用户已注销）" : buyer.getNickname());
            vo.setSellerNickname(seller == null ? "（用户已注销）" : seller.getNickname());

            vo.setReceiverName(o.getReceiverName());
            vo.setReceiverPhone(o.getReceiverPhone());
            vo.setReceiverAddress(o.getReceiverAddress());
            vo.setBuyerNote(o.getBuyerNote());
            return vo;
        }).toList();
    }

    private TradeOrder findByIdemKey(String idemKey) {
        return orderMapper.selectOne(new LambdaQueryWrapper<TradeOrder>()
                .eq(TradeOrder::getIdemKey, idemKey)
                .last("LIMIT 1"));
    }

    private String generateOrderNo() {
        return LocalDateTime.now().format(ORDER_NO_FMT)
                + String.format("%04d", ThreadLocalRandom.current().nextInt(10_000));
    }

    private OrderCreateVO toCreateVO(TradeOrder order) {
        OrderCreateVO vo = new OrderCreateVO();
        vo.setOrderId(order.getId());
        vo.setOrderNo(order.getOrderNo());
        vo.setItemId(order.getItemId());
        vo.setAmount(order.getAmount());
        vo.setStatus(order.getStatus());
        return vo;
    }

    /**
     * 内部信号：幂等键撞了，需要回滚本次事务。
     * 不走 BusinessException，因为它会被全局异常处理器当成「返回给用户的错误」；
     * 而这个异常在 create() 里就被消化掉了，用户最终看到的是「下单成功」。
     */
    private static class DuplicateOrderException extends RuntimeException {
        DuplicateOrderException() {
            super("幂等键重复，回滚本次事务");
        }
    }
}