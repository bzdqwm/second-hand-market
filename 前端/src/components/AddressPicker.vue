<script setup>
// 收货地址选择弹窗：两个 Tab —— 切换已有地址 / 新增地址
//
// 参考京东的交互：收银台地址卡片右侧有箭头，点开就是这个弹窗；
// 选中一个地址后立即回填到收银台，不用再点一次「保存」。
//
// 地区用「省 / 市 / 区」三个输入框，不做级联选择器：
// 级联选择器要内置一整份省市区字典（几千行数据），对二手交易平台没必要。
import { ref, reactive, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close } from '@element-plus/icons-vue'
import {
  getAddressList,
  createAddress,
  updateAddress,
  deleteAddress,
  setDefaultAddress,
  ADDRESS_TAGS
} from '../api/address'

const props = defineProps({
  visible: { type: Boolean, default: false },
  /** 当前选中的地址 id，打开弹窗时高亮它 */
  selectedId: { type: Number, default: null }
})

const emit = defineEmits(['update:visible', 'select'])

const tab = ref('list') // list | add
const list = ref([])
const loading = ref(false)
const saving = ref(false)
const tempId = ref(null) // 列表里临时选中的
const editingId = ref(null) // 非空 = 在编辑已有地址

const formRef = ref(null)
const form = reactive(emptyForm())

const rules = {
  receiverName: [{ required: true, message: '请输入收货人姓名', trigger: 'blur' }],
  receiverPhone: [
    { required: true, message: '请输入手机号码', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }
  ],
  detail: [{ required: true, message: '请输入详细地址', trigger: 'blur' }]
}

const isEdit = computed(() => editingId.value !== null)

watch(
  () => props.visible,
  (v) => {
    if (!v) return
    tab.value = 'list'
    editingId.value = null
    tempId.value = props.selectedId
    load()
  }
)

function emptyForm() {
  return {
    receiverName: '',
    receiverPhone: '',
    province: '',
    city: '',
    district: '',
    detail: '',
    telephone: '',
    email: '',
    tag: '',
    isDefault: false
  }
}

async function load() {
  loading.value = true
  try {
    list.value = await getAddressList()
    // 没有选中项也没默认地址时，默认选第一条
    if (tempId.value === null && list.value.length) {
      tempId.value = (list.value.find((a) => a.isDefault) || list.value[0]).id
    }
  } catch {
    list.value = []
  } finally {
    loading.value = false
  }
}

function close() {
  emit('update:visible', false)
}

function startAdd() {
  editingId.value = null
  Object.assign(form, emptyForm())
  tab.value = 'add'
}

function startEdit(a) {
  editingId.value = a.id
  Object.assign(form, {
    receiverName: a.receiverName || '',
    receiverPhone: a.receiverPhone || '',
    province: a.province || '',
    city: a.city || '',
    district: a.district || '',
    detail: a.detail || '',
    telephone: a.telephone || '',
    email: a.email || '',
    tag: a.tag || '',
    isDefault: !!a.isDefault
  })
  tab.value = 'add'
}

async function saveForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  const payload = {
    receiverName: form.receiverName.trim(),
    receiverPhone: form.receiverPhone.trim(),
    province: form.province.trim(),
    city: form.city.trim(),
    district: form.district.trim(),
    detail: form.detail.trim(),
    telephone: form.telephone.trim() || null,
    email: form.email.trim() || null,
    tag: form.tag || null,
    isDefault: form.isDefault
  }

  saving.value = true
  try {
    const saved = isEdit.value
      ? await updateAddress(editingId.value, payload)
      : await createAddress(payload)

    ElMessage.success(isEdit.value ? '地址已更新' : '地址已添加')
    // 保存完回到列表并选中刚存的那条，用户少点一次
    editingId.value = null
    tab.value = 'list'
    await load()
    tempId.value = saved?.id ?? tempId.value
  } catch {
    // 错误由拦截器统一提示
  } finally {
    saving.value = false
  }
}

async function makeDefault(a) {
  try {
    await setDefaultAddress(a.id)
    await load()
    ElMessage.success('已设为默认地址')
  } catch {
    // 忽略
  }
}

async function remove(a) {
  try {
    await ElMessageBox.confirm(`确定删除「${a.receiverName} ${a.detail}」这个地址吗？`, '删除地址', {
      confirmButtonText: '删除',
      cancelButtonText: '再想想',
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await deleteAddress(a.id)
    ElMessage.success('已删除')
    if (tempId.value === a.id) tempId.value = null
    await load()
  } catch {
    // 忽略
  }
}

/** 底部「保存」：列表 Tab 是确认选择，新增 Tab 是保存地址 */
async function confirm() {
  if (tab.value === 'add') {
    await saveForm()
    return
  }
  const picked = list.value.find((a) => a.id === tempId.value)
  if (!picked) {
    ElMessage.warning('请先选择一个收货地址')
    return
  }
  emit('select', picked)
  close()
}

function maskPhone(p) {
  if (!p || p.length < 7) return p || ''
  return p.slice(0, 3) + '****' + p.slice(-4)
}

/** 自定义标签：点「+ 自定义」时切到输入态 */
const customTag = ref(false)
const customTagText = ref('')

function pickTag(t) {
  form.tag = t
  customTag.value = false
}

function openCustomTag() {
  customTag.value = true
  customTagText.value = ''
}

function applyCustomTag() {
  const t = customTagText.value.trim()
  if (!t) {
    customTag.value = false
    return
  }
  form.tag = t.slice(0, 10)
  customTag.value = false
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    width="760px"
    top="8vh"
    :close-on-click-modal="false"
    class="ap-dialog"
    @update:model-value="emit('update:visible', $event)"
  >
    <template #header>
      <div class="ap-head">
        <div class="ap-tabs">
          <span class="ap-tab" :class="{ active: tab === 'list' }" @click="tab = 'list'">
            切换收货地址
          </span>
          <span class="ap-tab" :class="{ active: tab === 'add' }" @click="startAdd">
            {{ isEdit ? '编辑收货地址' : '新增收货地址' }}
          </span>
        </div>
        <el-icon class="ap-close" @click="close"><Close /></el-icon>
      </div>
    </template>

    <!-- ============ Tab 1：切换地址 ============ -->
    <div v-if="tab === 'list'" class="ap-body">
      <div v-if="loading" class="ap-empty">加载中…</div>
      <el-empty v-else-if="!list.length" description="还没有收货地址，去新增一个吧">
        <el-button type="danger" @click="startAdd">新增收货地址</el-button>
      </el-empty>

      <div v-else class="ap-grid">
        <div
          v-for="a in list"
          :key="a.id"
          class="ap-card"
          :class="{ selected: a.id === tempId }"
          @click="tempId = a.id"
        >
          <div class="ap-card-head">
            <span v-if="a.isDefault" class="ap-tag-default">✓ 默认</span>
            <span v-if="a.tag" class="ap-tag">{{ a.tag }}</span>
            <span class="ap-region">{{ a.fullAddress }}</span>
          </div>
          <div class="ap-name">
            {{ a.receiverName }} {{ maskPhone(a.receiverPhone) }}
          </div>

          <!-- hover 才出现，避免卡片太吵 -->
          <div class="ap-ops" @click.stop>
            <span @click="makeDefault(a)">设为默认</span>
            <span @click="startEdit(a)">编辑</span>
            <span @click="remove(a)">删除</span>
          </div>
        </div>

        <div class="ap-card ap-card-add" @click="startAdd">
          <span class="ap-plus">+</span>
          <span>新增收货地址</span>
        </div>
      </div>
    </div>

    <!-- ============ Tab 2：新增 / 编辑 ============ -->
    <div v-else class="ap-body">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="92px">
        <el-form-item label="所在地区" required>
          <div class="ap-region-row">
            <el-input v-model="form.province" maxlength="30" placeholder="省" />
            <el-input v-model="form.city" maxlength="30" placeholder="市" />
            <el-input v-model="form.district" maxlength="30" placeholder="区/县" />
          </div>
        </el-form-item>

        <el-form-item label="详细地址" prop="detail">
          <el-input
            v-model="form.detail"
            type="textarea"
            :rows="2"
            maxlength="200"
            show-word-limit
            placeholder="请输入道路、小区、单元楼、门牌号等详细信息"
          />
        </el-form-item>

        <el-form-item label="收货人姓名" prop="receiverName">
          <el-input v-model="form.receiverName" maxlength="50" placeholder="请输入收货人姓名" />
        </el-form-item>

        <el-form-item label="手机号码" prop="receiverPhone">
          <el-input v-model="form.receiverPhone" maxlength="11" placeholder="请输入手机号码" />
        </el-form-item>

        <el-form-item label="固定电话">
          <el-input v-model="form.telephone" maxlength="20" placeholder="选填" />
        </el-form-item>

        <el-form-item label="邮箱地址">
          <el-input v-model="form.email" maxlength="100" placeholder="选填" />
        </el-form-item>

        <el-form-item label="添加标签">
          <div class="ap-tags">
            <span
              v-for="t in ADDRESS_TAGS"
              :key="t"
              class="ap-tag-btn"
              :class="{ active: form.tag === t }"
              @click="pickTag(t)"
            >
              {{ t }}
            </span>
            <el-input
              v-if="customTag"
              v-model="customTagText"
              size="small"
              maxlength="10"
              class="ap-tag-input"
              placeholder="标签名"
              @keyup.enter="applyCustomTag"
              @blur="applyCustomTag"
            />
            <span v-else class="ap-tag-btn" @click="openCustomTag">+ 自定义</span>
          </div>
        </el-form-item>

        <el-form-item>
          <el-checkbox v-model="form.isDefault">设为默认收货地址</el-checkbox>
        </el-form-item>
      </el-form>
    </div>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="danger" :loading="saving" @click="confirm">
        {{ tab === 'add' ? '保存' : '保存' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
/* ---------- 弹窗头 ---------- */
.ap-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.ap-tabs {
  display: flex;
  gap: 22px;
}

.ap-tab {
  font-size: 15px;
  color: var(--text-body);
  cursor: pointer;
  padding-bottom: 6px;
  border-bottom: 2px solid transparent;
}

.ap-tab.active {
  color: #e1251b;
  border-bottom-color: #e1251b;
  font-weight: 600;
}

.ap-close {
  cursor: pointer;
  color: var(--text-muted);
  font-size: 18px;
}

.ap-body {
  min-height: 220px;
}

.ap-empty {
  padding: 60px 0;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
}

/* ---------- 地址卡片网格 ---------- */
.ap-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  max-height: 46vh;
  overflow-y: auto;
  padding: 4px;
}

.ap-card {
  position: relative;
  min-height: 108px;
  padding: 12px 12px 10px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: border-color 0.15s;
  overflow: hidden;
}

.ap-card:hover {
  border-color: #f0a5a0;
}

.ap-card.selected {
  border-color: #e1251b;
  border-width: 1.5px;
}

.ap-card.selected::after {
  content: '✓';
  position: absolute;
  top: 0;
  right: 0;
  padding: 1px 6px;
  font-size: 11px;
  color: #fff;
  background: #e1251b;
  border-bottom-left-radius: 6px;
}

.ap-card-head {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}

.ap-tag-default {
  font-size: 11px;
  color: #e1251b;
  border: 1px solid #f5b7b3;
  border-radius: 3px;
  padding: 0 4px;
  line-height: 15px;
  flex-shrink: 0;
}

.ap-tag {
  font-size: 11px;
  color: #1e80ff;
  border: 1px solid #a8c8f5;
  border-radius: 3px;
  padding: 0 4px;
  line-height: 15px;
  flex-shrink: 0;
}

.ap-region {
  font-size: 13px;
  color: var(--text-main);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ap-name {
  font-size: 12px;
  color: var(--text-body);
}

/* 操作条：平时藏起来，hover 才出来，不然卡片太挤 */
.ap-ops {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 5px 10px;
  background: rgba(0, 0, 0, 0.55);
  opacity: 0;
  transition: opacity 0.15s;
}

.ap-card:hover .ap-ops {
  opacity: 1;
}

.ap-ops span {
  font-size: 12px;
  color: #fff;
  cursor: pointer;
}

.ap-ops span:hover {
  text-decoration: underline;
}

/* 新增卡片 */
.ap-card-add {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--text-muted);
  font-size: 13px;
  border-style: dashed;
}

.ap-plus {
  font-size: 24px;
  line-height: 1;
  color: var(--text-faint);
}

/* ---------- 表单 ---------- */
.ap-body :deep(.el-form-item) {
  margin-bottom: 16px;
}

.ap-region-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  width: 100%;
}

.ap-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ap-tag-btn {
  padding: 4px 14px;
  font-size: 13px;
  color: var(--text-body);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.ap-tag-btn:hover {
  border-color: #e1251b;
  color: #e1251b;
}

.ap-tag-btn.active {
  border-color: #e1251b;
  color: #e1251b;
  background: #fff5f4;
}

.ap-tag-input {
  width: 100px;
}

@media (max-width: 760px) {
  .ap-grid {
    grid-template-columns: 1fr;
  }
}
</style>
