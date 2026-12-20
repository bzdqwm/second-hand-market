<script setup>
// 收银台：参考京东的布局——左边订单信息，右边支付方式
//
// 两种进入方式：
//   ① /pay/new?itemId=1   —— 详情页点「立即购买」直接进来，此时订单还没创建，
//                            收货信息在这里填，点「立即支付」才下单+付款
//   ② /pay/{orderId}      —— 从「我买到的」点「去付款」进来，订单已经存在，信息只读
//
// 为什么新单要在这里下单而不是详情页先下：
// 京东也是这个流程——点「立即购买」进确认页，确认无误才提交。先下单再让用户填地址，
// 万一填一半放弃了，商品被白锁 15 分钟，别人买不了。
//
// ⚠️ 没有接真实支付渠道。微信/支付宝是 disabled 的，只有「模拟支付」能点，
// 页面上也写明了「演示环境，不会真的扣款」。假装能付钱比没有这页更糟。
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowRight } from '@element-plus/icons-vue'
import { getItemDetail } from '../api/item'
import { createOrder, getOrderDetail, payOrder, cancelOrder } from '../api/order'
import { getAddressList } from '../api/address'
import AddressPicker from '../components/AddressPicker.vue'

const route = useRoute()
const router = useRouter()

/** 和 backend 的 market.order.unpaid-timeout-minutes 保持一致 */
const UNPAID_MINUTES = 15

/** true = 还没下单，页面里填收货信息；false = 订单已存在 */
const isNew = computed(() => route.params.id === 'new')

const item = ref(null) // 新单模式：商品
const order = ref(null) // 老单模式：订单
const loading = ref(false)
const failed = ref('')
const paying = ref(false)
const remaining = ref(0)
let timer = null
// 幂等键：点「立即支付」那一刻生成一次，失败重试复用同一个
let idemKey = null

// ---- 收货地址 ----
const addressList = ref([])
const selectedAddress = ref(null) // 新单模式下选中的地址
const pickerVisible = ref(false)

const METHODS = [
  { key: 'mock', label: '模拟支付', hint: '演示用，不会真的扣款', available: true },
  { key: 'wechat', label: '微信支付', hint: '未接入', available: false },
  { key: 'alipay', label: '支付宝', hint: '未接入', available: false }
]
const method = ref('mock')

// ---- 统一取数：新单看 item，老单看 order ----
const goods = computed(() => {
  if (isNew.value) {
    return {
      cover: item.value?.coverUrl || item.value?.images?.[0]?.thumbUrl,
      title: item.value?.title,
      amount: item.value?.price,
      itemId: item.value?.id
    }
  }
  return {
    cover: order.value?.itemCover,
    title: order.value?.itemTitle,
    amount: order.value?.amount,
    itemId: order.value?.itemId
  }
})

const receiver = computed(() => {
  if (!isNew.value) {
    return {
      receiverName: order.value?.receiverName,
      receiverPhone: order.value?.receiverPhone,
      receiverAddress: order.value?.receiverAddress,
      buyerNote: order.value?.buyerNote
    }
  }
  // 新单：直接用选中的地址簿条目
  const a = selectedAddress.value
  return {
    receiverName: a?.receiverName,
    receiverPhone: a?.receiverPhone,
    receiverAddress: a?.fullAddress,
    buyerNote: null
  }
})

const isUnpaid = computed(() => !isNew.value && order.value?.status === 'UNPAID')
const canPay = computed(() => isNew.value || isUnpaid.value)

const countdownText = computed(() => {
  const s = Math.max(0, remaining.value)
  const m = Math.floor(s / 60)
  return `${String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
})

onMounted(load)
onBeforeUnmount(() => timer && clearInterval(timer))

async function load() {
  loading.value = true
  failed.value = ''
  try {
    if (isNew.value) {
      await loadNew()
    } else {
      await loadOrder()
    }
  } catch (e) {
    failed.value = e?.message || '页面加载失败'
  } finally {
    loading.value = false
  }
}

async function loadNew() {
  const itemId = route.query.itemId
  if (!itemId) {
    throw new Error('缺少商品信息')
  }
  item.value = await getItemDetail(itemId)

  // 地址簿：默认地址优先，没有默认就选第一条
  try {
    addressList.value = await getAddressList()
    selectedAddress.value =
      addressList.value.find((a) => a.isDefault) || addressList.value[0] || null
  } catch {
    addressList.value = []
    selectedAddress.value = null
  }
}

async function loadOrder() {
  order.value = await getOrderDetail(route.params.id)
  startCountdown()
}

function startCountdown() {
  if (timer) clearInterval(timer)
  if (!order.value || order.value.status !== 'UNPAID') return

  // 后端返回 "yyyy-MM-dd HH:mm:ss"，Safari 不认空格分隔，换成 T
  const created = new Date(String(order.value.createTime).replace(' ', 'T')).getTime()
  const deadline = created + UNPAID_MINUTES * 60 * 1000

  const tick = () => {
    remaining.value = Math.max(0, Math.floor((deadline - Date.now()) / 1000))
    if (remaining.value === 0) {
      clearInterval(timer)
      timer = null
    }
  }
  tick()
  timer = setInterval(tick, 1000)
}

/** 点「立即支付」：新单要先下单，老单直接付款 */
async function submitPay() {
  if (paying.value || !canPay.value) return

  if (isNew.value) {
    if (!selectedAddress.value) {
      ElMessage.warning('请先选择收货地址')
      pickerVisible.value = true
      return
    }

    if (!idemKey) idemKey = newIdemKey()

    paying.value = true
    let created = null
    try {
      const a = selectedAddress.value
      // ① 下单（锁商品、占住这一单）
      created = await createOrder({
        itemId: goods.value.itemId,
        idemKey,
        receiverName: a.receiverName,
        receiverPhone: a.receiverPhone,
        receiverAddress: a.fullAddress,
        buyerNote: null
      })

      // ② 付款
      await payOrder(created.orderId)

      ElMessage.success('支付成功')
      router.push({ path: '/my', query: { tab: 'bought' } })
    } catch (e) {
      // 下单成功但付款失败：订单已经建好了，别让用户再点一次「购买」
      // （商品已被锁，再点会提示「已被买走」）
      if (created?.orderId) {
        ElMessage.warning('订单已创建，但付款没成功，请到「我买到的」重试')
        router.push({ path: '/my', query: { tab: 'bought' } })
      }
      // 下单就失败的：拦截器已弹提示，留在页面让用户改完再试
    } finally {
      paying.value = false
    }
    return
  }

  // 老单：直接付款
  if (remaining.value <= 0) {
    ElMessage.warning('订单已超时，正在关闭…')
    await closeExpired()
    return
  }

  paying.value = true
  try {
    await payOrder(order.value.orderId)
    ElMessage.success('支付成功')
    router.push({ path: '/my', query: { tab: 'bought' } })
  } catch (e) {
    await load()
  } finally {
    paying.value = false
  }
}

async function closeExpired() {
  try {
    await cancelOrder(order.value.orderId)
    ElMessage.info('订单已超时关闭，商品已放回在售')
  } catch {
    // 定时任务可能已经关过了，忽略
  }
  await load()
}

async function goCancel() {
  try {
    await cancelOrder(order.value.orderId)
    ElMessage.success('订单已取消')
    router.push({ path: '/my', query: { tab: 'bought' } })
  } catch (e) {
    await load()
  }
}

/** 生成幂等键。crypto.randomUUID 只在安全上下文（https / localhost）可用，兜个底 */
function newIdemKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

function fmtPrice(v) {
  return Number(v || 0).toFixed(2)
}

/** 手机号中间四位打码 */
function maskPhone(p) {
  if (!p || p.length < 7) return p || ''
  return p.slice(0, 3) + '****' + p.slice(-4)
}

function goItem() {
  const id = goods.value.itemId
  if (id) router.push(`/item/${id}`)
}

/** 地址选择器里选中了一条 */
function onPickAddress(a) {
  selectedAddress.value = a
}
</script>

<template>
  <div class="pay-page">
    <div v-if="loading" class="state">加载中…</div>
    <el-empty v-else-if="failed" :description="failed" />

    <div v-else-if="goods.title" class="pay-layout">
      <!-- ==================== 左：订单信息 ==================== -->
      <div class="pay-left">
        <h1 class="pay-title">{{ isNew ? '确认订单' : '收银台' }}</h1>

        <!-- 已下单但不是待付款：给个结果提示，别让用户以为还能付 -->
        <div v-if="!isNew && order.status !== 'UNPAID'" class="result-card">
          <p class="result-title">{{ order.statusLabel }}</p>
          <p class="result-desc">
            {{
              order.status === 'CANCELLED'
                ? '这笔订单已关闭，商品已经放回在售。'
                : order.status === 'PAID'
                  ? '已经付过款了，等卖家发货。'
                  : '订单已经在流程中，可以到「我买到的」查看。'
            }}
          </p>
          <el-button type="primary" round @click="router.push({ path: '/my', query: { tab: 'bought' } })">
            去看我的订单
          </el-button>
        </div>

        <!-- 收货信息：新单可点箭头切换地址，老单只读（下单时的快照） -->
        <div
          class="card addr-card"
          :class="{ clickable: isNew }"
          @click="isNew && (pickerVisible = true)"
        >
          <!-- 新单：显示选中的地址 -->
          <template v-if="isNew">
            <div v-if="selectedAddress" class="addr">
              <div class="addr-line1">
                <span v-if="selectedAddress.isDefault" class="addr-tag-default">默认</span>
                <span v-if="selectedAddress.tag" class="addr-tag">{{ selectedAddress.tag }}</span>
                <span class="addr-name">{{ selectedAddress.receiverName }}</span>
                <span class="addr-phone">{{ maskPhone(selectedAddress.receiverPhone) }}</span>
              </div>
              <div class="addr-line2">{{ selectedAddress.fullAddress }}</div>
            </div>
            <div v-else class="addr-empty">+ 添加收货地址</div>
            <el-icon class="addr-arrow"><ArrowRight /></el-icon>
          </template>

          <!-- 老单：只读 -->
          <div v-else class="addr">
            <div class="addr-line1">
              <span class="addr-name">{{ receiver.receiverName }}</span>
              <span class="addr-phone">{{ maskPhone(receiver.receiverPhone) }}</span>
            </div>
            <div class="addr-line2">{{ receiver.receiverAddress }}</div>
            <div v-if="receiver.buyerNote" class="addr-note">留言：{{ receiver.buyerNote }}</div>
          </div>
        </div>

        <!-- 商品 -->
        <div class="card">
          <div class="card-head">
            <span>商品信息</span>
            <span v-if="!isNew" class="muted">卖家：{{ order.sellerNickname }}</span>
          </div>
          <div class="goods" @click="goItem">
            <img v-if="goods.cover" class="goods-img" :src="goods.cover" alt="" />
            <div v-else class="goods-img goods-img-empty">无图</div>
            <div class="goods-main">
              <div class="goods-title">{{ goods.title }}</div>
              <div class="goods-sub">二手闲置 · 单件</div>
            </div>
            <div class="goods-side">
              <div class="goods-price">¥{{ fmtPrice(goods.amount) }}</div>
              <div class="goods-qty">×1</div>
            </div>
          </div>
        </div>

        <!-- 订单信息：只有已下单才有 -->
        <div v-if="!isNew" class="card">
          <div class="card-head">订单信息</div>
          <div class="kv"><span>订单编号</span><span class="mono">{{ order.orderNo }}</span></div>
          <div class="kv"><span>下单时间</span><span>{{ order.createTime }}</span></div>
          <div class="kv total">
            <span>应付金额</span><span class="pay-amount">¥{{ fmtPrice(order.amount) }}</span>
          </div>
        </div>
      </div>

      <!-- ==================== 右：支付 ==================== -->
      <div v-if="canPay" class="pay-right">
        <div class="safety-bar">
          <span class="safety-dot" />
          支付安全保障中 —— 演示环境，不会真的扣款
        </div>

        <div v-if="isNew" class="countdown">
          点「立即支付」后才会锁定商品，请尽快完成
        </div>
        <div v-else class="countdown" :class="{ danger: remaining < 60 }">
          <template v-if="remaining > 0">
            请在 <strong>{{ countdownText }}</strong> 内完成支付，超时订单将自动取消
          </template>
          <template v-else> 订单已超时，商品很快就会放回在售 </template>
        </div>

        <div class="method-list">
          <div
            v-for="m in METHODS"
            :key="m.key"
            class="method"
            :class="{ active: method === m.key, disabled: !m.available }"
            @click="m.available && (method = m.key)"
          >
            <span class="radio" :class="{ checked: method === m.key && m.available }" />
            <div class="method-main">
              <div class="method-label">{{ m.label }}</div>
              <div class="method-hint">{{ m.hint }}</div>
            </div>
          </div>
        </div>

        <div class="pay-bottom">
          <div class="pay-sum">
            <span class="pay-sum-label">实付款</span>
            <span class="pay-sum-value">¥{{ fmtPrice(goods.amount) }}</span>
          </div>
          <el-button class="pay-btn" type="danger" :loading="paying" @click="submitPay">
            立即支付
          </el-button>
          <el-button v-if="!isNew" class="cancel-btn" text @click="goCancel">取消订单</el-button>
          <el-button v-else class="cancel-btn" text @click="router.back()">返回商品</el-button>
        </div>
      </div>
    </div>

    <!-- 收货地址选择器 -->
    <AddressPicker
      v-model:visible="pickerVisible"
      :selected-id="selectedAddress?.id ?? null"
      @select="onPickAddress"
    />
  </div>
</template>

<style scoped>
.pay-page {
  max-width: 1040px;
  margin: 0 auto;
  padding-bottom: var(--space-xl);
}

.state {
  padding: 80px 0;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
}

.pay-layout {
  display: flex;
  gap: var(--space-md);
  align-items: flex-start;
}

.pay-left {
  flex: 1;
  min-width: 0;
}

.pay-title {
  font-size: 18px;
  color: var(--text-main);
  margin-bottom: var(--space-sm);
}

/* ---------- 左：卡片 ---------- */
.card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: var(--space-md);
  margin-bottom: var(--space-sm);
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: var(--space-sm);
}

.muted {
  font-weight: 400;
  font-size: 12px;
  color: var(--text-muted);
}

.addr-line1 {
  display: flex;
  align-items: center;
  gap: 10px;
}

.addr-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
}

.addr-phone {
  font-size: 13px;
  color: var(--text-body);
}

.addr-line2 {
  margin-top: 4px;
  font-size: 13px;
  color: var(--text-body);
  line-height: 1.6;
}

.addr-note {
  margin-top: 6px;
  font-size: 12px;
  color: var(--text-muted);
}

/* ---------- 收货地址卡片 ---------- */
.addr-card {
  position: relative;
  padding-right: 36px;
}

.addr-card.clickable {
  cursor: pointer;
}

.addr-card.clickable:hover {
  background: #fafafa;
}

.addr-tag-default {
  font-size: 11px;
  color: #e1251b;
  border: 1px solid #f5b7b3;
  border-radius: 3px;
  padding: 0 4px;
  line-height: 15px;
  flex-shrink: 0;
}

.addr-tag {
  font-size: 11px;
  color: #1e80ff;
  border: 1px solid #a8c8f5;
  border-radius: 3px;
  padding: 0 4px;
  line-height: 15px;
  flex-shrink: 0;
}

.addr-arrow {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-faint);
  font-size: 14px;
}

.addr-empty {
  font-size: 13px;
  color: var(--text-muted);
  padding: 4px 0;
}

/* ---------- 商品行 ---------- */
.goods {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  cursor: pointer;
}

.goods-img {
  width: 72px;
  height: 72px;
  flex: 0 0 72px;
  border-radius: var(--radius-md);
  object-fit: cover;
  background: var(--bg-page);
}

.goods-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--text-faint);
}

.goods-main {
  flex: 1;
  min-width: 0;
}

.goods-title {
  font-size: 14px;
  color: var(--text-main);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.goods-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-muted);
}

.goods-side {
  text-align: right;
  flex-shrink: 0;
}

.goods-price {
  font-size: 15px;
  font-weight: 600;
  color: #e6a23c;
}

.goods-qty {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-muted);
}

/* ---------- 订单键值行 ---------- */
.kv {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 0;
  font-size: 13px;
  color: var(--text-body);
}

.mono {
  font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 12px;
}

.kv.total {
  margin-top: 6px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-light);
}

.pay-amount {
  font-size: 18px;
  font-weight: 700;
  color: #e6a23c;
}

/* ---------- 右：支付面板 ---------- */
.pay-right {
  width: 340px;
  flex-shrink: 0;
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  overflow: hidden;
  position: sticky;
  top: 16px;
}

.safety-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 14px;
  background: #fff8e6;
  color: #b8860b;
  font-size: 12px;
}

.safety-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e6a23c;
  flex-shrink: 0;
}

.countdown {
  padding: 10px 14px;
  font-size: 12px;
  color: var(--text-body);
  background: var(--bg-page);
}

.countdown strong {
  color: #e6a23c;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.countdown.danger strong {
  color: #f56c6c;
}

.method-list {
  padding: 6px 6px var(--space-sm);
}

.method {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;
}

.method:hover:not(.disabled) {
  background: var(--bg-page);
}

.method.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.radio {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1px solid #c8c9cc;
  flex-shrink: 0;
  position: relative;
}

.radio.checked {
  border-color: #e1251b;
}

.radio.checked::after {
  content: '';
  position: absolute;
  inset: 3px;
  border-radius: 50%;
  background: #e1251b;
}

.method-label {
  font-size: 14px;
  color: var(--text-main);
}

.method-hint {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-muted);
}

/* ---------- 底部金额和按钮 ---------- */
.pay-bottom {
  padding: var(--space-md);
  border-top: 1px solid var(--border-light);
  background: var(--bg-card);
}

.pay-sum {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 10px;
}

.pay-sum-label {
  font-size: 13px;
  color: var(--text-body);
}

.pay-sum-value {
  font-size: 22px;
  font-weight: 700;
  color: #e1251b;
}

.pay-btn {
  width: 100%;
  height: 44px;
  font-size: 15px;
  letter-spacing: 2px;
  background: #e1251b;
  border-color: #e1251b;
}

.pay-btn:hover {
  background: #c81623;
  border-color: #c81623;
}

.cancel-btn {
  width: 100%;
  margin-top: 6px;
  margin-left: 0;
  font-size: 12px;
  color: var(--text-muted);
}

/* ---------- 非待付款时的结果卡 ---------- */
.result-card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: var(--space-lg);
  margin-bottom: var(--space-sm);
  text-align: center;
}

.result-card .result-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 6px;
}

.result-card .result-desc {
  font-size: 13px;
  color: var(--text-body);
  margin-bottom: var(--space-md);
}

@media (max-width: 820px) {
  .pay-layout {
    flex-direction: column;
  }

  .pay-right {
    width: 100%;
    position: static;
  }
}
</style>
