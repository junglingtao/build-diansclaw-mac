<template>
  <div id="app">
    <div class="main-panel">
      <Sidebar
        :conversations="conversations"
        :active-id="activeId"
        :is-dark="isDark"
        :is-collapsed="sidebarCollapsed"
        @new="onNewConversation"
        @select="selectConversation"
        @delete="deleteConversation"
        @toggle-theme="toggleTheme"
        @toggle-collapse="toggleSidebar"
        @open-file="onOpenFile"
      />

      <div class="chat-wrapper">
        <div class="chat-area">
          <!-- Editor panel - shown when a file is open -->
          <div v-if="openFilePath" class="editor-panel" :style="{ height: editorHeight + 'px' }">
            <div class="editor-panel-header">
              <span class="editor-file-path">{{ openFilePath }}</span>
              <button class="btn-close-editor" @click="closeEditor" title="Close editor">✕</button>
            </div>
            <CodeEditor
              :project-id="activeProjectId || ''"
              :path="openFilePath || ''"
              @saved="onFileSaved"
            />
          </div>

          <!-- Resizer handle -->
          <div
            v-if="openFilePath"
            class="panel-resizer"
            @mousedown="startResize"
            @touchstart="startResize"
          >
            <div class="resizer-line"></div>
          </div>

          <div class="chat-header">
            <span class="ws-dot" :class="activeId ? wsStatus : 'disconnected'"></span>
            <div class="conv-subtitle">
              {{ activeId ? wsStatusLabel : 'No conversation selected' }}
            </div>
            <div style="flex:1"></div>
            <ModelSelector ref="modelSelectorRef" />
            <button
              class="btn-header-icon"
              :class="{ 'btn-header-warn': imageGenHealthChecked && !imageGenHealthOk }"
              title="文生图环境检查"
              @click="showImageGenHealth = true"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M4 20h16"/>
                <path d="M6.5 16.5 12 4l5.5 12.5"/>
                <circle cx="12" cy="16" r="1" fill="currentColor" stroke="none"/>
              </svg>
            </button>
            <button
              class="btn-header-icon"
              :class="{ 'btn-header-warn': img2imgHealthChecked && !img2imgHealthOk }"
              title="图生图环境检查"
              @click="showImg2ImgHealth = true"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <rect x="4" y="5" width="16" height="14" rx="2"/>
                <path d="M8 13l2.5-2.5 2 2 3.5-3.5L19 12"/>
                <circle cx="9" cy="9" r="1" fill="currentColor" stroke="none"/>
              </svg>
            </button>
            <button
              class="btn-header-icon"
              title="Skills"
              @click="showSkills = true"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M12 2l2.09 6.26L20 9l-5 4.87L16.18 21 12 17.77 7.82 21 9 13.87 4 9l5.91-.74z"/>
              </svg>
            </button>
            <button
              class="btn-header-icon"
              title="Configuration"
              @click="showConfig = true"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="3"/>
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
              </svg>
            </button>
          </div>

          <div v-if="imageGenHealthChecked && !imageGenHealthOk" class="imagegen-banner">
            <div>
              <div class="imagegen-banner-title">文生图环境未就绪</div>
              <div class="imagegen-banner-desc">{{ imageGenHealthMessage || '请先检查并完成文生图配置。' }}</div>
            </div>
            <button class="btn-primary btn-sm" @click="showImageGenHealth = true">立即检查</button>
          </div>

          <div v-if="img2imgHealthChecked && !img2imgHealthOk" class="imagegen-banner imageedit-banner">
            <div>
              <div class="imagegen-banner-title">图生图环境未就绪</div>
              <div class="imagegen-banner-desc">{{ img2imgHealthMessage || '请先检查并完成图生图配置。' }}</div>
            </div>
            <button class="btn-primary btn-sm" @click="showImg2ImgHealth = true">立即检查</button>
          </div>

          <div class="messages" ref="messagesEl" :class="{ 'is-empty': !activeId }">
            <div v-if="activeId" class="messages-inner">
              <template v-for="(group, gi) in messageGroups" :key="gi">
                <ActionGroup
                  v-if="group.type === 'actions'"
                  :items="group.items"
                  :is-open="groupOpenState[group.key]"
                  :append-cursor="group.appendCursor"
                  :stream-status="group.streamStatus"
                  @toggle="setGroupOpen(group.key, $event)"
                />
                <SubagentLine
                  v-else-if="group.type === 'subagent_status'"
                  :label="group.label"
                  :event="group.event"
                  :status="group.status"
                  :report="group.report"
                  :task="group.task"
                  :append-cursor="group.appendCursor"
                  :stream-status="group.streamStatus"
                />
                <MessageBubble
                  v-else
                  :role="group.role || 'assistant'"
                  :content="group.content"
                  :media="group.media"
                  :append-cursor="group.appendCursor"
                  :stream-status="group.streamStatus"
                  :time="group.time"
                  @lightbox="openLightbox"
                />
              </template>

              <div v-if="isTyping && !isStreaming" class="msg-row assistant">
                <div class="progress-card">
                  <div class="typing-dots"><span></span><span></span><span></span></div>
                  Thinking…
                </div>
              </div>
            </div>

            <EmptyState v-else @new="newConversation" />
          </div>

          <ChatInput
            v-model="inputText"
            :disabled="isSessionRunning || !activeId"
            :running="isSessionRunning"
            @send="onSend"
            @stop="stopGeneration"
          />
        </div>

        <div v-if="currentSubagents.length" class="subagent-panel" :class="{ collapsed: subagentPanelCollapsed }">
          <div class="subagent-panel-header">
            <button class="btn-collapse" @click="toggleSubagentPanel" :title="subagentPanelCollapsed ? 'Expand subagents' : 'Collapse subagents'">
              <svg class="collapse-icon" :class="{ flipped: subagentPanelCollapsed }" width="16" height="16" viewBox="0 0 16 16" fill="none"><polyline points="6,3 11,8 6,13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
            <template v-if="!subagentPanelCollapsed">
              <span class="subagent-panel-title">Subagents</span>
              <span class="subagent-panel-count">{{ currentSubagents.length }}</span>
            </template>
          </div>
          <div v-if="subagentPanelCollapsed" class="subagent-collapsed-badges">
            <div
              v-for="sub in currentSubagents"
              :key="sub.id"
              class="subagent-collapsed-dot"
              :class="sub.status"
              :title="sub.label"
            ></div>
          </div>
          <div v-else class="subagent-panel-list">
            <SubagentCard
              v-for="sub in currentSubagents"
              :key="sub.id"
              :agent="sub"
              @cancel="stopGeneration"
            />
          </div>
        </div>
      </div>
    </div>

    <Lightbox :src="lightboxSrc" @close="lightboxSrc = null" />
    <ConfigPanel v-if="showConfig" @close="onConfigClose" />
    <SkillsPanel v-if="showSkills" @close="showSkills = false" />
    <ImageGenHealthPanel
      v-if="showImageGenHealth"
      skill-name="ecommerce-image-generation"
      title="文生图环境检查"
      @updated="onImageGenHealthUpdated"
      @toast="showToast"
      @close="showImageGenHealth = false"
    />
    <ImageGenHealthPanel
      v-if="showImg2ImgHealth"
      skill-name="ecommerce-image-to-image"
      title="图生图环境检查"
      @updated="onImg2ImgHealthUpdated"
      @toast="showToast"
      @close="showImg2ImgHealth = false"
    />

    <div v-if="toast.visible" class="app-toast" :class="toast.type">
      {{ toast.message }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from 'vue'
import Sidebar from './components/Sidebar.vue'
import ActionGroup from './components/ActionGroup.vue'
import MessageBubble from './components/MessageBubble.vue'
import SubagentLine from './components/SubagentLine.vue'
import ChatInput from './components/ChatInput.vue'
import EmptyState from './components/EmptyState.vue'
import Lightbox from './components/Lightbox.vue'
import SubagentCard from './components/SubagentCard.vue'
import ConfigPanel from './components/ConfigPanel.vue'
import SkillsPanel from './components/SkillsPanel.vue'
import ImageGenHealthPanel from './components/ImageGenHealthPanel.vue'
import ModelSelector from './components/ModelSelector.vue'
import CodeEditor from './components/CodeEditor.vue'
import { useTheme } from './composables/useTheme'
import { useChat } from './composables/useChat'
import type { AttachmentRef } from './composables/useChat'
import { useProjects } from './composables/useProjects'

const { isDark, toggleTheme } = useTheme()

const SIDEBAR_COLLAPSE_BP = 640
const SUBAGENT_COLLAPSE_BP = 1100

const sidebarCollapsed = ref(window.innerWidth < SIDEBAR_COLLAPSE_BP)
const userCollapsed = ref(false)

const subagentPanelCollapsed = ref(window.innerWidth < SUBAGENT_COLLAPSE_BP)
const userSubagentCollapsed = ref(false)

const showConfig = ref(false)
const showSkills = ref(false)
const showImageGenHealth = ref(false)
const showImg2ImgHealth = ref(false)
const imageGenHealthChecked = ref(false)
const imageGenHealthOk = ref(true)
const imageGenHealthMessage = ref('')
const img2imgHealthChecked = ref(false)
const img2imgHealthOk = ref(true)
const img2imgHealthMessage = ref('')
const toast = ref<{ visible: boolean; type: 'success' | 'error'; message: string }>({
  visible: false,
  type: 'success',
  message: '',
})
const modelSelectorRef = ref<InstanceType<typeof ModelSelector> | null>(null)

// File editor state
const openFilePath = ref<string | null>(null)
const editorHeight = ref(300) // Default editor height in pixels
const isResizing = ref(false)
const MIN_EDITOR_HEIGHT = 150
const MAX_EDITOR_HEIGHT = 600

// Resize handlers
function startResize(e: MouseEvent | TouchEvent): void {
  isResizing.value = true
  const startY = 'touches' in e ? e.touches[0].clientY : e.clientY
  const startHeight = editorHeight.value

  function onMove(moveEvent: MouseEvent | TouchEvent) {
    if (!isResizing.value) return
    const currentY = 'touches' in moveEvent 
      ? (moveEvent as TouchEvent).touches[0].clientY 
      : (moveEvent as MouseEvent).clientY
    const delta = currentY - startY
    const newHeight = Math.max(MIN_EDITOR_HEIGHT, Math.min(MAX_EDITOR_HEIGHT, startHeight + delta))
    editorHeight.value = newHeight
  }

  function onUp() {
    isResizing.value = false
    document.removeEventListener('mousemove', onMove)
    document.removeEventListener('mouseup', onUp)
    document.removeEventListener('touchmove', onMove)
    document.removeEventListener('touchend', onUp)
  }

  document.addEventListener('mousemove', onMove)
  document.addEventListener('mouseup', onUp)
  document.addEventListener('touchmove', onMove)
  document.addEventListener('touchend', onUp)
}

const { byId: projectById } = useProjects()

function onConfigClose() {
  showConfig.value = false
  modelSelectorRef.value?.refresh()
}

function onImageGenHealthUpdated(ok: boolean, message: string): void {
  imageGenHealthChecked.value = true
  imageGenHealthOk.value = ok
  imageGenHealthMessage.value = message
}

function onImg2ImgHealthUpdated(ok: boolean, message: string): void {
  img2imgHealthChecked.value = true
  img2imgHealthOk.value = ok
  img2imgHealthMessage.value = message
}

function showToast(payload: { type: 'success' | 'error'; message: string }): void {
  toast.value = { visible: true, type: payload.type, message: payload.message }
  window.setTimeout(() => {
    if (toast.value.message === payload.message) {
      toast.value.visible = false
    }
  }, 2600)
}

async function loadImageGenHealth(): Promise<void> {
  try {
    const res = await fetch('/api/skills/ecommerce-image-generation/health')
    const data = await res.json()
    onImageGenHealthUpdated(
      !!data.ok,
      data.checks?.find((x: { ok?: boolean; message?: string }) => !x.ok)?.message || data.error || '',
    )
  } catch (err) {
    onImageGenHealthUpdated(false, err instanceof Error ? err.message : String(err))
  }
}

async function loadImg2ImgHealth(): Promise<void> {
  try {
    const res = await fetch('/api/skills/ecommerce-image-to-image/health')
    const data = await res.json()
    onImg2ImgHealthUpdated(
      !!data.ok,
      data.checks?.find((x: { ok?: boolean; message?: string }) => !x.ok)?.message || data.error || '',
    )
  } catch (err) {
    onImg2ImgHealthUpdated(false, err instanceof Error ? err.message : String(err))
  }
}

function toggleSidebar() {
  userCollapsed.value = !userCollapsed.value
  sidebarCollapsed.value = userCollapsed.value
}

function toggleSubagentPanel() {
  const next = !subagentPanelCollapsed.value
  userSubagentCollapsed.value = next
  subagentPanelCollapsed.value = next
}

function handleResize() {
  if (window.innerWidth < SIDEBAR_COLLAPSE_BP) {
    sidebarCollapsed.value = true
  } else {
    sidebarCollapsed.value = userCollapsed.value
  }

  if (window.innerWidth < SUBAGENT_COLLAPSE_BP) {
    subagentPanelCollapsed.value = true
  } else {
    subagentPanelCollapsed.value = userSubagentCollapsed.value
  }
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
  loadImageGenHealth()
  loadImg2ImgHealth()
})
onUnmounted(() => window.removeEventListener('resize', handleResize))

const {
  conversations,
  activeId,
  inputText,
  isTyping,
  isStreaming,
  streamActive,
  wsStatus,
  wsStatusLabel,
  lightboxSrc,
  messagesEl,
  groupOpenState,
  setGroupOpen,
  messageGroups,
  currentSubagents,
  newConversation,
  selectConversation,
  deleteConversation,
  setConversationProject,
  sendMessage,
  sendCommand,
  stopGeneration,
  openLightbox,
  autoResize,
} = useChat()

const isSessionRunning = computed(() => isTyping.value || streamActive.value)

// The project (if any) bound to the active conversation
const activeProjectId = computed(() => {
  const cid = activeId.value
  if (!cid) return null
  const conv = conversations.value.find(c => c.id === cid)
  return conv?.projectId || null
})

function onNewConversation(projectId: string | null = null) {
  newConversation(projectId)
  // Close editor when switching conversations
  closeEditor()
}

function onSend(payload: { media: string[]; attachments: AttachmentRef[] }): void {
  sendMessage(payload.media, payload.attachments)
}

// File editor handlers
function onOpenFile(path: string | null): void {
  openFilePath.value = path
}

function closeEditor(): void {
  openFilePath.value = null
}

function onFileSaved(path: string): void {
  // Optionally show a notification or update UI
  console.log('File saved:', path)
}
</script>

<style scoped>
.imagegen-banner {
  margin: 12px 16px 0;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(245, 158, 11, 0.28);
  background: rgba(245, 158, 11, 0.10);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.imagegen-banner-title {
  font-size: 14px;
  font-weight: 700;
  color: #92400e;
}

.imagegen-banner-desc {
  margin-top: 4px;
  font-size: 12px;
  color: #a16207;
}

.btn-header-warn {
  color: #d97706;
  border-color: rgba(245, 158, 11, 0.25);
  background: rgba(245, 158, 11, 0.08);
}

.btn-sm {
  padding: 6px 10px;
  font-size: 12px;
}

.imageedit-banner {
  border-color: rgba(59, 130, 246, 0.24);
  background: rgba(59, 130, 246, 0.08);
}

.app-toast {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 1200;
  min-width: 220px;
  max-width: 360px;
  padding: 12px 14px;
  border-radius: 12px;
  color: #fff;
  font-size: 13px;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
}

.app-toast.success {
  background: linear-gradient(135deg, #16a34a, #15803d);
}

.app-toast.error {
  background: linear-gradient(135deg, #dc2626, #b91c1c);
}

@media (max-width: 720px) {
  .imagegen-banner {
    flex-direction: column;
    align-items: flex-start;
  }

  .app-toast {
    left: 12px;
    right: 12px;
    bottom: 12px;
    max-width: none;
  }
}
</style>
