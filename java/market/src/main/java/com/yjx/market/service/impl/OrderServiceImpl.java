package com.yjx.market.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.yjx.market.common.exception.BusinessException;
import com.yjx.market.common.result.ResultCode;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.mapper.TradeOrderMapper;
import com.yjx.market.pojo.dto.OrderCreateDTO;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.entity.TradeOrder;
import com.yjx.market.pojo.vo.OrderCreateVO;
import com.yjx.market.service.OrderService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.concurrent.ThreadLocalRandom;

/**
 * 下单实现（Step 17 第一段）。
 * <p>
 * 这步真正要防的不是"插一条订单"，是三个并发问题：
 * <ol>
 *   <li><b>超卖</b>：两个人同时买同一件 → 靠 {@link ItemMapper#markSold} 一条原子 UPDATE；</li>
 *   <li><b>重复提交</b>：用户狂点 / 网络重试 → 靠前端幂等键 + 数据库唯一约束；</li>
 *   <li><b>价格篡改</b>：改请求体把价格改低 → 金额只认库里的 {@code item.price}。</li>
 * </ol>
 * <p>
 * <b>为什么用 TransactionTemplate 而不是 @Transactional</b>：
 * 撞到幂等键时，本次事务必须回滚（把已经扣掉的商品还回去），
 * 但紧接着还要<b>在事务外</b>查一次第一次那笔订单返回给用户。
 * @Transactional 方法一旦抛异常，方法体后半段就不会执行了，
 * 只能靠调用方去 catch——而调用方如果是同一个类，自调用不走代理，事务直接失效。
 * TransactionTemplate 把「事务边界」变成显式的代码块，catch 完还能继续往下走，最省事。
 */
@Slf4j
@Service
public class OrderServiceImpl implements OrderService {

    /** 订单表 status 取值，和 init.sql 的注释一致 */
    private static final String STATUS_UNPAID = "UNPAID";

    /** 商品可下单的状态 */
    private static final String ITEM_ON_SALE = "ON_SALE";

    private static final DateTimeFormatter ORDER_NO_FMT =
            DateTimeFormatter.ofPattern("yyyyMMddHHmmss");

    private final ItemMapper itemMapper;
    private final TradeOrderMapper orderMapper;
    private final TransactionTemplate transactionTemplate;

    public OrderServiceImpl(ItemMapper itemMapper,
                            TradeOrderMapper orderMapper,
                            PlatformTransactionManager transactionManager) {
        this.itemMapper = itemMapper;
        this.orderMapper = orderMapper;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
    }

    @Override
    public OrderCreateVO create(Long buyerId, OrderCreateDTO dto) {
        // ① 幂等预检查
        //    用户狂点的场景，第 2~5 个请求到达时第一个事务早提交完了，
        //    这里一次索引查询就能命中，不用白跑一遍 UPDATE。
        TradeOrder exist = findByIdemKey(dto.getIdemKey());
        if (exist != null) {
            log.info("幂等命中，返回已有订单：idemKey={}, orderNo={}",
                    dto.getIdemKey(), exist.getOrderNo());
            return toVO(exist);
        }

        // ② 事务内：查商品 → 校验 → 扣减 → 写订单
        try {
            return transactionTemplate.execute(status -> doCreate(buyerId, dto));
        } catch (DuplicateOrderException e) {
            // 真并发：两个请求同时通过了①，一个先插成功，这个撞了唯一键。
            // 此刻本次事务已经回滚（商品扣减也撤销了），把第一次那笔查出来返回。
            TradeOrder first = findByIdemKey(dto.getIdemKey());
            if (first == null) {
                // 幂等键命中了却没查到订单？理论上不可能，防御一下
                throw new BusinessException("下单失败，请重试");
            }
            log.info("并发重复提交，返回首次订单：idemKey={}, orderNo={}",
                    dto.getIdemKey(), first.getOrderNo());
            return toVO(first);
        }
    }

    /**
     * 真正干活的部分，必须跑在事务里：扣商品和写订单要么都成，要么都不成。
     */
    private OrderCreateVO doCreate(Long buyerId, OrderCreateDTO dto) {
        // ① 查商品（拿价格、卖家、版本号）
        Item item = itemMapper.selectById(dto.getItemId());
        if (item == null) {
            throw new BusinessException(ResultCode.NOT_FOUND, "商品不存在");
        }

        // ② 校验：这两条前端也会挡，但后端必须再挡一次——
        //    前端只是体验，挡得住的是改请求体的人
        if (item.getSellerId().equals(buyerId)) {
            throw new BusinessException("不能购买自己发布的商品");
        }
        if (!ITEM_ON_SALE.equals(item.getStatus())) {
            throw new BusinessException("商品已下架或已售出");
        }

        // ③ 乐观锁扣减：一条 UPDATE 同时判「还在售吗」「版本号还是我读到的那个吗」
        int affected = itemMapper.markSold(item.getId(), item.getVersion());
        if (affected == 0) {
            // 影响 0 行 = 在我读完到写之间，状态或版本变了——被别人抢先了
            throw new BusinessException("手慢了，商品刚被别人买走");
        }

        // ④ 写订单
        TradeOrder order = new TradeOrder();
        order.setOrderNo(generateOrderNo());
        order.setItemId(item.getId());
        order.setBuyerId(buyerId);
        order.setSellerId(item.getSellerId());
        // ★ 金额只认库里的价格，绝不取前端传的
        order.setAmount(item.getPrice());
        order.setStatus(STATUS_UNPAID);
        order.setIdemKey(dto.getIdemKey());

        int rows = orderMapper.insertIgnoreDuplicate(order);
        if (rows == 0) {
            // 幂等键已存在 → 抛出去让整个事务回滚（连上面那次商品扣减一起撤销）
            throw new DuplicateOrderException();
        }

        log.info("下单成功：orderNo={}, itemId={}, buyerId={}, amount={}",
                order.getOrderNo(), item.getId(), buyerId, item.getPrice());
        return toVO(order);
    }

    private TradeOrder findByIdemKey(String idemKey) {
        return orderMapper.selectOne(new LambdaQueryWrapper<TradeOrder>()
                .eq(TradeOrder::getIdemKey, idemKey)
                .last("LIMIT 1"));
    }

    /**
     * 订单号：14 位时间 + 4 位随机。
     * 不做全局自增序列——这个项目没有多机部署的诉求，撞号的概率已经足够小
     * （同一秒内 4 位随机撞上才失败，而且真撞了也只是被当成重复提交，不会错单）。
     */
    private String generateOrderNo() {
        return LocalDateTime.now().format(ORDER_NO_FMT)
                + String.format("%04d", ThreadLocalRandom.current().nextInt(10_000));
    }

    private OrderCreateVO toVO(TradeOrder order) {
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
     * <p>
     * 不直接用 BusinessException，是因为它会被 {@code @Transactional} 和全局异常处理器
     * 当成「要返回给用户的错误」；而这个异常我们在 {@link #create} 里就捕获消化掉了，
     * 用户最终看到的是「下单成功 + 第一次那个订单」。
     */
    private static class DuplicateOrderException extends RuntimeException {
        DuplicateOrderException() {
            super("幂等键重复，回滚本次事务");
        }
    }
}