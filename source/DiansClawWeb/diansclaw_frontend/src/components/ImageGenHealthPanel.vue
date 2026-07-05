<template>
  <div class="modal-backdrop" @click.self="$emit('close')">
    <div class="modal-card modal-wide health-modal">
      <div class="modal-header">
        <h2 class="modal-title">{{ title }}</h2>
        <button class="modal-close" @click="$emit('close')" title="Close">✕</button>
      </div>

      <div v-if="loading" class="modal-body">
        <div class="modal-status">检查中…</div>
      </div>

      <template v-else>
        <div v-if="error" class="modal-error">{{ error }}</div>
        <div v-else-if="report && envConfig" class="modal-body health-body">
          <div class="health-overview" :class="report.ok ? 'ok' : 'warn'">
            <div class="health-title">{{ report.ok ? `${shortTitle}环境正常` : `${shortTitle}环境未就绪` }}</div>
            <div class="health-subtitle">{{ report.ok ? '可以直接使用当前图片能力。' : firstIssue || '请根据下方提示完成配置。' }}</div>
          </div>

          <div class="health-grid">
            <div class="health-section">
              <div class="health-section-title">检查项</div>
              <div class="health-check-list">
                <div
                  v-for="item in report.checks"
                  :key="item.name"
                  class="health-check-item"
                  :class="item.ok ? 'ok' : 'warn'"
                >
                  <span class="health-check-icon">{{ item.ok ? '✓' : '!' }}</span>
                  <div>
                    <div class="health-check-name">{{ item.name }}</div>
                    <div class="health-check-message">{{ item.message }}</div>
                  </div>
                </div>
              </div>
            </div>

            <div class="health-section">
              <div class="health-section-title">在线配置</div>
              <div class="health-config-path">{{ envConfig.config_path }}</div>
              <div v-for="field in envConfig.fields" :key="field.key" class="health-form-item">
                <label class="health-form-label" :for="field.key">{{ field.label }}</label>
                <input
                  :id="field.key"
                  v-model="draft[field.key]"
                  class="health-input"
                  :type="field.secret ? 'password' : 'text'"
                  :placeholder="field.example || field.key"
                  autocomplete="off"
                />
              </div>
            </div>
          </div>

          <div class="health-section">
            <div class="health-section-title">当前状态</div>
            <div class="health-kv"><span>workspace</span><code>{{ report.workspace_dir }}</code></div>
            <div class="health-kv"><span>skill</span><code>{{ report.skill_dir }}</code></div>
            <div class="health-kv"><span>base_url</span><code>{{ report.config.base_url || '未配置' }}</code></div>
            <div class="health-kv"><span>api_key</span><code>{{ report.config.api_key }}</code></div>
            <div class="health-kv"><span>model</span><code>{{ report.config.model }}</code></div>
            <div class="health-kv"><span>output_dir</span><code>{{ report.config.output_dir }}</code></div>
          </div>

          <div class="health-section">
            <div class="health-section-title">配置文件状态</div>
            <ul class="health-list">
              <li v-for="item in report.config_files" :key="item">{{ item }}</li>
            </ul>
          </div>

          <div class="health-section">
            <div class="health-section-title">建议</div>
            <ul class="health-list">
              <li v-for="tip in report.tips" :key="tip">{{ tip }}</li>
            </ul>
          </div>
        </div>
      </template>

      <div class="modal-footer">
        <button class="btn-secondary" @click="$emit('close')">Close</button>
        <button class="btn-secondary" :disabled="loading || saving" @click="loadAll">重新检查</button>
        <button class="btn-primary" :disabled="loading || saving || !isDirty" @click="saveConfig">
          {{ saving ? '保存中…' : isDirty ? '保存并同步' : '已同步' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

const props = defineProps<{
  skillName?: string
  title?: string
}>()

const emit = defineEmits<{
  close: []
  updated: [ok: boolean, message: string]
  toast: [payload: { type: 'success' | 'error'; message: string }]
}>()

interface HealthCheckItem {
  name: string
  ok: boolean
  message: string
}

interface HealthReport {
  ok: boolean
  workspace_dir: string
  skill_dir: string
  config: {
    base_url: string
    api_key: string
    model: string
    output_dir: string
  }
  checks: HealthCheckItem[]
  config_files: string[]
  tips: string[]
}

interface EnvField {
  key: string
  label: string
  value: string
  example: string
  secret: boolean
}

interface EnvConfig {
  skill_name: string
  config_path: string
  example_path: string
  has_config_env: boolean
  has_example_env: boolean
  fields: EnvField[]
}

const skillName = computed(() => props.skillName || 'ecommerce-image-generation')
const title = computed(() => props.title || '图片环境检查')
const shortTitle = computed(() => title.value.replace('环境检查', '').trim() || '图片能力')

const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const report = ref<HealthReport | null>(null)
const envConfig = ref<EnvConfig | null>(null)
const draft = ref<Record<string, string>>({})
const original = ref<Record<string, string>>({})

const firstIssue = computed(() => report.value?.checks.find(x => !x.ok)?.message || '')
const isDirty = computed(() => JSON.stringify(draft.value) !== JSON.stringify(original.value))

async function requestJson(url: string, init?: RequestInit): Promise<{ ok: boolean; status: number; data: any }> {
  const res = await fetch(url, init)
  const raw = await res.text()
  let data: any = null
  if (raw) {
    try {
      data = JSON.parse(raw)
    } catch {
      const brief = raw.length > 180 ? `${raw.slice(0, 180)}...` : raw
      throw new Error(`接口未返回有效 JSON（HTTP ${res.status}）：${brief}`)
    }
  }
  return { ok: res.ok, status: res.status, data }
}

async function loadHealth(): Promise<void> {
  const { ok, status, data } = await requestJson(`/api/skills/${encodeURIComponent(skillName.value)}/health`)
  if (!ok) throw new Error(data?.error || `HTTP ${status}`)
  report.value = data as HealthReport
}

async function loadEnvConfig(): Promise<void> {
  const { ok, status, data } = await requestJson(`/api/skills/${encodeURIComponent(skillName.value)}/env-config`)
  if (!ok) throw new Error(data?.error || `HTTP ${status}`)
  envConfig.value = data as EnvConfig
  const values: Record<string, string> = {}
  for (const field of envConfig.value.fields) values[field.key] = field.value || ''
  draft.value = { ...values }
  original.value = { ...values }
}

async function loadAll(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    await Promise.all([loadHealth(), loadEnvConfig()])
    emit('updated', !!report.value?.ok, firstIssue.value)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

async function saveConfig(): Promise<void> {
  saving.value = true
  error.value = null
  try {
    const { ok, status, data } = await requestJson(`/api/skills/${encodeURIComponent(skillName.value)}/env-config`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ values: draft.value }),
    })
    if (!ok) throw new Error(data?.error || `HTTP ${status}`)
    await loadAll()
    emit('toast', { type: 'success', message: `${shortTitle.value}配置已保存并同步` })
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    error.value = msg
    emit('toast', { type: 'error', message: `${shortTitle.value}配置保存失败：${msg}` })
  } finally {
    saving.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.health-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.health-overview {
  border-radius: 12px;
  padding: 14px 16px;
  border: 1px solid rgba(127,127,127,.16);
}
.health-overview.ok { background: rgba(22,163,74,.08); color: #166534; }
.health-overview.warn { background: rgba(245,158,11,.10); color: #92400e; }
.health-title { font-size: 16px; font-weight: 700; }
.health-subtitle { margin-top: 6px; font-size: 13px; opacity: .92; }

.health-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.health-section {
  border: 1px solid rgba(127,127,127,.14);
  border-radius: 12px;
  padding: 14px 16px;
  background: var(--bg-elevated, rgba(255,255,255,.66));
}

.health-section-title {
  font-size: 13px;
  font-weight: 700;
  margin-bottom: 10px;
}

.health-check-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.health-check-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.health-check-item.ok .health-check-icon { color: #16a34a; }
.health-check-item.warn .health-check-icon { color: #f59e0b; }
.health-check-icon { font-weight: 800; width: 16px; text-align: center; }
.health-check-name { font-size: 12px; font-weight: 700; text-transform: uppercase; opacity: .8; }
.health-check-message { font-size: 13px; line-height: 1.5; white-space: pre-wrap; }

.health-config-path {
  margin-bottom: 12px;
  font-size: 12px;
  color: var(--text-secondary, #777);
  word-break: break-all;
}

.health-form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
}

.health-form-label {
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  opacity: .78;
}

.health-input {
  width: 100%;
  border: 1px solid rgba(127,127,127,.18);
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 13px;
  background: rgba(127,127,127,.06);
  color: inherit;
}

.health-input:focus {
  outline: none;
  border-color: rgba(59,130,246,.45);
  box-shadow: 0 0 0 3px rgba(59,130,246,.10);
}

.health-kv {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}
.health-kv span {
  font-size: 12px;
  font-weight: 700;
  opacity: .75;
  text-transform: uppercase;
}
.health-kv code {
  display: block;
  font-size: 12px;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(127,127,127,.08);
  word-break: break-all;
}

.health-list {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
}

@media (max-width: 920px) {
  .health-grid {
    grid-template-columns: 1fr;
  }
}
</style>
