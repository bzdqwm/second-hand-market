<script setup>
// 商品详情页：图片轮播 + 信息区 + 卖家信息
//
// 「立即购买」直接进收银台（/pay/new?itemId=xxx），收货信息和支付方式都在那儿填。
// 「下载 / 问答」按计划书先占位。

import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getItemDetail, changeItemStatus } from '../api/item'
import { submitReport } from '../api/report'
import { getUser } from '../utils/token'
import ChatDrawer from '../components/ChatDrawer.vue'

const route = useRoute()
const router = useRouter()

/** 当前登录用户，用来判断「要不要跳登录」 */
const user = ref(getUser())
/** 聊天抽屉开关 */
const chatVisible = ref(false)

const item = ref(null)
const loading = ref(false)
const failed = ref('')
const statusLoading = ref(false)

// ---------- 举报（Step 20） ----------
const reportVisible = ref(false)
const reportSubmitting = ref(false)
const reportForm = ref({ reason: '', extra: '' })

/**
 * 预置举报理由。
 * <p>
 * 为什么不让用户自己写：二手交易里绝大多数举报就这几类，
 * 给选项能让管理员一眼分类，也避免有人只写「骗子」两个字什么都没说。
 * 「其他」留着兜底，但要求补一句说明（见 submitReportForm 的校验）。
 */
const REPORT_REASONS = [
  '描述与实际不符',
  '疑似假冒伪劣',
  '违禁品或违规内容',
  '其他'
]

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

/**
 * 能不能举报。
 * <p>
 * 不能举报自己的商品。状态上只要不是「已下架 / 审核中 / 驳回 / 草稿」都允许——
 * 交易中和已售出的商品恰恰最可能货不对板，得让买家能报。
 * 后端有同样的校验，这里只是不显示按钮。
 */
const canReport = computed(() => {
  if (!item.value || item.value.owner) return false
  return ['ON_SALE', 'LOCKED', 'SOLD'].includes(item.value.status)
})

onMounted(load)

/**
 * 打开举报弹窗。
 * <p>
 * 未登录先去登录：举报要留记录，不知道是谁报的没法处理，
 * 也没法做「同一人 3 天内只记一次」的去重。
 */
function handleReport() {
  if (!user.value) {
    ElMessage.info('登录后才能举报')
    router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  reportForm.value = { reason: '', extra: '' }
  reportVisible.value = true
}

/**
 * 提交举报。
 * <p>
 * 后端做了 3 天幂等，所以这里不用管「是不是重复举报」——
 * 重复提交也是「举报已提交」，用户看不出区别（这是设计的一部分）。
 */
async function submitReportForm() {
  if (!reportForm.value.reason) {
    ElMessage.warning('请选择举报理由')
    return
  }
  const extra = reportForm.value.extra.trim()
  // 选「其他」必须写清楚，否则管理员看到「其他」两个字没法判断
  if (reportForm.value.reason === '其他' && !extra) {
    ElMessage.warning('选「其他」时请补充说明')
    return
  }

  reportSubmitting.value = true
  try {
    const reason = extra ? `${reportForm.value.reason}：${extra}` : reportForm.value.reason
    await submitReport({ itemId: item.value.id, reason })
    ElMessage.success('举报已提交，我们会尽快处理')
    reportVisible.value = false
  } finally {
    reportSubmitting.value = false
  }
}

async function load() {
  loading.value = true
  failed.value = ''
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

/**
 * 点「立即购买」：直接进收银台。
 * <p>
 * 这里不下单——收货信息和支付方式都在收银台里填，确认无误才真正提交。
 * 先下单再让用户填地址的话，用户填一半放弃，商品被白锁 15 分钟，别人买不了。
 */
function handleBuy() {
  if (!canBuy.value) return
  router.push({ path: '/pay/new', query: { itemId: item.value.id } })
}

/**
 * 点「联系卖家」：打开聊天抽屉。
 *
 * 未登录直接踢去登录页——聊天必须知道你是谁，否则消息没法归属。
 * 自己的商品不显示这个按钮（见模板里的 v-if）。
 */
function handleContactSeller() {
  if (!user.value) {
    ElMessage.info('登录后才能和卖家聊天')
    router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  chatVisible.value = true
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

          <!-- 被举报下架的原因（Step 20）：只有卖家本人能看到，后端也只填给他 -->
          <div v-if="item.owner && item.offSaleReason" class="off-sale-box">
            <div class="off-sale-head">
              <span class="off-sale-title">这件商品因举报被下架</span>
            </div>
            <p class="off-sale-reason">{{ item.offSaleReason }}</p>
            <p class="off-sale-tip">
              修改描述或图片、确认没有违规后，可以点下面的「重新上架」重新提交审核。
            </p>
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
              :disabled="!canBuy"
              @click="handleBuy"
            >
              {{ item.status === 'ON_SALE' ? '立即购买' : statusText }}
            </el-button>
            <!-- 联系卖家：二手交易真正要问的（划痕、能不能便宜、能不能面交）
                 都是描述里没写的，只能问人。入口必须显眼 -->
            <el-button v-if="!item.owner" size="large" @click="handleContactSeller">
              联系卖家
            </el-button>
            <el-button size="large" @click="placeholder('下载')">下载</el-button>
          </div>
          <p v-if="item.owner" class="actions-hint">这是你发布的商品，不能购买自己的商品</p>
          <p v-else class="actions-hint">有任何疑问可以直接联系卖家，别脱离平台私下交易</p>

          <!-- 举报入口（Step 20）：不显眼地放在角落。
               给的是「遇到问题时的出口」，不是主推操作 -->
          <div v-if="canReport" class="report-bar">
            <el-button link type="info" size="small" @click="handleReport">
              举报这件商品
            </el-button>
          </div>
        </div>
      </div>

      <!-- 举报弹窗 -->
      <el-dialog v-model="reportVisible" title="举报商品" width="480px">
        <el-form label-position="top">
          <el-form-item label="举报理由" required>
            <el-radio-group v-model="reportForm.reason" class="report-radios">
              <el-radio v-for="r in REPORT_REASONS" :key="r" :value="r">{{ r }}</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item :label="reportForm.reason === '其他' ? '补充说明（必填）' : '补充说明（选填）'">
            <el-input
              v-model="reportForm.extra"
              type="textarea"
              :rows="3"
              maxlength="200"
              show-word-limit
              placeholder="说清楚问题，管理员处理起来更快"
            />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="reportVisible = false">取消</el-button>
          <el-button type="primary" :loading="reportSubmitting" @click="submitReportForm">
            提交举报
          </el-button>
        </template>
      </el-dialog>

      <!-- 聊天抽屉：点「联系卖家」打开 -->
      <ChatDrawer
        v-model:visible="chatVisible"
        :item-id="item?.id ?? null"
        :title="item?.seller?.nickname || '卖家'"
        :subtitle="item?.title || ''"
      />

      <!-- 描述 -->
      <div class="desc-card">
        <h2>商品描述</h2>
        <p class="desc">{{ item.description || '卖家没有填写描述' }}</p>
      </div>
    </template>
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

/* 被举报下架的提示：只有卖家看得到，用警示色，别让它看起来像普通提示 */
.off-sale-box {
  margin-top: var(--space-sm);
  padding: var(--space-sm) var(--space-md);
  background: #fef0f0;
  border: 1px solid #fde2e2;
  border-left: 3px solid #f56c6c;
  border-radius: var(--radius-sm);
}

.off-sale-head {
  display: flex;
  align-items: center;
  gap: 6px;
}

.off-sale-title {
  font-size: 13px;
  font-weight: 600;
  color: #c45656;
}

.off-sale-reason {
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: #8a3f3f;
  white-space: pre-wrap;
  word-break: break-word;
}

.off-sale-tip {
  margin: 6px 0 0;
  font-size: 12px;
  color: #b07b7b;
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

/* 举报入口：靠右、小字，不抢主操作的位置 */
.report-bar {
  margin-top: var(--space-sm);
  text-align: right;
}

/* 举报理由竖着排，默认横排会挤成两行很难读 */
.report-radios {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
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
