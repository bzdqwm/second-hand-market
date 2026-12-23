<script setup>
// 管理端 · 举报处理（Step 20）
//
// 列表是「按商品聚合」的：一行 = 一件商品，里面挂 N 条举报。
// 为什么不按举报平铺：同一件商品被 5 个人举报，管理员要判断的是「这件商品有没有问题」，
// 不是「这 5 条举报各自怎么处置」。平铺会让他重复决策 5 次。
//
// 数据来源：
//   GET  /api/admin/report/list    按商品聚合的举报列表
//   POST /api/admin/report/handle  处置（OFF_SALE 下架 / IGNORE 忽略）
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getReportList, handleReport } from '../../api/admin'

const rows = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const loading = ref(false)
/** 状态筛选：PENDING 待处理 / HANDLED 已下架 / IGNORED 已忽略 */
const status = ref('PENDING')
const handling = ref(null)   // 正在处置的 itemId，用来禁用按钮防连点

const STATUS_TABS = [
  { value: 'PENDING', label: '待处理' },
  { value: 'HANDLED', label: '已下架' },
  { value: 'IGNORED', label: '已忽略' }
]

const ITEM_STATUS_TEXT = {
  ON_SALE: '在售',
  LOCKED: '交易中',
  OFF_SALE: '已下架',
  SOLD: '已售出',
  PENDING_AUDIT: '审核中'
}

const isEmpty = computed(() => !loading.value && rows.value.length === 0)

onMounted(loadList)

async function loadList() {
  loading.value = true
  try {
    const data = await getReportList({ status: status.value, page: page.value, size: size.value })
    rows.value = data.records || []
    total.value = data.total || 0
  } catch (e) {
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onTabChange() {
  page.value = 1
  loadList()
}

function onPageChange(p) {
  page.value = p
  loadList()
}

/**
 * 下架商品。
 * <p>
 * 必须写下架理由——这句话会显示在卖家的商品详情页上，
 * 让他知道自己的商品为什么没了、能不能改。不写的话他只会看到
 * 「已下架」四个字，然后反复找客服问。
 * <p>
 * 只有 canOffSale 的才能点（后端算的：商品还在 ON_SALE）。
 * 交易中的商品会走到这里被拦——因为订单在途，硬下架会让那笔订单卡死。
 */
async function doOffSale(row) {
  let reason = ''
  try {
    const { value } = await ElMessageBox.prompt(
      `下架「${row.title}」后，该商品的 ${row.reportCount} 条举报会一起标记为已处理。\n` +
      `下面这段话会直接显示给卖家，写清楚他哪里违规、需要怎么改。`,
      '下架商品（必须填写理由）',
      {
        type: 'warning',
        confirmButtonText: '确认下架',
        cancelButtonText: '取消',
        inputType: 'textarea',
        inputPlaceholder: '例如：商品描述为「全新未拆封」，但举证图片显示有明显使用痕迹，与描述不符',
        inputValidator: (v) => {
          if (!v || !v.trim()) return '必须填写下架理由，卖家会看到这段说明'
          if (v.trim().length > 500) return '不能超过 500 个字'
          return true
        }
      }
    )
    reason = value.trim()
  } catch {
    return // 用户取消
  }

  handling.value = row.itemId
  try {
    await handleReport({
      itemId: row.itemId,
      action: 'OFF_SALE',
      result: reason
    })
    ElMessage.success('已下架')
    await loadList()
  } finally {
    handling.value = null
  }
}

/** 忽略举报：只关举报，不动商品 */
async function doIgnore(row) {
  let reason = ''
  try {
    const { value } = await ElMessageBox.prompt(
      `忽略后这件商品保持原状，举报记录标记为「已忽略」。`,
      `忽略举报（${row.reportCount} 条）`,
      {
        confirmButtonText: '确认忽略',
        cancelButtonText: '取消',
        inputPlaceholder: '处置说明（可选）',
        inputType: 'textarea'
      }
    )
    reason = value || ''
  } catch {
    return
  }

  handling.value = row.itemId
  try {
    await handleReport({
      itemId: row.itemId,
      action: 'IGNORE',
      result: reason || '举报不成立，已忽略'
    })
    ElMessage.success('已忽略')
    await loadList()
  } finally {
    handling.value = null
  }
}

function fmtTime(t) {
  return t ? String(t).replace('T', ' ').slice(0, 16) : ''
}
</script>

<template>
  <div class="report-page">
    <div class="head">
      <el-radio-group v-model="status" size="small" @change="onTabChange">
        <el-radio-button v-for="t in STATUS_TABS" :key="t.value" :value="t.value">
          {{ t.label }}
        </el-radio-button>
      </el-radio-group>
      <span class="count">{{ total }} 件商品</span>
      <el-button class="refresh" size="small" :loading="loading" @click="loadList">刷新</el-button>
    </div>

    <el-table
      v-loading="loading"
      :data="rows"
      row-key="itemId"
      class="table"
      empty-text="暂无举报"
    >
      <!-- 展开行：看每个人说了什么 -->
      <el-table-column type="expand">
        <template #default="{ row }">
          <div class="detail-box">
            <div v-for="r in row.reports" :key="r.id" class="report-one">
              <div class="ro-head">
                <span class="ro-name">{{ r.reporterName }}</span>
                <span class="ro-time">{{ fmtTime(r.time) }}</span>
              </div>
              <div class="ro-reason">{{ r.reason }}</div>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="商品" min-width="240">
        <template #default="{ row }">
          <div class="item-cell">
            <img v-if="row.coverUrl" class="cover" :src="row.coverUrl" alt="" />
            <div v-else class="cover cover-empty">无图</div>
            <div class="item-meta">
              <div class="item-title">{{ row.title }}</div>
              <div class="item-sub">¥{{ row.price }}</div>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="举报" width="90" align="center">
        <template #default="{ row }">
          <span class="cnt">{{ row.reportCount }}</span> 人
        </template>
      </el-table-column>

      <el-table-column label="商品状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" effect="light" :type="row.canOffSale ? 'success' : 'info'">
            {{ ITEM_STATUS_TEXT[row.itemStatus] || row.itemStatus || '已删除' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="最新举报" width="140">
        <template #default="{ row }">
          <span class="time">{{ fmtTime(row.latestTime) }}</span>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="170" align="right">
        <template #default="{ row }">
          <template v-if="status === 'PENDING'">
            <el-button
              type="danger"
              link
              size="small"
              :disabled="!row.canOffSale || handling === row.itemId"
              :title="row.canOffSale ? '' : '订单进行中，不能下架'"
              @click="doOffSale(row)"
            >
              下架
            </el-button>
            <el-button
              link
              size="small"
              :disabled="handling === row.itemId"
              @click="doIgnore(row)"
            >
              忽略
            </el-button>
          </template>
          <span v-else class="done">已处置</span>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      v-if="total > size"
      class="pager"
      small
      layout="prev, pager, next"
      :total="total"
      :page-size="size"
      :current-page="page"
      @current-change="onPageChange"
    />

    <el-empty v-if="isEmpty" description="没有举报记录" :image-size="80" class="blank" />
  </div>
</template>

<style scoped>
.head {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-md);
}

.count {
  font-size: 13px;
  color: var(--text-muted);
}

.refresh {
  margin-left: auto;
}

.table {
  width: 100%;
}

.item-cell {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
}

.cover {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: var(--radius-sm);
  flex: none;
}

.cover-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-subtle);
  color: var(--text-faint);
  font-size: 11px;
}

.item-title {
  font-size: 13px;
  color: var(--text-main);
  line-height: 1.4;
}

.item-sub {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.cnt {
  font-weight: 600;
  color: var(--color-danger, #f56c6c);
}

.time {
  font-size: 12px;
  color: var(--text-muted);
}

.done {
  font-size: 12px;
  color: var(--text-faint);
}

.detail-box {
  padding: var(--space-sm) var(--space-md);
  background: var(--bg-subtle, #fafafa);
}

.report-one {
  padding: 8px 0;
  border-bottom: 1px solid var(--border-light, #eee);
}

.report-one:last-child {
  border-bottom: none;
}

.ro-head {
  display: flex;
  gap: var(--space-xs);
  align-items: baseline;
}

.ro-name {
  font-size: 13px;
  color: var(--text-main);
}

.ro-time {
  font-size: 12px;
  color: var(--text-faint);
}

.ro-reason {
  margin-top: 4px;
  font-size: 13px;
  color: var(--text-body);
  line-height: 1.6;
}

.pager {
  margin-top: var(--space-md);
  justify-content: flex-end;
}

.blank {
  margin-top: var(--space-lg);
}
</style>
