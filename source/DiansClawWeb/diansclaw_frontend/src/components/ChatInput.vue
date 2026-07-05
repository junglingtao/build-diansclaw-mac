<template>
  <div class="input-area">
    <div class="input-inner">
      <!-- Attachment preview strip -->
      <div v-if="attachments.length" class="attach-preview">
        <div
          v-for="f in attachments"
          :key="f.id"
          class="attach-item"
          :class="{ 'is-image': f.kind === 'image', 'is-uploading': f.status === 'uploading' }"
        >
          <img v-if="f.kind === 'image' && f.previewUrl" :src="f.previewUrl" class="attach-thumb" />
          <span v-else class="attach-file-icon">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
            </svg>
          </span>
          <span class="attach-name">{{ f.name }}</span>
          <span v-if="f.status === 'uploading'" class="attach-spinner"></span>
          <button v-else class="attach-remove" @click="removeFile(f.id)" title="Remove">
            <svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
              <line x1="1" y1="1" x2="9" y2="9"/><line x1="9" y1="1" x2="1" y2="9"/>
            </svg>
          </button>
        </div>
      </div>

      <div
        class="input-row"
        :class="{ 'is-drag-over': isDragOver }"
        @dragover.prevent="onDragOver"
        @dragleave.prevent="onDragLeave"
        @drop.prevent="onDrop"
      >
        <!-- Hidden file input -->
        <input
          ref="fileInputRef"
          type="file"
          multiple
          class="file-input-hidden"
          @change="onFileChange"
        />
        <!-- Attach button -->
        <button
          class="btn-attach"
          :disabled="disabled"
          title="Attach file"
          @click="fileInputRef?.click()"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>
          </svg>
        </button>

        <textarea
          ref="inputRef"
          class="input-box"
          v-model="model"
          placeholder="Message the agent…"
          rows="1"
          :disabled="disabled"
          @keydown.enter.exact.prevent="send"
          @paste="onPaste"
          @input="autoResize"
        />
        <button
          class="btn-send"
          :class="{ 'is-stop': running }"
          :disabled="running ? false : ((!model.trim() && !readyFiles.length) || disabled || isUploading)"
          :title="running ? 'Stop generation' : 'Send (Enter)'"
          @click="running ? stop() : send()"
        >
          <svg v-if="running" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><rect x="4" y="4" width="8" height="8" rx="1.5"/></svg>
          <svg v-else width="20" height="20" viewBox="0 0 20 20" fill="currentColor"><path d="M9 16V6.414L5.707 9.707a1 1 0 1 1-1.414-1.414l5-5 .076-.068a1 1 0 0 1 1.338.068l5 5 .068.076a1 1 0 0 1-1.406 1.406l-.076-.068L11 6.414V16a1 1 0 1 1-2 0"/></svg>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, nextTick } from 'vue'
import type { AttachmentRef } from '../composables/useChat'

interface UploadedFileRef {
  token: string
  url: string
  name: string
  mime?: string
  size?: number
  kind?: string
}

type AttachmentKind = 'image' | 'text' | 'audio' | 'video' | 'file'
type AttachmentStatus = 'uploading' | 'uploaded'

type LocalAttachmentRef = Omit<AttachmentRef, 'url'> & {
  url?: string
  id: number
  kind: AttachmentKind
  status: AttachmentStatus
  previewUrl: string
  upload?: UploadedFileRef
}

const props = withDefaults(defineProps<{
  modelValue?: string
  disabled?: boolean
  running?: boolean
}>(), {
  modelValue: '',
  disabled: false,
  running: false,
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
  send: [payload: { media: string[]; attachments: AttachmentRef[] }]
  stop: []
}>()

const model = ref(props.modelValue)
const inputRef = ref<HTMLTextAreaElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const attachments = ref<LocalAttachmentRef[]>([])
const isDragOver = ref(false)
let _nextId = 0
let _dragDepth = 0

const IMAGE_EXT_RE = /\.(png|jpe?g|gif|webp|svg|bmp|ico)$/i
const TEXT_EXT_RE = /\.(csv|txt|tsv|json|md|log)$/i

function getAttachmentKind(file: File, name: string): AttachmentKind {
  if ((file.type && file.type.startsWith('image/')) || IMAGE_EXT_RE.test(name)) return 'image'
  if ((file.type && file.type.startsWith('text/')) || TEXT_EXT_RE.test(name)) return 'text'
  if (file.type && file.type.startsWith('audio/')) return 'audio'
  if (file.type && file.type.startsWith('video/')) return 'video'
  return 'file'
}

const isUploading = computed(() => attachments.value.some(f => f.status === 'uploading'))
const readyFiles = computed(() => attachments.value.filter(f => f.status === 'uploaded' && f.upload?.url))

watch(() => props.modelValue, v => { model.value = v ?? '' })
watch(model, v => emit('update:modelValue', v))
watch(() => props.modelValue, v => { if (!v) resetHeight() }, { flush: 'sync' })

function send(): void {
  if ((!model.value.trim() && !readyFiles.value.length) || props.disabled || isUploading.value) return
  const media = readyFiles.value.map(f => f.upload?.url).filter((v): v is string => !!v)
  const uploadedAttachments: AttachmentRef[] = readyFiles.value.map(f => ({
    token: f.upload?.token,
    url: f.upload?.url || '',
    name: f.upload?.name || f.name,
    mime: f.upload?.mime,
    size: f.upload?.size,
    kind: f.upload?.kind || f.kind,
  })).filter(f => !!f.url)
  emit('send', { media, attachments: uploadedAttachments })
  // Clean up blob URLs
  for (const f of attachments.value) {
    if (f.previewUrl.startsWith('blob:')) URL.revokeObjectURL(f.previewUrl)
  }
  attachments.value = []
  if (fileInputRef.value) fileInputRef.value.value = ''
}

function stop(): void {
  emit('stop')
}

function removeFile(id: number): void {
  const idx = attachments.value.findIndex(f => f.id === id)
  if (idx === -1) return
  const f = attachments.value[idx]
  if (f.previewUrl.startsWith('blob:')) URL.revokeObjectURL(f.previewUrl)
  attachments.value.splice(idx, 1)
}

/**
 * Add a File to the pending list and kick off upload.
 * Shared by file picker, paste, and drag-and-drop.
 */
function addFile(file: File): void {
  if (props.disabled) return
  // Pasted screenshots often arrive with a generic name like "image.png" — give them
  // a unique, human-friendly name so multiple pastes don't visually collide.
  const fallbackExt = (file.type.split('/')[1] || 'png').replace(/[^a-z0-9]/gi, '')
  const name =
    file.name && file.name !== 'image.png'
      ? file.name
      : `pasted-${Date.now()}.${fallbackExt}`
  const id = _nextId++
  const kind = getAttachmentKind(file, name)
  const previewUrl = kind === 'image' ? URL.createObjectURL(file) : ''
  attachments.value.push({
    id,
    name,
    kind,
    previewUrl,
    status: 'uploading',
  })
  uploadFile(file, id)
}

/** Collect File objects from a DataTransfer / ClipboardData payload. */
function extractFiles(dt: DataTransfer | null): File[] {
  if (!dt) return []
  const out: File[] = []
  if (dt.files && dt.files.length) {
    for (const f of Array.from(dt.files)) out.push(f)
  } else if (dt.items && dt.items.length) {
    // Some browsers expose pasted images only via items[].getAsFile()
    for (const it of Array.from(dt.items)) {
      if (it.kind === 'file') {
        const f = it.getAsFile()
        if (f) out.push(f)
      }
    }
  }
  return out
}

function onFileChange(e: Event): void {
  const input = e.target as HTMLInputElement
  if (!input.files?.length) return
  for (const file of Array.from(input.files)) addFile(file)
  // Reset so the same file can be picked again
  input.value = ''
}

async function uploadFile(file: File, id: number): Promise<void> {
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch('/api/upload', { method: 'POST', body: fd })
    const data = await res.json() as { urls?: string[]; files?: UploadedFileRef[] }
    const uploaded = data.files?.[0]
      ?? (data.urls?.[0] ? { token: '', url: data.urls[0], name: file.name } : undefined)

    const idx = attachments.value.findIndex(f => f.id === id)
    if (idx === -1) return

    if (uploaded?.url) {
      attachments.value[idx] = {
        ...attachments.value[idx],
        status: 'uploaded',
        kind: (uploaded.kind as AttachmentKind | undefined) ?? attachments.value[idx].kind,
        upload: uploaded,
      }
    } else {
      // Upload succeeded but no URL returned — remove
      const f = attachments.value[idx]
      if (f.previewUrl.startsWith('blob:')) URL.revokeObjectURL(f.previewUrl)
      attachments.value.splice(idx, 1)
    }
  } catch {
    const idx = attachments.value.findIndex(f => f.id === id)
    if (idx !== -1) {
      const f = attachments.value[idx]
      if (f.previewUrl.startsWith('blob:')) URL.revokeObjectURL(f.previewUrl)
      attachments.value.splice(idx, 1)
    }
  }
}

function autoResize(e: Event): void {
  const el = e.target as HTMLTextAreaElement
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 200) + 'px'
}

function onPaste(e: ClipboardEvent): void {
  const cd = e.clipboardData
  if (!cd) return

  // 1) Image / file paste (e.g. Win+Shift+S screenshot, copied image from browser
  //    or file manager). Take priority over text — screenshot tools usually don't
  //    carry meaningful text/plain alongside the image.
  const files = extractFiles(cd)
  if (files.length) {
    e.preventDefault()
    for (const file of files) addFile(file)
    return
  }

  // 2) Plain-text paste. Force text/plain so newlines are preserved (browsers
  //    sometimes prefer text/html and collapse line breaks).
  const text = cd.getData('text/plain')
  if (text == null) return
  e.preventDefault()

  const el = e.target as HTMLTextAreaElement
  const start = el.selectionStart ?? model.value.length
  const end = el.selectionEnd ?? model.value.length
  const before = model.value.slice(0, start)
  const after = model.value.slice(end)
  const normalized = text.replace(/\r\n?/g, '\n')
  model.value = before + normalized + after

  const caret = start + normalized.length
  nextTick(() => {
    if (inputRef.value) {
      inputRef.value.setSelectionRange(caret, caret)
      inputRef.value.style.height = 'auto'
      inputRef.value.style.height = Math.min(inputRef.value.scrollHeight, 200) + 'px'
    }
  })
}

function onDragOver(e: DragEvent): void {
  if (props.disabled) return
  const types = e.dataTransfer?.types
  // Only react when files are actually being dragged in.
  if (!types || !Array.from(types).includes('Files')) return
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
  if (!isDragOver.value) _dragDepth = 0
  _dragDepth++
  isDragOver.value = true
}

function onDragLeave(_e: DragEvent): void {
  _dragDepth = Math.max(0, _dragDepth - 1)
  if (_dragDepth === 0) isDragOver.value = false
}

function onDrop(e: DragEvent): void {
  _dragDepth = 0
  isDragOver.value = false
  if (props.disabled) return
  const files = extractFiles(e.dataTransfer)
  if (!files.length) return
  for (const file of files) addFile(file)
}

function resetHeight(): void {
  if (inputRef.value) inputRef.value.style.height = 'auto'
}

defineExpose({ resetHeight })
</script>
