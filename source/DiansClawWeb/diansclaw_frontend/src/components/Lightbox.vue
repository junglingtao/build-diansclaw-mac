<template>
  <Teleport to="body">
    <div v-if="src" class="lightbox" @click.self="$emit('close')">
      <div class="lightbox-inner">
        <img :src="src" alt="" @click.stop />
        <button class="lightbox-close" @click="$emit('close')" title="关闭">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ src?: string | null }>(), { src: null })
defineEmits<{ close: [] }>()
</script>
