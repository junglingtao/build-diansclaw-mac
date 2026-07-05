import { ref, onMounted } from 'vue'

export function useTheme() {
  const isDark = ref((localStorage.getItem('diansclaw-theme') ?? localStorage.getItem('dianschat-theme') ?? localStorage.getItem('diansclaw-theme')) !== 'light')

  function applyTheme(): void {
    document.documentElement.classList.toggle('light', !isDark.value)
  }

  function toggleTheme(): void {
    isDark.value = !isDark.value
    localStorage.setItem('diansclaw-theme', isDark.value ? 'dark' : 'light')
    applyTheme()
  }

  onMounted(applyTheme)
  return { isDark, toggleTheme }
}
