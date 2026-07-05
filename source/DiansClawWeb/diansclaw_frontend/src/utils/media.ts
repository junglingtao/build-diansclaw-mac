export type MediaLike = string | { url?: string; name?: string }

export type FileKind = 'image' | 'text' | 'binary'

function rawMediaPath(value: MediaLike): string {
  if (typeof value === 'string') return value
  return value.url || value.name || ''
}

function decodeName(value: string): string {
  if (!value) return ''
  let decoded = value
  for (let i = 0; i < 2; i++) {
    try {
      const next = decodeURIComponent(decoded)
      if (next === decoded) break
      decoded = next
    } catch {
      break
    }
  }
  return decoded
}

// ── Image detection ──────────────────────────────────────────────────

const IMAGE_RE = /\.(png|jpe?g|gif|webp|svg|bmp|ico)$/i

export function isImage(path: MediaLike): boolean {
  return IMAGE_RE.test(fileName(path))
}

// ── Text-previewable detection ───────────────────────────────────────

const TEXT_EXTENSIONS = new Set([
  'txt', 'md', 'markdown', 'json', 'csv', 'tsv', 'log',
  'py', 'js', 'ts', 'jsx', 'tsx', 'vue', 'svelte',
  'html', 'htm', 'css', 'scss', 'less', 'xml', 'svg',
  'yaml', 'yml', 'toml', 'ini', 'cfg', 'conf', 'env',
  'sh', 'bash', 'zsh', 'bat', 'cmd', 'ps1',
  'sql', 'graphql', 'proto',
  'java', 'c', 'cpp', 'cc', 'cxx', 'h', 'hpp', 'rs', 'go', 'rb', 'php',
  'r', 'm', 'swift', 'kt', 'scala', 'clj', 'ex', 'exs',
  'dockerfile', 'makefile', 'cmake',
])

export function isTextFile(path: MediaLike): boolean {
  const name = fileName(path)
  const ext = name.split('.').pop()?.toLowerCase() || ''
  return TEXT_EXTENSIONS.has(ext)
}

// ── File kind ────────────────────────────────────────────────────────

export function fileKind(path: MediaLike): FileKind {
  if (isImage(path)) return 'image'
  if (isTextFile(path)) return 'text'
  return 'binary'
}

// ── URL helpers ──────────────────────────────────────────────────────

export function mediaUrl(path: MediaLike): string {
  const raw = rawMediaPath(path)
  if (raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('data:'))
    return raw
  if (raw.startsWith('/')) return raw
  return '/' + raw
}

export function fileName(path: MediaLike): string {
  const raw = rawMediaPath(path)
  try {
    const u = new URL(raw, location.origin)
    const n = u.searchParams.get('name')
    if (n) return decodeName(n)
    return decodeName(u.pathname.split('/').pop() || raw)
  } catch {
    return decodeName(raw.split('/').pop() || raw)
  }
}
