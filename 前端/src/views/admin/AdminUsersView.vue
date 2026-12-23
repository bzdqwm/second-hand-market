<script setup>
// 管理端 · 用户管理（Step 20）
//
// 封禁的效果要说清楚：不只是「不能登录」，而是「下一个请求就被挡」——
// 因为 JwtAuthenticationFilter 每次都会查一次用户状态。
// 同时名下在售商品会被批量下架（交易中的不动，订单在途）。
//
// 解封不恢复商品：封禁通常意味着商品本身也有问题，
// 自动恢复等于把问题商品重新放回货架。
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getAdminUserList, banUser, unbanUser } from '../../api/admin'

const rows = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const loading = ref(false)

const keyword = ref('')
/** 状态筛选：null 全部 / 1 正常 / 0 封禁 */
const statusFilter = ref(null)
const handling = ref(null)   // 正在操作的 userId

const STATUS_OPTIONS = [
  { value: null, label: '全部' },
  { value: 1, label: '正常' },
  { value: 0, label: '已封禁' }
]

onMounted(loadList)

async function loadList() {
  loading.value = true
  try {
    const data = await getAdminUserList({
      keyword: keyword.value || undefined,
      status: statusFilter.value === null ? undefined : statusFilter.value,
      page: page.value,
      size: size.value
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

function onSearch() {
  page.value = 1
  loadList()
}

function onStatusChange() {
  page.value = 1
  loadList()
}

function onPageChange(p) {
  page.value = p
  loadList()
}

/**
 * 封禁。
 * <p>
 * 弹窗里必须写清楚连带影响：名下在售商品会被一起下架。
 * 这是不可撤销的操作（解封也不会自动恢复商品），得让管理员知道后果。
 */
async function doBan(row) {
  try {
    await ElMessageBox.confirm(
      `封禁「${row.nickname || row.username}」后：\n` +
      `· 该账号立刻无法进行任何需要登录的操作（不用等 token 过期）\n` +
      `· 名下 ${row.onSaleCount} 件在售商品会被下架\n` +
      `· 解封后商品不会自动恢复，需要卖家自己重新上架`,
      '确认封禁',
      { type: 'warning', confirmButtonText: '确认封禁', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  handling.value = row.id
  try {
    await banUser(row.id)
    ElMessage.success(`已封禁，${row.onSaleCount} 件在售商品已下架`)
    await loadList()
  } finally {
    handling.value = null
  }
}

async function doUnban(row) {
  try {
    await ElMessageBox.confirm(
      `解封「${row.nickname || row.username}」？\n解封后可以正常登录，但之前下架的商品需要他自己重新上架。`,
      '确认解封',
      { confirmButtonText: '确认解封', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  handling.value = row.id
  try {
    await unbanUser(row.id)
    ElMessage.success('已解封')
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
  <div class="user-page">
    <div class="head">
      <el-input
        v-model="keyword"
        size="small"
        placeholder="搜用户名 / 昵称"
        clearable
        class="search"
        @keyup.enter="onSearch"
        @clear="onSearch"
      />
      <el-button size="small" @click="onSearch">搜索</el-button>

      <el-select v-model="statusFilter" size="small" class="status-sel" @change="onStatusChange">
        <el-option v-for="o in STATUS_OPTIONS" :key="String(o.value)" :label="o.label" :value="o.value" />
      </el-select>

      <span class="count">{{ total }} 个用户</span>
      <el-button class="refresh" size="small" :loading="loading" @click="loadList">刷新</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" row-key="id" class="table" empty-text="没有匹配的用户">
      <el-table-column label="用户" min-width="200">
        <template #default="{ row }">
          <div class="user-cell">
            <el-avatar :size="32" :src="row.avatar || undefined">
              {{ (row.nickname || row.username || '?').slice(0, 1) }}
            </el-avatar>
            <div class="user-meta">
              <div class="nick">{{ row.nickname || row.username }}</div>
              <div class="uname">@{{ row.username }}</div>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="角色" width="90" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.role === 'ADMIN' ? 'warning' : 'info'" effect="light">
            {{ row.role === 'ADMIN' ? '管理员' : '用户' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === 1 ? 'success' : 'danger'" effect="light">
            {{ row.status === 1 ? '正常' : '已封禁' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="在售商品" width="90" align="center">
        <template #default="{ row }">
          <span class="on-sale">{{ row.onSaleCount }}</span>
        </template>
      </el-table-column>

      <el-table-column label="注册时间" width="140">
        <template #default="{ row }">
          <span class="time">{{ fmtTime(row.createTime) }}</span>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="110" align="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 1"
            type="danger"
            link
            size="small"
            :disabled="row.role === 'ADMIN' || handling === row.id"
            :title="row.role === 'ADMIN' ? '不能封禁管理员' : ''"
            @click="doBan(row)"
          >
            封禁
          </el-button>
          <el-button
            v-else
            type="primary"
            link
            size="small"
            :disabled="handling === row.id"
            @click="doUnban(row)"
          >
            解封
          </el-button>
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
  </div>
</template>

<style scoped>
.head {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  margin-bottom: var(--space-md);
}

.search {
  width: 180px;
}

.status-sel {
  width: 100px;
}

.count {
  font-size: 13px;
  color: var(--text-muted);
  margin-left: var(--space-xs);
}

.refresh {
  margin-left: auto;
}

.table {
  width: 100%;
}

.user-cell {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
}

.user-meta {
  min-width: 0;
}

.nick {
  font-size: 13px;
  color: var(--text-main);
}

.uname {
  font-size: 12px;
  color: var(--text-faint);
  margin-top: 2px;
}

.on-sale {
  font-size: 13px;
  color: var(--text-body);
}

.time {
  font-size: 12px;
  color: var(--text-muted);
}

.pager {
  margin-top: var(--space-md);
  justify-content: flex-end;
}
</style>
