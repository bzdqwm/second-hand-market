<script setup>
// 商品详情页：图片轮播 + 信息区 + 卖家信息
//
// 「立即购买」会先弹确认框填收货信息，再真正下单；「下载 / 问答」按计划书先占位

import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getItemDetail, changeItemStatus } from '../api/item'
import { createOrder } from '../api/order'

const route = useRoute()
const router = useRouter()

const item = ref(null)
const loading = ref(false)
const failed = ref('')
const statusLoading = ref(false)
const buyLoading = ref(false)

// ---- 下单确认弹窗 ----
const buyDialog = ref(false)
const buyFormRef = ref(null)
// 收货信息存在 localStorage：同一个人下次买别的，不用再填一遍
const RECEIVER_KEY = 'market.lastReceiver'
const buyForm = reactive({
  receiverName: '',
  receiverPhone: '',
  receiverAddress: '',
  buyerNote: ''
})

const buyRules = {
  receiverName: [{ required: true, message: '请填写收货人姓名', trigger: 'blur' }],
  receiverPhone: [
    { required: true, message: '请填写手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }
  ],
  receiverAddress: [{ required: true, message: '请填写收货地址', trigger: 'blur' }]
}

// 幂等键：点「立即购买」那一刻生成一次，失败重试复用同一个。
// 用普通变量而不是 ref —— 它不参与渲染，不需要响应式。
let idemKey = null

const STATUS_TEXT = {
  ON_SALE: '在售',
  // LOCKED 和 SOLD 必须分开显示：LOCKED 是「有人下了单还没付款」，
  // 如果也显示「已售出」，卖家会以为钱到手了
  LOCKED: '交易中',
  OFF_SALE: '已下架',
  PENDING_AUDIT: '审核中',
  SOLD: '已售出',
  REJECTED: '已驳回',
  DRAFT: '草稿'
}

const statusText = computed(() => STATUS_TEXT[item.value?.status] || item.value?.status || '')

// 下架/已售的商品对买家不可见，卖家自己还能看到（后端 owner 已算好）
const canToggle = computed(
  () => item.value?.owner && ['ON_SALE', 'OFF_SALE', 'PENDING_AUDIT'].includes(item.value.status)
)

// 只有「在售」且「不是自己的」才能买。
// owner 是后端算好的（当前查看者是不是卖家本人），比前端比对 id 可靠。
const canBuy = computed(() => item.value?.status === 'ON_SALE' && !item.value?.owner)

onMounted(load)

async function load() {
  loading.value = true
  failed.value = ''
  // 换了商品就换一把新锁：旧 key 对应的订单跟新商品没关系
  idemKey = null
  try {
    item.value = await getItemDetail(route.params.id)
  } catch (e) {
    // 404 的商品走到这里：拦截器已经弹过提示，这里只负责显示空态
    item.value = null
    failed.value = e?.message || '商品不存在或已下架'
  } finally {
    loading.value = false
  }
}

/** 生成幂等键。crypto.randomUUID 只在安全上下文（https / localhost）可用，兜个底 */
function newIdemKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

/** 点「立即购买」：先开弹窗填收货信息，不直接下单 */
function handleBuy() {
  if (!canBuy.value || buyLoading.value) return

  // 把上次填过的收货信息带出来（同一个人买第二件时不用重填）
  try {
    const saved = JSON.parse(localStorage.getItem(RECEIVER_KEY) || '{}')
    buyForm.receiverName = saved.receiverName || ''
    buyForm.receiverPhone = saved.receiverPhone || ''
    buyForm.receiverAddress = saved.receiverAddress || ''
  } catch {
    // 存坏了就当没存过，不影响下单
  }
  buyForm.buyerNote = ''
  buyDialog.value = true
}

/** 弹窗里点「确认下单」 */
async function submitBuy() {
  if (!buyFormRef.value) return
  const valid = await buyFormRef.value.validate().catch(() => false)
  if (!valid) return

  // 关键：只有第一次提交才生成 key。
  // 请求失败重试时必须还是这同一个 key，否则数据库认不出「这是同一次下单」，
  // 双击就会生成一堆订单。
  if (!idemKey) {
    idemKey = newIdemKey()
  }

  buyLoading.value = true
  try {
    const order = await createOrder({
      itemId: item.value.id,
      idemKey,
      receiverName: buyForm.receiverName.trim(),
      receiverPhone: buyForm.receiverPhone.trim(),
      receiverAddress: buyForm.receiverAddress.trim(),
      buyerNote: buyForm.buyerNote.trim() || null
    })

    // 记住收货信息，下次自动带出
    localStorage.setItem(RECEIVER_KEY, JSON.stringify({
      receiverName: buyForm.receiverName.trim(),
      receiverPhone: buyForm.receiverPhone.trim(),
      receiverAddress: buyForm.receiverAddress.trim()
    }))

    buyDialog.value = false
    ElMessage.success(`下单成功，订单号 ${order.orderNo}`)
    // 直接去「我买到的」——下单之后用户下一步就是付款，
    // 留在详情页看一个「交易中」的按钮没有任何用处
    router.push({ path: '/my', query: { tab: 'bought' } })
  } catch (e) {
    // 错误提示由拦截器统一弹；保留 idemKey，用户重试还是同一次下单
  } finally {
    buyLoading.value = false
  }
}

async function toggleStatus() {
  const target = item.value.status === 'ON_SALE' ? 'OFF_SALE' : 'ON_SALE'
  statusLoading.value = true
  try {
    await changeItemStatus(item.value.id, target)
    ElMessage.success(target === 'ON_SALE' ? '已重新上架' : '已下架')
    await load()
  } finally {
    statusLoading.value = false
  }
}

function placeholder(name) {
  ElMessage.info(`${name}功能会在后续 Step 接入`)
}

function fmtPrice(v) {
  return Number(v || 0).toFixed(2)
}
</script>

<template>
  <div v-loading="loading" class="detail">
    <!-- 加载失败 / 商品不存在 -->
    <el-empty v-if="!loading && !item" :description="failed || '商品不存在或已下架'">
      <el-button type="primary" @click="$router.push('/')">回首页看看别的</el-button>
    </el-empty>

    <template v-else-if="item">
      <div class="main">
        <!-- 左：图片 -->
        <div class="gallery">
          <el-carousel
            v-if="item.images && item.images.length > 1"
            height="440px"
            :autoplay="false"
            indicator-position="outside"
          >
            <el-carousel-item v-for="(img, i) in item.images" :key="i">
              <img :src="img.url" :alt="item.title" class="big-img" />
            </el-carousel-item>
          </el-carousel>

          <div v-else-if="item.images && item.images.length === 1" class="single">
            <img :src="item.images[0].url" :alt="item.title" class="big-img" />
          </div>

          <el-empty v-else description="这个商品没有图片" />
        </div>

        <!-- 右：信息区 -->
        <div class="info">
          <div class="price-row">
            <span class="price">¥{{ fmtPrice(item.price) }}</span>
            <el-tag v-if="item.status !== 'ON_SALE'" type="info" size="small">{{ statusText }}</el-tag>
          </div>

          <h1 class="title">{{ item.title }}</h1>

          <div class="attrs">
            <span class="attr">类目：{{ item.categoryName || '未分类' }}</span>
            <span class="attr">发布：{{ item.createTime }}</span>
          </div>

          <!-- 卖家卡片 -->
          <div v-if="item.seller" class="seller-box">
            <el-avatar :size="40" :src="item.seller.avatar || undefined">
              {{ (item.seller.nickname || '?').slice(0, 1) }}
            </el-avatar>
            <div class="seller-meta">
              <p class="seller-name">{{ item.seller.nickname }}</p>
              <p class="seller-since">{{ (item.seller.createTime || '').slice(0, 10) }} 入驻</p>
            </div>
            <el-tag v-if="item.owner" size="small" type="warning">你的商品</el-tag>
          </div>

          <!-- 卖家自己的操作：上下架（Step 7 的接口） -->
          <div v-if="canToggle" class="owner-bar">
            <el-button :loading="statusLoading" size="small" @click="toggleStatus">
              {{ item.status === 'ON_SALE' ? '下架商品' : '重新上架' }}
            </el-button>
            <span class="owner-hint">上架后才会出现在首页</span>
          </div>

          <!-- 操作区 -->
          <div class="actions">
            <!-- 自己的商品不显示购买按钮：后端会拒，但不是每家店都希望自己看到这个按钮 -->
            <el-button
              v-if="!item.owner"
              type="primary"
              size="large"
              class="act-main"
              :loading="buyLoading"
              :disabled="!canBuy"
              @click="handleBuy"
            >
              {{ item.status === 'ON_SALE' ? '立即购买' : statusText }}
            </el-button>
            <el-button size="large" @click="placeholder('下载')">下载</el-button>
            <el-button size="large" @click="placeholder('问答')">问答</el-button>
          </div>
          <p v-if="item.owner" class="actions-hint">这是你发布的商品，不能购买自己的商品</p>
          <p v-else class="actions-hint">下载、问答能力按计划书在后续 Step 实现</p>
        </div>
      </div>

      <!-- 描述 -->
      <div class="desc-card">
        <h2>商品描述</h2>
        <p class="desc">{{ item.description || '卖家没有填写描述' }}</p>
      </div>
    </template>

    <!-- 下单确认：收货信息是必填的，没地址卖家发不了货 -->
    <el-dialog v-model="buyDialog" title="确认下单" width="460px" :close-on-click-modal="false">
      <div class="buy-item">
        <span class="buy-item-title">{{ item?.title }}</span>
        <span class="buy-item-price">¥{{ fmtPrice(item?.price) }}</span>
      </div>

      <el-form ref="buyFormRef" :model="buyForm" :rules="buyRules" label-width="76px">
        <el-form-item label="收货人" prop="receiverName">
          <el-input v-model="buyForm.receiverName" maxlength="50" placeholder="真实姓名" />
        </el-form-item>
        <el-form-item label="手机号" prop="receiverPhone">
          <el-input v-model="buyForm.receiverPhone" maxlength="11" placeholder="11 位手机号" />
        </el-form-item>
        <el-form-item label="收货地址" prop="receiverAddress">
          <el-input
            v-model="buyForm.receiverAddress"
            type="textarea"
            :rows="2"
            maxlength="200"
            show-word-limit
            placeholder="省市区 + 详细地址"
          />
        </el-form-item>
        <el-form-item label="留言">
          <el-input
            v-model="buyForm.buyerNote"
            type="textarea"
            :rows="2"
            maxlength="200"
            show-word-limit
            placeholder="选填，比如什么时候方便收货"
          />
        </el-form-item>
      </el-form>

      <p class="buy-tip">提交后商品会为你锁定，请在 15 分钟内完成付款，超时订单会自动取消。</p>

      <template #footer>
        <el-button @click="buyDialog = false">再想想</el-button>
        <el-button type="primary" :loading="buyLoading" @click="submitBuy">确认下单</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.detail {
  max-width: 1040px;
  margin: 0 auto;
  min-height: 320px;
}

.main {
  display: flex;
  gap: var(--space-lg);
  align-items: flex-start;
}

/* 左侧图片 */
.gallery {
  flex: 0 0 440px;
  width: 440px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
}

.big-img {
  width: 100%;
  height: 440px;
  object-fit: contain;
  background: #fafafa;
  display: block;
}

.single .big-img {
  border-radius: var(--radius-md);
}

/* 右侧信息 */
.info {
  flex: 1;
  min-width: 0;
  padding: var(--space-lg);
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}

.price-row {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
}

.price {
  font-size: 28px;
  font-weight: 700;
  color: var(--brand);
}

.title {
  margin: var(--space-xs) 0 var(--space-sm);
  font-size: 18px;
  line-height: 1.5;
  color: var(--text-main);
}

.attrs {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-md);
  padding-bottom: var(--space-sm);
  border-bottom: 1px solid var(--border-light);
  font-size: 12px;
  color: var(--text-muted);
}

.seller-box {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-sm) 0;
  border-bottom: 1px solid var(--border-light);
}

.seller-meta {
  flex: 1;
  min-width: 0;
}

.seller-name {
  margin: 0;
  font-size: 14px;
  color: var(--text-main);
}

.seller-since {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--text-muted);
}

.owner-bar {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  padding-top: var(--space-sm);
}

.owner-hint {
  font-size: 12px;
  color: var(--text-muted);
}

.actions {
  display: flex;
  gap: var(--space-xs);
  margin-top: var(--space-lg);
}

.act-main {
  flex: 1;
  max-width: 200px;
}

.actions-hint {
  margin: var(--space-xs) 0 0;
  font-size: 12px;
  color: var(--text-faint);
}

/* ---------- 下单确认弹窗 ---------- */
.buy-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-sm);
  margin-bottom: var(--space-md);
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: var(--bg-page);
}

.buy-item-title {
  font-size: 13px;
  color: var(--text-main);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.buy-item-price {
  flex-shrink: 0;
  font-size: 15px;
  font-weight: 600;
  color: #e6a23c;
}

.buy-tip {
  margin: 0;
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.6;
}

/* 描述 */
.desc-card {
  margin-top: var(--space-md);
  padding: var(--space-lg);
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}

.desc-card h2 {
  margin: 0 0 var(--space-sm);
  font-size: 15px;
  color: var(--text-main);
}

.desc {
  margin: 0;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-body);
  white-space: pre-wrap;
  word-break: break-word;
}

/* 窄屏：图片区变全宽 */
@media (max-width: 860px) {
  .main {
    flex-direction: column;
  }

  .gallery {
    flex: none;
    width: 100%;
  }
}
</style>