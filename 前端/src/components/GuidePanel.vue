<script setup>
// AI 智能找货面板（Step 19）
//
// 交互：
//   输入一句需求 → 点「帮我找」→ 左边实时显示检索进度 → 右边推荐文案逐字冒出来
//
// 两个不能踩的坑：
//
// 1. **步骤必须追加式渲染，不能预设固定 4 步。**
//    降级时步骤会少（L1 联网挂了只走前两步），短路命中时更是走完第 2 步
//    就直接出答案。如果写死「显示 4 个步骤、第 3 个打勾」，
//    降级时界面就自相矛盾了。
//
// 2. **商品卡片是最后才到的，不能卡住文案。**
//    文案是流式的，用户边看边读；卡片要等 Python 出 result 帧、
//    Java 再回查 MySQL 才有。所以两者分开渲染，谁先到谁先显示。

import { ref, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { streamPost } from '../utils/sse'

const emit = defineEmits(['done'])
const router = useRouter()

const input = ref('')
const running = ref(false)
const stages = ref([])        // 追加式的步骤列表
const answer = ref('')
const items = ref([])
const degraded = ref('')
const notice = ref('')
const answerBox = ref()
let controller = null

// 步骤文案：把后端的事件翻译成用户看得懂的话
const STEP_LABEL = {
  1: '在平台商品库里检索',
  2: '逐条核对描述里有没有你要的',
  3: '联网补充资料',
  4: '按「能买到」优先排序'
}

const STAGE_LABEL = {
  parse: '理解你的需求',
  relax: '没找够，放宽条件再试'
}

function pushStage(text, state = 'done') {
  // 同一个 step 的「进行中」和「完成」合并成一条，不要刷出两行
  const last = stages.value[stages.value.length - 1]
  if (last && last.text === text) {
    last.state = state
    return
  }
  stages.value.push({ text, state })
}

function appendStage(text) {
  stages.value.push({ text, state: 'done' })
}

function onFrame(frame) {
  const { stage, step, data, delta } = frame || {}

  if (delta) {
    answer.value += delta
    scrollAnswer()
    return
  }

  if (stage === 'answer') return

  if (stage === 'items') {
    items.value = Array.isArray(data) ? data : []
    return
  }

  if (stage === 'result') {
    degraded.value = data?.degraded || ''
    notice.value = data?.notice || ''
    return
  }

  if (stage === 'search' && step) {
    const label = STEP_LABEL[step] || `第 ${step} 步`
    // 第 2 步完成、或者短路命中时，把「在找」标记成完成
    const doneLike =
      (step === 1 && data?.status?.includes('完成')) ||
      (step === 2 && data?.status?.includes('完成')) ||
      (step === 3 && (data?.status?.includes('完成') || data?.status?.includes('降级'))) ||
      step === 4
    pushStage(label, doneLike ? 'done' : 'active')

    // 把关键数字补进步骤里，别让用户对着「检索中」干等
    if (step === 1 && data?.count != null) {
      setHint('第 1 步', `命中 ${data.count} 件`)
    }
    if (step === 2 && data?.matched != null) {
      setHint('第 2 步', `确认 ${data.matched} 件符合`)
    }
    if (step === 3 && data?.status === '联网不可用，已降级') {
      setHint('第 3 步', '联网不可用，只按卖家描述判断')
    }
    return
  }

  if (stage === 'parse') {
    pushStage(STAGE_LABEL.parse, 'done')
    const d = data || {}
    const bits = []
    if (d.category) bits.push(d.category)
    if (d.budget_max) bits.push(`预算 ≤ ${Math.round(d.budget_max)} 元`)
    if (d.must_have?.length) bits.push(`必须有 ${d.must_have.join('、')}`)
    if (bits.length) setHint(STAGE_LABEL.parse, bits.join(' · '))
    return
  }

  if (stage === 'relax') {
    const d = data || {}
    const text = d.round >= 2
      ? `${STAGE_LABEL.relax}（去掉硬性要求）`
      : `${STAGE_LABEL.relax}（预算放宽到 ${Math.round(d.budget_max || 0)} 元）`
    appendStage(text)
  }
}

// 给某一步补一句副标题（不新增一条步骤）
function setHint(matchText, hint) {
  for (let i = stages.value.length - 1; i >= 0; i--) {
    if (stages.value[i].text.startsWith(matchText) || stages.value[i].text === STEP_LABEL[1]) {
      stages.value[i].hint = hint
      return
    }
  }
  // 找不到就挂到最后一条上
  const last = stages.value[stages.value.length - 1]
  if (last) last.hint = hint
}

function scrollAnswer() {
  // 流式输出时自动滚到底，不然用户得自己往下扒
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
  stages.value = []
  answer.value = ''
  items.value = []
  degraded.value = ''
  notice.value = ''

  controller = new AbortController()

  try {
    await streamPost('/api/ai/guide', { query: q }, {
      signal: controller.signal,
      onFrame,
      onError: (msg) => {
        ElMessage.error(msg)
        pushStage(msg, 'error')
      },
      onDone: () => {
        // 全部步骤收尾：还在转的直接标完成
        stages.value.forEach((s) => {
          if (s.state === 'active') s.state = 'done'
        })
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
}

function goDetail(it) {
  router.push(`/item/${it.id}`)
}

function fmtPrice(v) {
  return '¥' + Number(v || 0).toFixed(2)
}

// 外层可以通过 ref 调这些
defineExpose({ start, stop })
</script>

<template>
  <div class="guide">
    <!-- 输入区 -->
    <div class="guide-input">
      <el-input
        v-model="input"
        placeholder="用一句话说清楚你要什么，比如「有没有带卡农接口的效果器」「预算 3000 以内的 iPad」"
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

    <div class="guide-body">
      <!-- 左：检索过程 -->
      <div class="guide-steps">
        <div class="steps-title">检索过程</div>

        <div v-if="!stages.length && !running" class="steps-empty">
          输入需求后，这里会显示 AI 是怎么一步步帮你找的
        </div>

        <ul v-else class="step-list">
          <li
            v-for="(s, i) in stages"
            :key="i"
            class="step"
            :class="s.state"
          >
            <span class="step-dot">
              <span v-if="s.state === 'active'" class="dot-spin" />
              <span v-else-if="s.state === 'error'" class="dot-err">!</span>
              <span v-else class="dot-ok">✓</span>
            </span>
            <span class="step-text">
              {{ s.text }}
              <em v-if="s.hint" class="step-hint">{{ s.hint }}</em>
            </span>
          </li>
        </ul>
      </div>

      <!-- 右：答案 + 商品 -->
      <div class="guide-answer">
        <div v-if="notice" class="notice">{{ notice }}</div>
        <div v-if="degraded" class="degraded">
          联网资料暂时不可用，下面的判断只基于卖家描述，部分参数可能没查到
        </div>

        <div
          v-if="answer"
          ref="answerBox"
          class="answer-text"
        >{{ answer }}<span v-if="running" class="caret">▌</span></div>

        <div v-if="items.length" class="cards">
          <div
            v-for="it in items"
            :key="it.id"
            class="gcard"
            @click="goDetail(it)"
          >
            <div class="gcover">
              <img v-if="it.coverUrl" :src="it.coverUrl" :alt="it.title" />
            </div>
            <div class="gbody">
              <p class="gtitle">{{ it.title }}</p>
              <p class="gprice">{{ fmtPrice(it.price) }}</p>
              <p v-if="it.matchNote" class="gnote">{{ it.matchNote }}</p>
            </div>
          </div>
        </div>

        <div v-if="!answer && !running" class="answer-empty">
          结果会显示在这里
        </div>
      </div>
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

.guide-body {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: var(--space-md);
  margin-top: var(--space-md);
}

/* ---------- 左：步骤 ---------- */
.guide-steps {
  border-right: 1px solid var(--border-light);
  padding-right: var(--space-md);
}

.steps-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: var(--space-sm);
}

.steps-empty,
.answer-empty {
  font-size: 13px;
  color: var(--text-faint);
  line-height: 1.7;
}

.step-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.step {
  display: flex;
  gap: 8px;
  padding: 6px 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-body);
}

.step.active {
  color: var(--brand);
  font-weight: 600;
}

.step.error {
  color: #d93026;
}

.step-dot {
  flex: 0 0 auto;
  width: 16px;
  text-align: center;
}

.dot-ok {
  color: #22a06b;
}

.dot-err {
  color: #d93026;
  font-weight: 700;
}

.dot-spin {
  display: inline-block;
  width: 10px;
  height: 10px;
  border: 2px solid var(--brand);
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.step-hint {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-size: 12px;
  color: var(--text-muted);
}

/* ---------- 右：答案 ---------- */
.guide-answer {
  min-width: 0;
}

.notice,
.degraded {
  margin-bottom: var(--space-xs);
  padding: 8px 12px;
  border-radius: var(--radius-xs);
  font-size: 13px;
  line-height: 1.6;
}

.notice {
  background: #fff7e6;
  color: #8a5a00;
}

.degraded {
  background: #eef4ff;
  color: #22559c;
}

.answer-text {
  max-height: 340px;
  overflow-y: auto;
  font-size: 14px;
  line-height: 1.8;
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
}

.gcover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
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

@media (max-width: 900px) {
  .guide-body {
    grid-template-columns: 1fr;
  }

  .guide-steps {
    border-right: none;
    border-bottom: 1px solid var(--border-light);
    padding-right: 0;
    padding-bottom: var(--space-sm);
  }
}
</style>
