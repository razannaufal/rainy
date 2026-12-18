<template>
  <div
    class="fixed inset-0 z-50 flex flex-col bg-[rgba(15,23,42,0.28)] px-3 pt-10 pb-6 backdrop-blur-[2px]"
    role="dialog"
    aria-modal="true"
    aria-label="Command Palette Rainy"
    @click.self="$emit('close')"
  >
    <div
      class="r-surface r-view-enter flex max-h-full w-full flex-col overflow-hidden shadow-[0_14px_34px_rgba(15,23,42,0.18)]"
    >
      <!-- Search Input Bar -->
      <div class="flex items-center gap-2 border-b border-[var(--r-line)] bg-white px-3 py-2.5">
        <Search class="h-4 w-4 shrink-0 text-[var(--r-accent)]" :stroke-width="2" aria-hidden="true" />
        <input
          ref="inputRef"
          v-model="query"
          type="text"
          autocomplete="off"
          placeholder="Hitung, konversi (150 usd to idr), buka app, atau /aksi..."
          aria-label="Cari perintah, kalkulator, konverter, atau aplikasi Windows"
          class="flex-1 bg-transparent text-[13px] font-medium text-[var(--r-ink)] placeholder:text-[var(--r-subtle)] focus:outline-none"
          @keydown="onInputKeyDown"
        />
        <button
          v-if="query"
          type="button"
          @click="query = ''"
          class="r-icon-btn !h-6 !w-6 shrink-0"
          aria-label="Bersihkan kata kunci"
          title="Bersihkan"
        >
          <X class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
        </button>
        <kbd class="r-kbd shrink-0">Esc</kbd>
      </div>

      <!-- Feedback Toast Banner -->
      <div
        v-if="feedbackMsg"
        class="flex items-center justify-between border-b border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3.5 py-1.5 text-[11.5px] font-semibold text-[var(--r-accent-ink)]"
      >
        <span class="truncate">{{ feedbackMsg }}</span>
      </div>

      <!-- Results Viewport -->
      <div class="rainy-scroll flex-1 overflow-y-auto px-2 py-2 space-y-2.5">
        <!-- 1. Instant Calculation / Conversion Hero Card -->
        <button
          v-if="instantResult"
          type="button"
          @click="activateFlatIndex(0)"
          @mouseenter="selectedIndex = 0"
          class="w-full rounded-[11px] border px-3.5 py-3 text-left transition-colors"
          :class="
            selectedIndex === 0
              ? 'border-[var(--r-accent)] bg-[var(--r-surface-sky)]'
              : 'border-[var(--r-line-sky)] bg-[var(--r-surface-sky)]/75 hover:bg-[var(--r-surface-sky)]'
          "
        >
          <div class="flex items-center justify-between gap-2">
            <span class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-[var(--r-accent-ink)]">
              <Calculator class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
              <span>{{ instantBadgeLabel }}</span>
            </span>
            <span class="inline-flex items-center gap-1 rounded-[5px] bg-white px-1.5 py-[2px] text-[10.5px] font-semibold text-[var(--r-ink-2)] border border-[var(--r-line-sky)]">
              <Copy class="h-2.5 w-2.5" :stroke-width="2" aria-hidden="true" />
              <span>Enter salin</span>
            </span>
          </div>
          <div class="metric-num mt-1.5 text-[22px] font-bold tracking-[-0.03em] text-[var(--r-ink)] leading-tight">
            {{ instantResult.title }}
          </div>
          <div class="mt-0.5 text-[11.5px] text-[var(--r-muted)]">
            {{ instantResult.subtitle }}
          </div>
        </button>

        <!-- 1B. Custom User Workflows (/macro) -->
        <div v-if="macroItems.length">
          <div class="px-2 pb-1 text-[10.5px] font-semibold uppercase tracking-[0.04em] text-[var(--r-muted)]">
            Workflow Kustom (/macro)
          </div>
          <div class="space-y-0.5">
            <button
              v-for="row in macroItems"
              :key="row.key"
              type="button"
              @click="activateFlatIndex(row.flatIndex)"
              @mouseenter="selectedIndex = row.flatIndex"
              class="flex w-full items-center justify-between gap-2.5 rounded-[9px] px-2.5 py-2 text-left transition-colors"
              :class="
                selectedIndex === row.flatIndex
                  ? 'bg-[var(--r-accent-tint)] text-[var(--r-ink)]'
                  : 'text-[var(--r-ink)] hover:bg-[var(--r-surface-subtle)]'
              "
            >
              <div class="flex items-center gap-2.5 min-w-0 flex-1">
                <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] border border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]">
                  <Zap class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="truncate text-[12.5px] font-semibold leading-tight">
                    {{ row.data.name }}
                  </div>
                  <div class="mt-0.5 truncate text-[11px] text-[var(--r-muted)]">
                    {{ row.data.subtitle }}
                  </div>
                </div>
              </div>
              <span class="metric-num shrink-0 rounded-[5px] bg-[var(--r-accent-tint)] border border-[var(--r-accent-border)] px-1.5 py-[2px] text-[10.5px] font-semibold text-[var(--r-accent-ink)]">
                {{ row.data.command }}
              </span>
            </button>
          </div>
        </div>

        <!-- 2. Rainy Quick Commands -->
        <div v-if="commandItems.length">
          <div class="px-2 pb-1 text-[10.5px] font-semibold uppercase tracking-[0.04em] text-[var(--r-muted)]">
            Aksi Cepat Rainy
          </div>
          <div class="space-y-0.5">
            <button
              v-for="row in commandItems"
              :key="row.key"
              type="button"
              @click="activateFlatIndex(row.flatIndex)"
              @mouseenter="selectedIndex = row.flatIndex"
              class="flex w-full items-center justify-between gap-2.5 rounded-[9px] px-2.5 py-2 text-left transition-colors"
              :class="
                selectedIndex === row.flatIndex
                  ? 'bg-[var(--r-accent-tint)] text-[var(--r-ink)]'
                  : 'text-[var(--r-ink)] hover:bg-[var(--r-surface-subtle)]'
              "
            >
              <div class="flex items-center gap-2.5 min-w-0 flex-1">
                <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] border border-[var(--r-line)] bg-white text-[var(--r-accent)]">
                  <Sparkles class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="truncate text-[12.5px] font-semibold leading-tight">
                    {{ row.data.name }}
                  </div>
                  <div class="mt-0.5 truncate text-[11px] text-[var(--r-muted)]">
                    {{ row.data.subtitle }}
                  </div>
                </div>
              </div>
              <span class="metric-num shrink-0 rounded-[5px] bg-white/90 border border-[var(--r-line)] px-1.5 py-[2px] text-[10.5px] font-medium text-[var(--r-muted)]">
                {{ row.data.command }}
              </span>
            </button>
          </div>
        </div>

        <!-- 3. Windows Start Menu Apps & Folders -->
        <div v-if="appItems.length">
          <div class="px-2 pb-1 text-[10.5px] font-semibold uppercase tracking-[0.04em] text-[var(--r-muted)]">
            Aplikasi & Folder Windows
          </div>
          <div class="space-y-0.5">
            <button
              v-for="row in appItems"
              :key="row.key"
              type="button"
              @click="activateFlatIndex(row.flatIndex)"
              @mouseenter="selectedIndex = row.flatIndex"
              class="flex w-full items-center justify-between gap-2.5 rounded-[9px] px-2.5 py-2 text-left transition-colors"
              :class="
                selectedIndex === row.flatIndex
                  ? 'bg-[var(--r-accent-tint)] text-[var(--r-ink)]'
                  : 'text-[var(--r-ink)] hover:bg-[var(--r-surface-subtle)]'
              "
            >
              <div class="flex items-center gap-2.5 min-w-0 flex-1">
                <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] border border-[var(--r-line)] bg-white text-[var(--r-ink-2)]">
                  <FolderOpen v-if="row.data.kind === 'folder'" class="h-3.5 w-3.5 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
                  <AppWindow v-else class="h-3.5 w-3.5 text-[var(--r-ink-2)]" :stroke-width="1.9" aria-hidden="true" />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="truncate text-[12.5px] font-semibold leading-tight">
                    {{ row.data.name }}
                  </div>
                  <div class="mt-0.5 truncate text-[11px] text-[var(--r-muted)]">
                    {{ row.data.subtitle }}
                  </div>
                </div>
              </div>
              <ArrowUpRight class="h-3.5 w-3.5 shrink-0 text-[var(--r-subtle)]" :stroke-width="1.8" aria-hidden="true" />
            </button>
          </div>
        </div>

        <!-- 4. Matching Clipboard Snippets -->
        <div v-if="clipItems.length">
          <div class="px-2 pb-1 text-[10.5px] font-semibold uppercase tracking-[0.04em] text-[var(--r-muted)]">
            Riwayat Clipboard
          </div>
          <div class="space-y-0.5">
            <button
              v-for="row in clipItems"
              :key="row.key"
              type="button"
              @click="activateFlatIndex(row.flatIndex)"
              @mouseenter="selectedIndex = row.flatIndex"
              class="flex w-full items-center justify-between gap-2.5 rounded-[9px] px-2.5 py-2 text-left transition-colors"
              :class="
                selectedIndex === row.flatIndex
                  ? 'bg-[var(--r-accent-tint)] text-[var(--r-ink)]'
                  : 'text-[var(--r-ink)] hover:bg-[var(--r-surface-subtle)]'
              "
            >
              <div class="flex items-center gap-2.5 min-w-0 flex-1">
                <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] border border-[var(--r-line)] bg-white">
                  <span
                    v-if="row.data.color_hex"
                    class="h-3.5 w-3.5 rounded-[4px] border border-[var(--r-line-strong)]"
                    :style="{ backgroundColor: row.data.color_hex }"
                  />
                  <Clipboard class="h-3.5 w-3.5 text-[var(--r-muted)]" v-else :stroke-width="1.85" aria-hidden="true" />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="truncate text-[12px] font-medium leading-tight">
                    {{ row.data.preview }}
                  </div>
                  <div class="mt-0.5 truncate text-[10.5px] text-[var(--r-muted)]">
                    Salin ulang · {{ row.data.content_type }}
                  </div>
                </div>
              </div>
              <Copy class="h-3.5 w-3.5 shrink-0 text-[var(--r-subtle)]" :stroke-width="1.8" aria-hidden="true" />
            </button>
          </div>
        </div>

        <!-- Empty State -->
        <div
          v-if="!loading && flatItems.length === 0"
          class="px-4 py-7 text-center"
        >
          <p class="text-[12.5px] font-semibold text-[var(--r-ink-2)]">
            Tidak ada hasil yang cocok
          </p>
          <p class="mt-1 text-[11.5px] text-[var(--r-muted)]">
            Coba rumus seperti <code class="metric-num text-[var(--r-ink)]">450000 + 11%</code>, <code class="metric-num text-[var(--r-ink)]">150 usd to idr</code>, atau nama aplikasi Windows.
          </p>
        </div>
      </div>

      <!-- Footer Hints -->
      <div class="flex items-center justify-between border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-3 py-1.5 text-[10.5px] text-[var(--r-muted)]">
        <span class="truncate">Contoh: 150 usd to idr · /macro · /hujan · /snip</span>
        <div class="flex items-center gap-1 shrink-0">
          <kbd class="r-kbd">↑↓</kbd>
          <kbd class="r-kbd">Enter</kbd>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import {
  AppWindow,
  ArrowUpRight,
  Calculator,
  Clipboard,
  Copy,
  FolderOpen,
  Search,
  Sparkles,
  X,
  Zap,
} from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

const emit = defineEmits(['close', 'run-command', 'run-macro'])

const api = useRainyApi()

const inputRef = ref(null)
const query = ref('')
const loading = ref(false)
const selectedIndex = ref(0)
const feedbackMsg = ref('')

const rawData = ref({
  instant: null,
  macros: [],
  commands: [],
  apps: [],
  clipboard: [],
})

let debounceTimer = null
let reqSeq = 0

const instantResult = computed(() => rawData.value.instant || null)

const instantBadgeLabel = computed(() => {
  const k = instantResult.value?.kind
  if (k === 'currency') return 'Konversi Mata Uang'
  if (k === 'unit') return 'Konversi Satuan'
  if (k === 'timezone') return 'Konversi Zona Waktu'
  return 'Kalkulator Instan'
})

const flatItems = computed(() => {
  const list = []
  if (rawData.value.instant) {
    list.push({
      type: 'instant',
      key: 'instant',
      data: rawData.value.instant,
      flatIndex: list.length,
    })
  }
  for (const m of rawData.value.macros || []) {
    list.push({
      type: 'macro',
      key: m.id,
      data: m,
      flatIndex: list.length,
    })
  }
  for (const cmd of rawData.value.commands || []) {
    list.push({
      type: 'command',
      key: cmd.id,
      data: cmd,
      flatIndex: list.length,
    })
  }
  for (const app of rawData.value.apps || []) {
    list.push({
      type: 'app',
      key: app.id,
      data: app,
      flatIndex: list.length,
    })
  }
  for (const clip of rawData.value.clipboard || []) {
    list.push({
      type: 'clipboard',
      key: `clip-${clip.id}`,
      data: clip,
      flatIndex: list.length,
    })
  }
  return list
})

const macroItems = computed(() => flatItems.value.filter((i) => i.type === 'macro'))
const commandItems = computed(() => flatItems.value.filter((i) => i.type === 'command'))
const appItems = computed(() => flatItems.value.filter((i) => i.type === 'app'))
const clipItems = computed(() => flatItems.value.filter((i) => i.type === 'clipboard'))

async function fetchPalette(term) {
  const seq = ++reqSeq
  loading.value = true
  try {
    const res = await api.queryPalette(term)
    if (seq !== reqSeq) return
    if (res && typeof res === 'object') {
      rawData.value = {
        instant: res.instant || null,
        macros: Array.isArray(res.macros) ? res.macros : [],
        commands: Array.isArray(res.commands) ? res.commands : [],
        apps: Array.isArray(res.apps) ? res.apps : [],
        clipboard: Array.isArray(res.clipboard) ? res.clipboard : [],
      }
      selectedIndex.value = 0
    }
  } catch {
    // Keep previous results cleanly
  } finally {
    if (seq === reqSeq) {
      loading.value = false
    }
  }
}

function showBriefFeedback(msg, closeAfterMs = 0) {
  feedbackMsg.value = msg
  if (closeAfterMs > 0) {
    window.setTimeout(() => {
      emit('close')
    }, closeAfterMs)
  } else {
    window.setTimeout(() => {
      if (feedbackMsg.value === msg) feedbackMsg.value = ''
    }, 2200)
  }
}

async function activateFlatIndex(idx) {
  const entry = flatItems.value[idx]
  if (!entry) return

  if (entry.type === 'instant') {
    const val = String(entry.data.copy_value || entry.data.title || '')
    try {
      await api.copyTextToClipboard(val)
      showBriefFeedback(`Hasil tersalin ke clipboard: ${val}`, 550)
    } catch {
      try {
        await navigator.clipboard.writeText(val)
        showBriefFeedback(`Hasil tersalin: ${val}`, 550)
      } catch {
        showBriefFeedback('Gagal menyalin hasil ke clipboard.')
      }
    }
    return
  }

  if (entry.type === 'macro') {
    emit('run-macro', entry.data)
    emit('close')
    return
  }

  if (entry.type === 'command') {
    emit('run-command', entry.data.id)
    emit('close')
    return
  }

  if (entry.type === 'app') {
    try {
      const res = await api.launchApp(entry.data.id)
      showBriefFeedback(`Membuka ${res?.launched || entry.data.name}...`, 450)
    } catch (err) {
      showBriefFeedback(err?.message || 'Gagal membuka aplikasi.')
    }
    return
  }

  if (entry.type === 'clipboard') {
    try {
      await api.copyClipboardItem(entry.data.id)
      showBriefFeedback('Teks clipboard disalin ulang.', 450)
    } catch {
      showBriefFeedback('Gagal menyalin item clipboard.')
    }
  }
}

function onInputKeyDown(e) {
  const total = flatItems.value.length
  if (e.key === 'Escape') {
    e.preventDefault()
    emit('close')
    return
  }
  if (!total) return
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    selectedIndex.value = (selectedIndex.value + 1) % total
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    selectedIndex.value = (selectedIndex.value - 1 + total) % total
  } else if (e.key === 'Enter') {
    e.preventDefault()
    activateFlatIndex(selectedIndex.value)
  }
}

watch(query, (val) => {
  if (debounceTimer !== null) window.clearTimeout(debounceTimer)
  debounceTimer = window.setTimeout(() => {
    fetchPalette(val)
  }, 70)
})

onMounted(async () => {
  fetchPalette('')
  await nextTick()
  inputRef.value?.focus()
})
</script>
