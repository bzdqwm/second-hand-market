<script setup>
// 商品详情页的聊天抽屉
//
// 打开流程：开会话（或复用）→ 拉最近 30 条 → 标记已读 → 订阅实时推送。
// 发送流程：优先走 WebSocket；连接不通就退回 REST 接口，
//          两条路的服务端逻辑完全一样（都走 ChatService.send），只是通道不同。
import { ref, watch, nextTick, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { Close, WarningFilled } from '@element-plus/icons-vue'
import {
  openChatSession,
  getChatMessages,
  sendChatMessage,
  markChatRead,
  newClientMsgId
} from '../api/chat'
import chatSocket, { WS_EVENT } from '../utils/chatSocket'

const props = defineProps({
  visible: { type: Boolean, default: false },
  /**
   * 商品 id：从详情页点「联系卖家」进来时传，组件自己开会话。
   * 和 sessionId 二选一，sessionId 优先。
   */
  itemId: { type: Number, default: null },
  /** 会话 id：从「我的 → 聊天」列表点进来时传，会话已经存在 */
  sessionId: { type: Number, default: null },
  /** 标题：详情页传卖家昵称，列表页传对端昵称 */
  title: { type: String, default: '' },
  /** 副标题：详情页传商品标题，列表页可以不传 */
  subtitle: { type: String, default: '' }
})
const emit = defineEmits(['update:visible'])

const curSessionId = ref(null)
const messages = ref([])
const loading = ref(false)
const sending = ref(false)
const draft = ref('')
const listRef = ref(null)

/** 当前会话里，我这边还没被提示过的 flagged 消息的提示文案 */
const activeTip = ref('')

let offMessage = null
let offReconnect = null

// ---------- 打开 ----------

watch(
  () => props.visible,
  async (v) => {
    if (!v) {
      cleanup()
      return
    }
    if (!props.itemId && !props.sessionId) return
    await loadSession()
    bindSocket()
    connectSocket()
  }
)

async function loadSession() {
  loading.value = true
  try {
    // 两种入口：已有会话直接用；从商品进来才需要开会话
    curSessionId.value = props.sessionId || (await openChatSession(props.itemId))
    messages.value = await getChatMessages(curSessionId.value, { limit: 30 })
    scrollToBottom()
    // 打开就标已读，不然红点会一直挂着
    await markChatRead(curSessionId.value).catch(() => {})
  } catch (e) {
    ElMessage.error('打开会话失败')
    close()
  } finally {
    loading.value = false
  }
}

function connectSocket() {
  chatSocket.connect()
}

function bindSocket() {
  offMessage = chatSocket.on(WS_EVENT.CHAT_MESSAGE, (payload) => {
    const msg = payload.data
    // 只收当前这个会话的。别的会话的消息由未读红点去提示，不要塞进当前窗口
    if (!msg || msg.sessionId !== curSessionId.value) return
    // 自己发的消息已经本地插入过了，避免重复（服务端对发送方回的是 SENT 不是 CHAT_MESSAGE，
    // 这里再挡一层是防御）
    if (messages.value.some((m) => m.id === msg.id)) return
    messages.value.push(msg)
    if (msg.flagged && msg.flagTip) {
      activeTip.value = msg.flagTip
    }
    scrollToBottom()
    markChatRead(curSessionId.value).catch(() => {})
  })

  // 断线重连成功后补消息：只拉本地最大 id 之后的，不重拉全部
  offReconnect = chatSocket.onReconnect(async () => {
    if (!curSessionId.value) return
    const lastId = messages.value.length
      ? messages.value[messages.value.length - 1].id
      : null
    try {
      const missed = await getChatMessages(curSessionId.value, { afterId: lastId, limit: 100 })
      for (const m of missed) {
        if (!messages.value.some((x) => x.id === m.id)) {
          messages.value.push(m)
        }
      }
      if (missed.length) scrollToBottom()
    } catch (e) {
      /* 补消息失败不影响已显示的 */
    }
  })
}

function cleanup() {
  if (offMessage) {
    offMessage()
    offMessage = null
  }
  if (offReconnect) {
    offReconnect()
    offReconnect = null
  }
  curSessionId.value = null
  messages.value = []
  draft.value = ''
  activeTip.value = ''
}

onBeforeUnmount(cleanup)

// ---------- 发送 ----------

async function handleSend() {
  const text = draft.value.trim()
  if (!text || sending.value || !curSessionId.value) return

  sending.value = true
  const clientMsgId = newClientMsgId()

  // 乐观更新：先插一条本地消息，界面立刻有反馈。
  // id 用负数占位，等 WebSocket 的 SENT 回执或 REST 返回后再替换成真 id。
  const temp = {
    id: -Date.now(),
    sessionId: curSessionId.value,
    content: text,
    mine: true,
    flagged: false,
    flagTip: null,
    read: false,
    createTime: new Date().toISOString(),
    pending: true
  }
  messages.value.push(temp)
  draft.value = ''
  scrollToBottom()

  try {
    // 优先 WebSocket：延迟最低。发不出去（连接断了）再退回 REST
    const ok = chatSocket.send({ sessionId: curSessionId.value, content: text, clientMsgId })
    if (ok) {
      // 服务端会回 SENT，或者直接返回真消息。这里简单起见用 REST 拿一次正确结果，
      // 保证 flagged / flagTip 是后端算的，前端不自己猜敏感词
      const saved = await sendChatMessage(curSessionId.value, text, clientMsgId)
      replaceTemp(temp, saved)
    } else {
      const saved = await sendChatMessage(curSessionId.value, text, clientMsgId)
      replaceTemp(temp, saved)
    }
  } catch (e) {
    // 发失败了，把草稿还给用户，别让人白打半天字
    messages.value = messages.value.filter((m) => m.id !== temp.id)
    draft.value = text
    ElMessage.error('发送失败，请重试')
  } finally {
    sending.value = false
  }
}

function replaceTemp(temp, saved) {
  const idx = messages.value.findIndex((m) => m.id === temp.id)
  if (idx === -1 || !saved) return
  messages.value[idx] = saved
  if (saved.flagged && saved.flagTip) {
    activeTip.value = saved.flagTip
  }
  scrollToBottom()
}

// ---------- 工具 ----------

async function scrollToBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

function close() {
  emit('update:visible', false)
}

function onEnter(e) {
  // Shift+Enter 换行，Enter 直接发
  if (e.shiftKey) return
  e.preventDefault()
  handleSend()
}
</script>

<template>
  <el-drawer
    :model-value="visible"
    direction="rtl"
    size="440px"
    :with-header="false"
    @update:model-value="(v) => emit('update:visible', v)"
  >
    <div class="chat-wrap">
      <!-- 顶部：跟谁聊、聊的哪件货 -->
      <div class="chat-head">
        <div class="head-main">
          <span class="head-name">{{ title || '聊天' }}</span>
          <span v-if="subtitle" class="head-sub">关于「{{ subtitle }}」</span>
        </div>
        <el-icon class="head-close" @click="close"><Close /></el-icon>
      </div>

      <!-- 敏感词提示条：常驻在消息区上方，不打断输入 -->
      <div v-if="activeTip" class="warn-bar">
        <el-icon><WarningFilled /></el-icon>
        <span>{{ activeTip }}</span>
      </div>

      <!-- 消息列表 -->
      <div ref="listRef" v-loading="loading" class="msg-list">
        <div v-if="!loading && !messages.length" class="msg-empty">
          还没有聊天记录，先打个招呼吧
        </div>
        <div
          v-for="m in messages"
          :key="m.id"
          class="msg-row"
          :class="{ mine: m.mine }"
        >
          <div class="bubble" :class="{ mine: m.mine, pending: m.pending }">
            {{ m.content }}
          </div>
        </div>
      </div>

      <!-- 输入区 -->
      <div class="chat-input">
        <el-input
          v-model="draft"
          type="textarea"
          :rows="2"
          resize="none"
          maxlength="1000"
          placeholder="说点什么…（Enter 发送，Shift+Enter 换行）"
          @keydown.enter="onEnter"
        />
        <el-button type="primary" :loading="sending" :disabled="!draft.trim()" @click="handleSend">
          发送
        </el-button>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.chat-wrap {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.chat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 0 14px;
  border-bottom: 1px solid var(--border-color, #ebeef5);
}

.head-main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.head-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main, #303133);
}

.head-sub {
  font-size: 12px;
  color: var(--text-sub, #909399);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.head-close {
  cursor: pointer;
  color: var(--text-sub, #909399);
  flex-shrink: 0;
}

.head-close:hover {
  color: var(--text-main, #303133);
}

/* 提示条用琥珀色，够显眼但不刺眼——聊天里正事是说话，提示不该抢焦点 */
.warn-bar {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #fdf6ec;
  border: 1px solid #faecd8;
  color: #b88230;
  font-size: 12px;
  line-height: 1.5;
}

.msg-list {
  flex: 1;
  overflow-y: auto;
  padding: 14px 4px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.msg-empty {
  margin: auto;
  color: var(--text-sub, #909399);
  font-size: 13px;
}

.msg-row {
  display: flex;
  justify-content: flex-start;
}

.msg-row.mine {
  justify-content: flex-end;
}

.bubble {
  max-width: 78%;
  padding: 8px 12px;
  border-radius: 10px;
  background: #f4f4f5;
  color: var(--text-main, #303133);
  font-size: 14px;
  line-height: 1.55;
  word-break: break-word;
  white-space: pre-wrap;
}

.bubble.mine {
  background: #ff6b35;
  color: #fff;
}

/* 还没确认存下来的消息，淡一点，让用户知道「在发」 */
.bubble.pending {
  opacity: 0.6;
}

.chat-input {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  padding-top: 12px;
  border-top: 1px solid var(--border-color, #ebeef5);
}
</style>
