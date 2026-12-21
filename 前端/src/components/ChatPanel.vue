<script setup>
// 「我的 → 聊天」Tab：所有会话列表
//
// 买家和卖家身份的会话都在同一个列表里——用户脑子里的入口只有一个「聊天」，
// 拆成「我买到的聊天」「我卖出的聊天」反而更难找。
// 会话前面会用小标签标出「买家」还是「卖家」，点进去就知道自己在跟谁、聊哪件货。
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { chatState, refreshUnread } from '../utils/chatStore'
import ChatDrawer from './ChatDrawer.vue'

const router = useRouter()

// 直接读全局状态，不自己再存一份。
// 好处：右侧菜单的红点和这里的列表永远是同一份数据，不会出现
// 「列表已经未读清零了，右边红点还挂着」这种不一致。
const rows = computed(() => chatState.sessions)
const loading = ref(false)

// 抽屉状态
const drawerVisible = ref(false)
const activeSession = ref(null)

async function load() {
  loading.value = true
  try {
    await refreshUnread()
  } finally {
    loading.value = false
  }
}

onMounted(load)

function open(row) {
  activeSession.value = row
  drawerVisible.value = true
}

/**
 * 抽屉关掉后重算未读。
 *
 * 为什么不是本地把这个会话的 unread 置 0：抽屉打开时后端会把消息标已读，
 * 以服务端返回的为准才不会算错（比如抽屉打开但一条都没看就关了）。
 */
function onDrawerClose() {
  refreshUnread()
}

function goItem(row) {
  router.push(`/item/${row.itemId}`)
}

/** 时间显示：今天只显示时分，昨天显示「昨天」，更早显示日期 */
function timeText(t) {
  if (!t) return ''
  const d = new Date(t)
  const now = new Date()
  const sameDay =
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  if (sameDay) {
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  }
  return `${d.getMonth() + 1}月${d.getDate()}日`
}
</script>

<template>
  <div v-loading="loading" class="chat-list-wrap">
    <el-empty v-if="!loading && !rows.length" description="还没有聊天记录，去商品页联系卖家吧" />

    <div
      v-for="row in rows"
      :key="row.id"
      class="conv"
      @click="open(row)"
    >
      <!-- 左边：商品封面，点它跳商品详情（不是进聊天） -->
      <div class="conv-cover" @click.stop="goItem(row)">
        <img v-if="row.itemCover" :src="row.itemCover" alt="" />
        <div v-else class="cover-empty">无图</div>
      </div>

      <div class="conv-main">
        <div class="conv-top">
          <span class="conv-name">{{ row.otherNickname || '用户' }}</span>
          <span class="conv-tag" :class="row.iAmBuyer ? 'tag-buy' : 'tag-sell'">
            {{ row.iAmBuyer ? '买家' : '卖家' }}
          </span>
          <span class="conv-time">{{ timeText(row.lastMsgTime) }}</span>
        </div>
        <div class="conv-item">{{ row.itemTitle }}</div>
        <div class="conv-last">
          <span class="last-text">{{ row.lastMsgContent || '还没有消息' }}</span>
          <span v-if="row.unread > 0" class="unread">{{ row.unread > 99 ? '99+' : row.unread }}</span>
        </div>
      </div>
    </div>

    <ChatDrawer
      v-model:visible="drawerVisible"
      :session-id="activeSession?.id ?? null"
      :title="activeSession?.otherNickname || ''"
      :subtitle="activeSession?.itemTitle || ''"
      @update:visible="onDrawerClose"
    />
  </div>
</template>

<style scoped>
.chat-list-wrap {
  min-height: 200px;
}

.conv {
  display: flex;
  gap: 12px;
  padding: 14px 4px;
  border-bottom: 1px solid var(--border-color, #f0f0f0);
  cursor: pointer;
  transition: background 0.15s;
}

.conv:hover {
  background: var(--bg-hover, #fafafa);
}

.conv-cover {
  width: 54px;
  height: 54px;
  flex-shrink: 0;
  border-radius: 6px;
  overflow: hidden;
  background: #f5f5f5;
}

.conv-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.cover-empty {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: #bbb;
}

.conv-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.conv-top {
  display: flex;
  align-items: center;
  gap: 6px;
}

.conv-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main, #303133);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 3px;
  flex-shrink: 0;
}

.tag-buy {
  color: #d06a1f;
  background: #fdf1e6;
}

.tag-sell {
  color: #2f7d4f;
  background: #eaf6ee;
}

.conv-time {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-sub, #909399);
  flex-shrink: 0;
}

.conv-item {
  font-size: 12px;
  color: var(--text-sub, #909399);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-last {
  display: flex;
  align-items: center;
  gap: 8px;
}

.last-text {
  flex: 1;
  font-size: 13px;
  color: var(--text-main, #606266);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.unread {
  flex-shrink: 0;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: #ff4d4f;
  color: #fff;
  font-size: 11px;
  line-height: 18px;
  text-align: center;
}
</style>
