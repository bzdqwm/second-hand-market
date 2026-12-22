<script setup>
// AI 智能找货面板（Step 19）
//
// 交互：输入一句需求 → 点「帮我找」→ 一行状态提示 → 推荐文案逐字冒出 → 商品卡片
//
// ## 为什么只给一行状态，不给步骤列表
//
// 第一版把「语义检索中 / LLM 判参 / 联网补充 / 反向排序」四步全摊开给用户看，
// 还带「命中 3 件」「确认 0 件符合」这种内部指标。想的是「让用户看到 AI 在干活」，
// 实际效果是：
//   - 暴露了实现细节，用户不关心你用了几条线索、第几步；
//   - 「确认 0 件符合」这种话出现在界面上，比不给进度还伤士气；
//   - 降级时步骤会少几步，写死的列表反而自相矛盾。
//
// 所以改成一句话：正在干什么。用户只要知道「它没死、在跑」就够了。

import { ref, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { streamPost } from '../utils/sse'

const emit = defineEmits(['done'])
const router = useRouter()

const input = ref('')
const running = ref(false)
const statusText = ref('')
const answer = ref('')
const items = ref([])
const answerBox = ref()
let controller = null

// 阶段 → 给用户看的一句话。
// 刻意不写「第 3 步」「线索」这类词：用户要的是「它在找」，不是「它怎么找」。
const STAGE_TEXT = {
  parse: '正在理解你的需求…',
  search1: '正在平台商品库里找…',
  search2: '正在逐条核对商品信息…',
  search3: '正在补充资料…',
  search4: '正在整理结果…',
  relax: '没找够，放宽条件再看看…',
  answer: '正在写推荐…'
}

function setStatus(text) {
  if (text) statusText.value = text
}

function reset() {
  statusText.value = ''
  answer.value = ''
  items.value = []
}

function onFrame(frame) {
  const { stage, step, data, delta } = frame || {}

  // 文案增量：边到边显示
  if (delta) {
    answer.value += delta
    scrollAnswer()
    return
  }

  if (stage === 'items') {
    items.value = Array.isArray(data) ? data : []
    return
  }

  if (stage === 'result' || stage === 'answer') {
    return
  }

  if (stage === 'search' && step) {
    setStatus(STAGE_TEXT['search' + step] || '正在找…')
    return
  }

  if (stage === 'parse') {
    setStatus(STAGE_TEXT.parse)
    return
  }

  if (stage === 'relax') {
    setStatus(STAGE_TEXT.relax)
  }
}

function scrollAnswer() {
  nextTick(() => {
    const el = answerBox.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

async function start() {
  const q = input.value.trim()
  if (!q) {
    ElMessage.warning('先说说你想找什么')
    return
  }
  if (running.value) return

  running.value = true
  reset()
  statusText.value = '正在理解你的需求…'

  controller = new AbortController()

  try {
    await streamPost('/api/ai/guide', { query: q }, {
      signal: controller.signal,
      onFrame,
      onError: (msg) => {
        ElMessage.error(msg)
        statusText.value = ''
      },
      onDone: () => {
        statusText.value = ''
        emit('done', { items: items.value })
      }
    })
  } finally {
    running.value = false
    controller = null
  }
}

function stop() {
  controller?.abort()
  running.value = false
  statusText.value = ''
}

function goDetail(it) {
  router.push(`/item/${it.id}`)
}

function fmtPrice(v) {
  return '¥' + Number(v || 0).toFixed(2)
}

defineExpose({ start, stop })
</script>

<template>
  <div class="guide">
    <!-- 输入区 -->
    <div class="guide-input">
      <el-input
        v-model="input"
        placeholder="说说你想找什么，比如「3000 以内能玩原神的手机」"
        size="large"
        :disabled="running"
        clearable
        @keyup.enter="start"
      />
      <el-button v-if="!running" type="primary" size="large" @click="start">
        帮我找
      </el-button>
      <el-button v-else size="large" @click="stop">停</el-button>
    </div>

    <!-- 一行状态：只告诉用户「在干什么」，不暴露步骤 -->
    <div v-if="running && statusText" class="status">
      <span class="dot" />
      {{ statusText }}
    </div>

    <!-- 推荐文案 -->
    <div
      v-if="answer"
      ref="answerBox"
      class="answer-text"
    >{{ answer }}<span v-if="running" class="caret">▌</span></div>

    <!-- 商品卡片 -->
    <div v-if="items.length" class="cards">
      <div
        v-for="it in items"
        :key="it.id"
        class="gcard"
        @click="goDetail(it)"
      >
        <div class="gcover">
          <img v-if="it.coverUrl" :src="it.coverUrl" :alt="it.title" loading="lazy" />
          <span v-else class="gcover-empty">暂无图片</span>
        </div>
        <div class="gbody">
          <p class="gtitle">{{ it.title }}</p>
          <p class="gprice">{{ fmtPrice(it.price) }}</p>
          <p v-if="it.matchNote" class="gnote">{{ it.matchNote }}</p>
        </div>
      </div>
    </div>

    <!-- 空态：相当于线下导购迎上来那句「想找点什么？」
         这里不放「点击开始搜索」这种系统提示，那太像工具了 -->
    <div v-if="!answer && !running" class="empty">
      <p class="empty-lead">想淘点什么？说说你的需求就行 ✨</p>
      <p class="empty-example">比如「3000 以内能玩原神的手机」「500 左右收个机械键盘」</p>
      <p class="empty-tip">说得越具体，我筛得越准——预算、型号、主要用途都可以提。</p>
    </div>
  </div>
</template>

<style scoped>
.guide {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  box-shadow: 0 10px 28px rgba(180, 80, 30, 0.14);
  padding: var(--space-md);
}

.guide-input {
  display: flex;
  gap: var(--space-xs);
}

/* ---------- 状态行 ---------- */
.status {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: var(--space-sm);
  font-size: 13px;
  color: var(--brand);
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--brand);
  animation: pulse 1.1s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50%      { opacity: 0.35; transform: scale(0.8); }
}

/* ---------- 文案 ---------- */
.answer-text {
  margin-top: var(--space-sm);
  max-height: 360px;
  overflow-y: auto;
  font-size: 14px;
  line-height: 1.85;
  color: var(--text-main);
  white-space: pre-wrap;
}

.caret {
  color: var(--brand);
  animation: blink 1s step-end infinite;
}

@keyframes blink {
  50% { opacity: 0; }
}

.empty {
  margin-top: var(--space-md);
  line-height: 1.7;
}

.empty-lead {
  margin: 0 0 6px;
  font-size: 15px;
  color: var(--text-main);
}

.empty-example {
  margin: 0 0 4px;
  font-size: 13px;
  color: var(--text-muted);
}

.empty-tip {
  margin: 0;
  font-size: 12px;
  color: var(--text-faint);
}

/* ---------- 商品卡片 ---------- */
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: var(--space-sm);
  margin-top: var(--space-md);
}

.gcard {
  overflow: hidden;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  cursor: pointer;
  background: #fff;
  transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
}

.gcard:hover {
  transform: translateY(-3px);
  border-color: var(--brand);
  box-shadow: 0 8px 20px rgba(255, 107, 53, 0.16);
}

.gcover {
  aspect-ratio: 1 / 1;
  background: var(--border-light);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.gcover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.gcover-empty {
  font-size: 12px;
  color: var(--text-faint);
}

.gbody {
  padding: 8px 10px 10px;
}

.gtitle {
  margin: 0 0 4px;
  font-size: 13px;
  line-height: 1.4;
  color: var(--text-main);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 36px;
}

.gprice {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--brand);
}

.gnote {
  margin: 4px 0 0;
  font-size: 11px;
  line-height: 1.4;
  color: var(--text-muted);
}
</style>
