<template>
  <Teleport to="body">
    <div class="folder-browser-overlay" @click.self="onCancel">
      <div class="folder-browser-dialog">
        <!-- Header -->
        <div class="fb-header">
          <span class="fb-title">选择文件夹</span>
          <button class="fb-close" @click="onCancel">&times;</button>
        </div>

        <!-- Current Path Display -->
        <div class="fb-path-display">
          <span class="fb-path-label">当前路径:</span>
          <span class="fb-path-value">{{ currentPath || '此电脑' }}</span>
        </div>

        <!-- Directory List -->
        <div class="fb-list">
          <!-- Up button -->
          <div
            v-if="currentPath"
            class="fb-item fb-item-up"
            @click="goUp"
          >
            <span class="fb-icon">↩</span>
            <span class="fb-name">返回上级</span>
          </div>

          <!-- Drive entries (when at root) -->
          <template v-if="!currentPath">
            <div
              v-for="drive in entries"
              :key="drive.name"
              class="fb-item fb-item-drive"
              @dblclick="enterDrive(drive.name)"
            >
              <span class="fb-icon">💿</span>
              <span class="fb-name">{{ drive.name }}</span>
            </div>
          </template>

          <!-- Directory entries -->
          <template v-else>
            <div
              v-for="entry in dirEntries"
              :key="entry.name"
              class="fb-item fb-item-dir"
              @dblclick="enterDir(entry.name)"
              @click="selectEntry(entry.name)"
              :class="{ selected: selectedEntry === entry.name }"
            >
              <span class="fb-icon">📁</span>
              <span class="fb-name">{{ entry.name }}</span>
            </div>
          </template>

          <!-- Empty state -->
          <div v-if="!loading && entries.length === 0" class="fb-empty">
            此文件夹为空
          </div>

          <!-- Loading -->
          <div v-if="loading" class="fb-empty">加载中...</div>

          <!-- Error -->
          <div v-if="error" class="fb-error">{{ error }}</div>
        </div>

        <!-- Footer -->
        <div class="fb-footer">
          <span class="fb-selected">{{ selectedPathDisplay }}</span>
          <div class="fb-actions">
            <button class="fb-btn fb-btn-cancel" @click="onCancel">取消</button>
            <button
              class="fb-btn fb-btn-confirm"
              :disabled="!canConfirm"
              @click="onConfirm"
            >
              选择此文件夹
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'

interface BrowseEntry {
  name: string
  type: 'dir' | 'file'
  size: number | null
}

const emit = defineEmits<{
  confirm: [path: string]
  cancel: []
}>()

const currentPath = ref('')
const entries = ref<BrowseEntry[]>([])
const loading = ref(false)
const error = ref('')
const selectedEntry = ref<string | null>(null)

// ── Computed ──────────────────────────────────────────────────────
const dirEntries = computed(() =>
  entries.value.filter(e => e.type === 'dir')
)

const selectedPathDisplay = computed(() => {
  if (selectedEntry.value && currentPath.value) {
    return `${currentPath.value}\\${selectedEntry.value}`
  }
  return currentPath.value || '未选择'
})

const canConfirm = computed(() => {
  return currentPath.value !== ''
})

// ── API ───────────────────────────────────────────────────────────
async function fetchEntries(path: string): Promise<void> {
  loading.value = true
  error.value = ''
  selectedEntry.value = null

  try {
    const params = new URLSearchParams()
    if (path) params.set('path', path)

    const res = await fetch(`/api/browse?${params.toString()}`)
    const raw = await res.text()
    let data: any = {}

    try {
      data = raw ? JSON.parse(raw) : {}
    } catch {
      if (res.status === 404) {
        throw new Error('目录浏览接口未加载，请重启 DiansClaw 后端服务后再试')
      }
      throw new Error(raw || `HTTP ${res.status}`)
    }

    if (!res.ok) {
      throw new Error(data.error || `HTTP ${res.status}`)
    }

    currentPath.value = data.path || ''
    entries.value = data.entries || []
  } catch (e: any) {
    error.value = e.message || '目录读取失败'
    entries.value = []
  } finally {
    loading.value = false
  }
}

// ── Navigation ────────────────────────────────────────────────────
function goUp(): void {
  if (!currentPath.value) return

  // Windows: C:\Users\Name -> C:\
  // Windows: C:\ -> (root)
  const match = currentPath.value.match(/^([A-Z]:)\\(.+)$/i)
  if (match) {
    const [, drive, rest] = match
    const parent = rest.includes('\\') ? rest.substring(0, rest.lastIndexOf('\\')) : ''
    if (parent) {
      fetchEntries(`${drive}\\${parent}`)
    } else {
      fetchEntries('') // Go to root (drives)
    }
  } else {
    // Unix style or other
    const parent = currentPath.value.substring(0, currentPath.value.lastIndexOf('/'))
    fetchEntries(parent || '/')
  }
}

function enterDrive(driveName: string): void {
  // driveName is like "C:\"
  fetchEntries(driveName)
}

function enterDir(dirName: string): void {
  const separator = currentPath.value.includes('\\') ? '\\' : '/'
  const newPath = currentPath.value
    ? `${currentPath.value}${separator}${dirName}`
    : dirName
  fetchEntries(newPath)
}

function selectEntry(name: string): void {
  selectedEntry.value = name
}

// ── Actions ───────────────────────────────────────────────────────
function onConfirm(): void {
  if (currentPath.value) {
    emit('confirm', currentPath.value)
  }
}

function onCancel(): void {
  emit('cancel')
}

// ── Lifecycle ─────────────────────────────────────────────────────
onMounted(() => {
  fetchEntries('')
})
</script>

<style scoped>
.folder-browser-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10000;
}

.folder-browser-dialog {
  background: var(--surface, #1c1c1c);
  border: 1px solid var(--border, #2e2e2e);
  border-radius: 8px;
  width: 500px;
  max-width: 90vw;
  max-height: 70vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
}

.fb-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border, #2e2e2e);
}

.fb-title {
  font-weight: 600;
  font-size: 15px;
  color: var(--text, #e8e8e8);
}

.fb-close {
  background: none;
  border: none;
  color: var(--text-muted, #686868);
  font-size: 22px;
  cursor: pointer;
  padding: 0 4px;
  line-height: 1;
}

.fb-close:hover {
  color: var(--text, #e8e8e8);
}

.fb-path-display {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--border, #2e2e2e);
  background: var(--bg, #0d0d0d);
}

.fb-path-label {
  font-size: 12px;
  color: var(--text-muted, #686868);
  white-space: nowrap;
}

.fb-path-value {
  font-size: 13px;
  color: var(--text, #e8e8e8);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fb-list {
  flex: 1;
  overflow-y: auto;
  padding: 4px 0;
  min-height: 200px;
  max-height: 350px;
}

.fb-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 16px;
  cursor: pointer;
  font-size: 13px;
  color: var(--text, #e8e8e8);
  user-select: none;
  transition: background 0.1s;
}

.fb-item:hover {
  background: var(--surface2, #242424);
}

.fb-item.selected {
  background: var(--accent-dim, #1e1218);
}

.fb-item-up {
  color: var(--text-muted, #686868);
}

.fb-item-up .fb-icon {
  font-size: 12px;
}

.fb-item-drive .fb-icon,
.fb-item-dir .fb-icon {
  font-size: 16px;
}

.fb-icon {
  width: 24px;
  text-align: center;
  flex-shrink: 0;
}

.fb-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fb-empty,
.fb-error {
  padding: 30px 16px;
  text-align: center;
  font-size: 13px;
}

.fb-empty {
  color: var(--text-muted, #686868);
}

.fb-error {
  color: var(--danger, #e05c5c);
}

.fb-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-top: 1px solid var(--border, #2e2e2e);
  gap: 12px;
}

.fb-selected {
  font-size: 12px;
  color: var(--text-muted, #686868);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.fb-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.fb-btn {
  padding: 6px 16px;
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  border: 1px solid var(--border, #2e2e2e);
  transition: background 0.15s;
}

.fb-btn-cancel {
  background: var(--surface2, #242424);
  color: var(--text, #e8e8e8);
}

.fb-btn-cancel:hover {
  background: var(--border, #2e2e2e);
}

.fb-btn-confirm {
  background: var(--accent, #c07090);
  color: #fff;
  border-color: var(--accent, #c07090);
}

.fb-btn-confirm:hover:not(:disabled) {
  opacity: 0.85;
}

.fb-btn-confirm:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
</style>
