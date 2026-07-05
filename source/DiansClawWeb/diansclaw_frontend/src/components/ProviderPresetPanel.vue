<template>
  <div class="preset-panel">
    <!-- Preset tabs -->
    <div class="preset-tabs">
      <button
        v-for="name in presetNames"
        :key="name"
        class="preset-tab"
        :class="{ active: name === activePreset }"
        @click="activate(name)"
        :title="`Activate ${name}`"
      >
        <span class="preset-tab-name">{{ name }}</span>
        <span
          v-if="presetNames.length > 1"
          class="preset-tab-close"
          @click.stop="removePreset(name)"
          title="Delete preset"
        >✕</span>
      </button>
      <button class="preset-tab preset-tab-add" @click="addPreset" title="Add new preset">
        ＋
      </button>
    </div>

    <div v-if="!activePreset" class="preset-empty">
      No presets yet. Click ＋ to create one.
    </div>

    <div v-else class="preset-body">
      <!-- Active badge -->
      <div class="preset-status">
        <span class="preset-badge active">Active</span>
        <span class="preset-hint">Editing preset “{{ activePreset }}”</span>
      </div>

      <!-- Name (rename) -->
      <label class="config-field">
        <span class="config-label">Preset Name</span>
        <input
          class="config-input"
          :value="activePreset"
          spellcheck="false"
          @change="renamePreset(($event.target as HTMLInputElement).value)"
        />
      </label>

      <!-- API Base -->
      <label class="config-field">
        <span class="config-label">API Base URL</span>
        <input
          class="config-input"
          type="text"
          :value="currentPreset?.api_base ?? currentPreset?.apiBase ?? ''"
          spellcheck="false"
          placeholder="https://api.example.com/v1"
          @input="updateField('api_base', ($event.target as HTMLInputElement).value)"
        />
      </label>

      <!-- API Key -->
      <label class="config-field">
        <span class="config-label">API Key</span>
        <input
          class="config-input"
          type="password"
          :value="currentPreset?.api_key ?? currentPreset?.apiKey ?? ''"
          spellcheck="false"
          @input="updateField('api_key', ($event.target as HTMLInputElement).value)"
        />
      </label>

      <!-- Extra Headers -->
      <div class="config-field">
        <div class="preset-subheader">
          <span class="config-label">Extra Headers</span>
          <button type="button" class="btn-secondary btn-mini" @click="addHeader">＋ Add</button>
        </div>
        <div v-if="headerEntries.length === 0" class="config-empty">No extra headers.</div>
        <div v-else class="preset-kv-list">
          <div v-for="(entry, i) in headerEntries" :key="i" class="preset-kv-row">
            <input
              class="config-input preset-kv-key"
              placeholder="Header name"
              :value="entry.key"
              @input="updateHeaderKey(i, ($event.target as HTMLInputElement).value)"
            />
            <input
              class="config-input preset-kv-val"
              placeholder="Value"
              :value="entry.value"
              @input="updateHeaderValue(i, ($event.target as HTMLInputElement).value)"
            />
            <button type="button" class="btn-icon" title="Remove" @click="removeHeader(i)">✕</button>
          </div>
        </div>
      </div>

      <!-- Recommended Models -->
      <div class="config-field">
        <div class="preset-subheader">
          <span class="config-label">Recommended Models</span>
          <button type="button" class="btn-secondary btn-mini" @click="addModel">＋ Add</button>
        </div>
        <div v-if="modelList.length === 0" class="config-empty">No recommended models.</div>
        <div v-else class="preset-array-list">
          <div v-for="(m, i) in modelList" :key="i" class="preset-array-row">
            <input
              class="config-input"
              placeholder="model-id"
              :value="m"
              @input="updateModel(i, ($event.target as HTMLInputElement).value)"
            />
            <button type="button" class="btn-icon" title="Remove" @click="removeModel(i)">✕</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

type Json = string | number | boolean | null | Json[] | { [k: string]: Json }

interface PresetShape {
  api_key?: string
  apiKey?: string
  api_base?: string | null
  apiBase?: string | null
  extra_headers?: Record<string, string> | null
  extraHeaders?: Record<string, string> | null
  recommended_models?: string[]
  recommendedModels?: string[]
}

interface ProvidersShape {
  openai?: PresetShape
  presets?: Record<string, PresetShape>
  active_preset?: string
  activePreset?: string
}

const props = defineProps<{
  value: Json
}>()

const emit = defineEmits<{
  update: [path: string, value: Json]
}>()

const providers = computed<ProvidersShape>(() => {
  const v = props.value
  if (v && typeof v === 'object' && !Array.isArray(v)) return v as ProvidersShape
  return {}
})

const presets = computed<Record<string, PresetShape>>(() => {
  return providers.value.presets ?? {}
})

const presetNames = computed<string[]>(() => Object.keys(presets.value))

const activePreset = computed<string>(() => {
  return providers.value.active_preset ?? providers.value.activePreset ?? ''
})

const currentPreset = computed<PresetShape | null>(() => {
  const name = activePreset.value
  if (!name) return null
  return presets.value[name] ?? null
})

const headerEntries = computed<{ key: string; value: string }[]>(() => {
  const p = currentPreset.value
  const headers = p?.extra_headers ?? p?.extraHeaders ?? {}
  return Object.entries(headers).map(([key, value]) => ({ key, value: String(value ?? '') }))
})

const modelList = computed<string[]>(() => {
  const p = currentPreset.value
  return (p?.recommended_models ?? p?.recommendedModels ?? []) as string[]
})

function emitProviders(next: ProvidersShape) {
  emit('update', 'providers', next as Json)
}

function setPresetField(name: string, field: keyof PresetShape, value: any) {
  const prov = { ...providers.value }
  const pres = { ...(prov.presets ?? {}) }
  const preset = { ...(pres[name] ?? {}) }
  preset[field] = value
  pres[name] = preset
  prov.presets = pres
  emitProviders(prov)
}

function updateField(field: keyof PresetShape, value: string) {
  const name = activePreset.value
  if (!name) return
  setPresetField(name, field, value)
}

// ── Preset lifecycle ──
function addPreset() {
  const prov = { ...providers.value }
  const pres = { ...(prov.presets ?? {}) }
  let base = 'new-preset'
  let i = 1
  while (pres[base]) {
    base = `new-preset-${i++}`
  }
  pres[base] = {
    api_key: '',
    api_base: '',
    extra_headers: {},
    recommended_models: [],
  }
  prov.presets = pres
  prov.active_preset = base
  emitProviders(prov)
}

function removePreset(name: string) {
  const prov = { ...providers.value }
  const pres = { ...(prov.presets ?? {}) }
  delete pres[name]
  prov.presets = pres
  const remaining = Object.keys(pres)
  if (prov.active_preset === name) {
    prov.active_preset = remaining[0] ?? ''
  }
  emitProviders(prov)
}

function renamePreset(newName: string) {
  const trimmed = newName.trim()
  const oldName = activePreset.value
  if (!trimmed || trimmed === oldName) return
  const prov = { ...providers.value }
  const pres = { ...(prov.presets ?? {}) }
  if (pres[trimmed]) return // name collision
  pres[trimmed] = pres[oldName]
  delete pres[oldName]
  prov.presets = pres
  prov.active_preset = trimmed
  emitProviders(prov)
}

function activate(name: string) {
  if (name === activePreset.value) return
  const prov = { ...providers.value }
  prov.active_preset = name
  emitProviders(prov)
}

// ── Headers ──
function addHeader() {
  const name = activePreset.value
  if (!name) return
  const p = { ...(currentPreset.value ?? {}) }
  const headers = { ...(p.extra_headers ?? p.extraHeaders ?? {}) }
  let k = 'X-Custom-Header'
  let i = 1
  while (k in headers) k = `X-Custom-Header-${i++}`
  headers[k] = ''
  p.extra_headers = headers
  setPresetField(name, 'extra_headers', headers)
}

function updateHeaderKey(idx: number, newKey: string) {
  const name = activePreset.value
  if (!name) return
  const entries = headerEntries.value
  const old = entries[idx]
  if (!old || newKey === old.key) return
  const p = { ...(currentPreset.value ?? {}) }
  const headers: Record<string, string> = {}
  for (const e of entries) {
    if (e === old) headers[newKey] = e.value
    else headers[e.key] = e.value
  }
  p.extra_headers = headers
  setPresetField(name, 'extra_headers', headers)
}

function updateHeaderValue(idx: number, val: string) {
  const name = activePreset.value
  if (!name) return
  const entries = headerEntries.value
  const old = entries[idx]
  if (!old) return
  const p = { ...(currentPreset.value ?? {}) }
  const headers: Record<string, string> = {}
  for (const e of entries) {
    headers[e.key] = e === old ? val : e.value
  }
  p.extra_headers = headers
  setPresetField(name, 'extra_headers', headers)
}

function removeHeader(idx: number) {
  const name = activePreset.value
  if (!name) return
  const entries = headerEntries.value
  const p = { ...(currentPreset.value ?? {}) }
  const headers: Record<string, string> = {}
  for (let i = 0; i < entries.length; i++) {
    if (i !== idx) headers[entries[i].key] = entries[i].value
  }
  p.extra_headers = headers
  setPresetField(name, 'extra_headers', headers)
}

// ── Models ──
function addModel() {
  const name = activePreset.value
  if (!name) return
  const list = [...modelList.value, '']
  setPresetField(name, 'recommended_models', list)
}

function updateModel(idx: number, val: string) {
  const name = activePreset.value
  if (!name) return
  const list = modelList.value.slice()
  list[idx] = val
  setPresetField(name, 'recommended_models', list)
}

function removeModel(idx: number) {
  const name = activePreset.value
  if (!name) return
  const list = modelList.value.slice()
  list.splice(idx, 1)
  setPresetField(name, 'recommended_models', list)
}
</script>

<style scoped>
.preset-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.preset-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  border-bottom: 1px solid var(--border, #2a2a3a);
  padding-bottom: 6px;
}

.preset-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 6px 6px 0 0;
  border: 1px solid transparent;
  border-bottom: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 13px;
  cursor: pointer;
  transition: background .15s, color .15s;
}

.preset-tab:hover {
  background: var(--surface2);
  color: var(--text);
}

.preset-tab.active {
  background: var(--surface);
  border-color: var(--border);
  color: var(--text);
  font-weight: 600;
}

.preset-tab-add {
  font-weight: 700;
  color: var(--accent);
}

.preset-tab-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 4px;
  font-size: 11px;
  opacity: 0.6;
  transition: opacity .15s, background .15s;
}

.preset-tab-close:hover {
  opacity: 1;
  background: rgba(224, 92, 92, 0.12);
  color: var(--danger);
}

.preset-empty {
  padding: 24px;
  text-align: center;
  color: var(--text-muted);
  font-size: 14px;
}

.preset-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 4px 2px;
}

.preset-status {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 4px;
}

.preset-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.4px;
}

.preset-badge.active {
  background: var(--accent-dim);
  color: var(--accent);
}

.preset-hint {
  color: var(--text-muted);
  font-size: 13px;
}

.preset-subheader {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.preset-kv-list,
.preset-array-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.preset-kv-row,
.preset-array-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.preset-kv-key {
  flex: 1 1 40%;
  min-width: 0;
}

.preset-kv-val {
  flex: 1 1 60%;
  min-width: 0;
}

.preset-array-row .config-input {
  flex: 1 1 auto;
  min-width: 0;
}
</style>
