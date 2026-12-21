<script setup>
// 「我的」页：四个 Tab
//   我发布的 —— 商品管理入口
//   我买到的 —— 付款 / 取消 / 确认收货
//   我卖出的 —— 发货 / 取消
//   聊天     —— 和买家/卖家的对话，按商品分
//
// 为什么都放在这页而不是单独开页面：这些 Tab 都是「我的东西」，
// 用户脑子里的入口只有一个，拆成多个菜单项反而更难找。
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MyItemsPanel from '../components/MyItemsPanel.vue'
import OrderPanel from '../components/OrderPanel.vue'
import ChatPanel from '../components/ChatPanel.vue'

const route = useRoute()
const router = useRouter()

const TABS = [
  { key: 'items', label: '我发布的' },
  { key: 'bought', label: '我买到的' },
  { key: 'sold', label: '我卖出的' },
  { key: 'chat', label: '聊天' }
]

// Tab 状态同步到 URL query，刷新后还停在原来那个 Tab
const activeTab = ref(TABS.some((t) => t.key === route.query.tab) ? route.query.tab : 'items')

watch(activeTab, (tab) => {
  router.replace({ query: { ...route.query, tab } })
})

/**
 * 反过来也要监听 URL：从顶栏菜单点「我的宝贝」跳 /my?tab=bought 时，
 * 如果当前已经在这个页面，组件不会重新挂载，onMounted 那套初始化不会跑第二遍。
 * 只靠上面那个 watch 的话，用户点完菜单会发现页面纹丝不动。
 */
watch(
  () => route.query.tab,
  (tab) => {
    if (tab && TABS.some((t) => t.key === tab) && tab !== activeTab.value) {
      activeTab.value = tab
    }
  }
)
</script>

<template>
  <div class="my-page">
    <div class="my-card">
      <div class="my-head">
        <h1>我的</h1>
        <el-button v-if="activeTab === 'items'" type="primary" round @click="router.push('/sell')">
          发布闲置
        </el-button>
      </div>

      <el-tabs v-model="activeTab" class="my-tabs">
        <el-tab-pane v-for="t in TABS" :key="t.key" :label="t.label" :name="t.key">
          <!-- 用 key 强制切换时重建：各个面板的数据源不一样，
               保留旧实例会让上一个 Tab 的列表闪一下 -->
          <MyItemsPanel v-if="t.key === 'items'" :key="'items'" />
          <ChatPanel v-else-if="t.key === 'chat'" :key="'chat'" />
          <OrderPanel v-else :key="t.key" :role="t.key" />
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<style scoped>
.my-page {
  max-width: 900px;
  margin: 0 auto;
}

.my-card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: var(--space-lg);
}

.my-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-md);
}

.my-head h1 {
  font-size: 20px;
  color: var(--text-main);
}

/* Element Plus 的 Tab 默认带一条下边框，和卡片圆角放一起有点脏，去掉 */
.my-tabs :deep(.el-tabs__header) {
  margin-bottom: var(--space-md);
}
</style>
