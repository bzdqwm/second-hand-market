<script setup>
// 订单列表面板：买到的 / 卖出的共用一套 UI，差别只在「能点什么按钮」
//
// 按钮矩阵（谁看到什么）由后端返回的 myRole + status 共同决定，
// 前端不自己比对 buyerId/sellerId —— 角色判断只在一处，不重复实现。
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getBoughtOrders,
  getSoldOrders,
  shipOrder,
  confirmOrder,
  cancelOrder,
  ORDER_STATUS_TEXT,
  ORDER_STATUS_TYPE,
  ORDER_FILTERS
} from '../api/order'

const props = defineProps({
  // 'bought' = 我买到的；'sold' = 我卖出的
  role: { type: String, required: true }
})

const router = useRouter()

const rows = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const statusFilter = ref('')
const loading = ref(false)
// 正在操作的订单 id：同一个订单的按钮一起转圈，避免连点两次
const actingId = ref(null)

const isBuyer = props.role === 'bought'

async function load() {
  loading.value = true
  try {
    const fetch = isBuyer ? getBoughtOrders : getSoldOrders
    const data = await fetch({
      page: page.value,
      size: size.value,
      status: statusFilter.value || undefined
    })
    rows.value = data.records || []
    total.value = data.total || 0
  } catch (e) {
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onFilter(value) {
  if (statusFilter.value === value) return
  statusFilter.value = value
  page.value = 1
  load()
}

function onPageChange(p) {
  page.value = p
  load()
}

/**
 * 这笔订单当前能做什么。
 * 和后端的状态机 + 角色校验保持一致，前端只是决定「显示哪些按钮」。
 */
function actionsOf(order) {
  const out = []
  switch (order.status) {
    case 'UNPAID':
      // 「去付款」跳收银台，不在这里直接调接口——金额和收货信息得让用户看一遍
      if (isBuyer) out.push({ key: 'pay', label: '去付款', type: 'primary' })
      out.push({ key: 'cancel', label: '取消订单', type: '' })
      break
    case 'PAID':
      // 付了款之后：卖家能发货，双方都能取消（模拟退款）
      if (!isBuyer) out.push({ key: 'ship', label: '发货', type: 'primary' })
      out.push({ key: 'cancel', label: '取消订单', type: '' })
      break
    case 'SHIPPED':
      if (isBuyer) out.push({ key: 'confirm', label: '确认收货', type: 'primary' })
      break
    // COMPLETED / CANCELLED 是终态，没有操作
  }
  return out
}

const CONFIRM_TEXT = {
  ship: '确认已经发出去了吗？',
  confirm: '确认收到货了吗？确认后交易完成，商品会标记为已售出。',
  cancel: '确认取消这笔订单？商品会重新回到在售状态。'
}

const SUCCESS_TEXT = {
  ship: '已发货',
  confirm: '交易完成',
  cancel: '订单已取消'
}

const CALL = {
  ship: shipOrder,
  confirm: confirmOrder,
  cancel: cancelOrder
}

async function doAction(order, key) {
  // 付款要跳收银台，不在列表里直接调接口——用户需要看到金额、收货信息、支付方式
  if (key === 'pay') {
    router.push(`/pay/${order.orderId}`)
    return
  }

  if (actingId.value) return
  try {
    await ElMessageBox.confirm(CONFIRM_TEXT[key], '请确认', {
      confirmButtonText: '确定',
      cancelButtonText: '再想想',
      type: key === 'cancel' ? 'warning' : 'info'
    })
  } catch {
    return // 用户点了「再想想」
  }

  actingId.value = order.orderId
  try {
    await CALL[key](order.orderId)
    ElMessage.success(SUCCESS_TEXT[key])
    await load()
  } catch (e) {
    // 错误提示由拦截器统一弹（比如「当前订单状态是待付款，不能执行这个操作」）
    // 这里重新拉一次，把后端已经变化的状态同步过来
    await load()
  } finally {
    actingId.value = null
  }
}

function goItem(itemId) {
  if (itemId) router.push(`/item/${itemId}`)
}

onMounted(load)
</script>

<template>
  <div class="order-panel">
    <div class="filters">
      <span
        v-for="f in ORDER_FILTERS"
        :key="f.value"
        class="chip"
        :class="{ active: statusFilter === f.value }"
        @click="onFilter(f.value)"
      >
        {{ f.label }}
      </span>
      <span class="total">共 {{ total }} 笔</span>
    </div>

    <div v-if="loading && !rows.length" class="state">加载中…</div>

    <el-empty v-else-if="!rows.length" :description="isBuyer ? '还没有买过东西' : '还没有卖出过东西'" />

    <template v-else>
      <div v-for="order in rows" :key="order.orderId" class="order-row">
        <img
          v-if="order.itemCover"
          class="thumb"
          :src="order.itemCover"
          alt=""
          @click="goItem(order.itemId)"
        />
        <div v-else class="thumb thumb-empty" @click="goItem(order.itemId)">无图</div>

        <div class="order-main">
          <div class="order-title" @click="goItem(order.itemId)">{{ order.itemTitle }}</div>
          <div class="order-sub">
            <span>单号 {{ order.orderNo }}</span>
            <span class="dot">·</span>
            <span class="amount">¥{{ Number(order.amount).toFixed(2) }}</span>
          </div>
          <div class="order-time">
            {{ isBuyer ? '卖家' : '买家' }}：{{ isBuyer ? order.sellerNickname : order.buyerNickname }}
            <span class="dot">·</span>
            下单 {{ order.createTime }}
          </div>
          <!-- 收货信息：卖家靠这个发货，买家用来核对自己填的对不对 -->
          <div v-if="order.receiverName" class="order-receiver">
            收货 {{ order.receiverName }} {{ order.receiverPhone }}
            <span class="dot">·</span>
            {{ order.receiverAddress }}
            <div v-if="order.buyerNote" class="order-note">留言：{{ order.buyerNote }}</div>
          </div>
        </div>

        <el-tag class="order-status" effect="light" :type="ORDER_STATUS_TYPE[order.status]">
          {{ ORDER_STATUS_TEXT[order.status] || order.status }}
        </el-tag>

        <div class="order-actions">
          <el-button
            v-for="a in actionsOf(order)"
            :key="a.key"
            size="small"
            :type="a.type"
            :loading="actingId === order.orderId"
            :disabled="actingId !== null && actingId !== order.orderId"
            @click="doAction(order, a.key)"
          >
            {{ a.label }}
          </el-button>
          <span v-if="!actionsOf(order).length" class="no-action">—</span>
        </div>
      </div>

      <el-pagination
        v-if="total > size"
        class="pager"
        layout="prev, pager, next, total"
        :total="total"
        :page-size="size"
        :current-page="page"
        @current-change="onPageChange"
      />
    </template>
  </div>
</template>

<style scoped>
/* ---------- 状态筛选（和「我发布的」保持同一套外观） ---------- */
.filters {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-xs);
  padding-bottom: var(--space-sm);
  border-bottom: 1px solid var(--border-light);
}

.chip {
  padding: 5px 14px;
  border-radius: 999px;
  font-size: 13px;
  color: var(--text-body);
  background: var(--bg-page);
  cursor: pointer;
  user-select: none;
}

.chip:hover {
  color: var(--brand);
}

.chip.active {
  color: var(--brand-text);
  background: var(--brand);
}

.total {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-muted);
}

.state {
  padding: 40px 0;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
}

/* ---------- 每一笔订单 ---------- */
.order-row {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-sm) 0;
  border-bottom: 1px solid var(--border-light);
}

.thumb {
  width: 64px;
  height: 64px;
  border-radius: var(--radius-sm);
  object-fit: cover;
  flex-shrink: 0;
  background: var(--bg-page);
  cursor: pointer;
}

.thumb-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--text-muted);
}

.order-main {
  flex: 1;
  min-width: 0;
}

.order-title {
  font-size: 14px;
  color: var(--text-main);
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.order-title:hover {
  color: var(--brand);
}

.order-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-muted);
}

.amount {
  color: #e6a23c;
  font-weight: 600;
}

.order-time {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-muted);
}

.order-receiver {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-body);
  line-height: 1.5;
}

.order-note {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-muted);
}

.dot {
  margin: 0 4px;
}

.order-status {
  flex-shrink: 0;
}

.order-actions {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
  min-width: 120px;
  justify-content: flex-end;
}

.no-action {
  color: var(--text-muted);
  font-size: 12px;
}

.pager {
  margin-top: var(--space-md);
  justify-content: center;
}
</style>
