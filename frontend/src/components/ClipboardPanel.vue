<template>
  <div class="space-y-2.5">
    <!-- Top Controls Bar: Search + Recording Toggle + Clear -->
    <div class="flex items-center gap-1.5">
      <div class="relative flex-1 min-w-0">
        <Search
          class="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[var(--r-subtle)]"
          :stroke-width="1.8"
          aria-hidden="true"
        />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari riwayat clipboard..."
          aria-label="Cari riwayat clipboard"
          class="r-input h-8 w-full pr-7 pl-8 text-[12px]"
        />
        <button
          v-if="searchQuery"
          type="button"
          @click="searchQuery = ''"
          class="absolute top-1/2 right-1.5 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded text-[var(--r-subtle)] hover:text-[var(--r-ink)]"
          aria-label="Bersihkan pencarian clipboard"
          title="Bersihkan"
        >
          <X class="h-3 w-3" aria-hidden="true" />
        </button>
      </div>

      <button
        type="button"
        @click="toggleRecording"
        class="r-btn h-8 shrink-0 px-2.5 text-[11.5px]"
        :class="enabled ? 'r-btn-active' : 'r-btn-secondary'"
        :aria-pressed="enabled"
        :title="enabled ? 'Rekam clipboard aktif, klik untuk jeda' : 'Rekam clipboard dijeda, klik untuk aktifkan'"
      >
        <span
          class="h-1.5 w-1.5 rounded-full"
          :class="enabled ? 'bg-[#166534]' : 'bg-[#b45309]'"
          aria-hidden="true"
        />
        <span>{{ enabled ? 'Aktif' : 'Dijeda' }}</span>
      </button>

      <button
        type="button"
        @click="loadItems"
        class="r-icon-btn !h-8 !w-8 shrink-0"
        aria-label="Muat ulang riwayat clipboard"
        title="Muat ulang"
      >
        <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" :stroke-width="1.8" aria-hidden="true" />
      </button>
    </div>

    <!-- Type Filter Pills + Clear Unpinned -->
    <div class="flex items-center justify-between gap-2">
      <div class="r-segment text-[11px]" role="group" aria-label="Filter tipe clipboard">
        <button
          v-for="f in typeFilters"
          :key="f.id"
          type="button"
          @click="activeType = f.id"
          class="r-segment-item px-2 py-0.5"
          :class="{ 'is-active': activeType === f.id }"
        >
          {{ f.label }}
        </button>
      </div>

      <button
        v-if="unpinnedCount > 0"
        type="button"
        @click="clearUnpinned"
        class="text-[11px] font-semibold text-[var(--r-bad)] hover:underline shrink-0"
      >
        Bersihkan ({{ unpinnedCount }})
      </button>
    </div>

    <!-- Status / Error Feedback -->
    <div
      v-if="errorMsg"
      role="alert"
      class="flex items-center justify-between gap-2 rounded-[9px] border border-[rgba(185,28,28,0.2)] bg-[var(--r-bad-bg)] px-3 py-1.5 text-[11.5px] text-[var(--r-bad)]"
    >
      <span class="truncate">{{ errorMsg }}</span>
      <button type="button" @click="loadItems" class="shrink-0 font-semibold underline">
        Coba lagi
      </button>
    </div>

    <!-- Clipboard History List -->
    <section class="r-surface overflow-hidden">
      <div v-if="loading && !items.length" class="py-7 text-center text-[12px] text-[var(--r-muted)]">
        Memuat riwayat clipboard...
      </div>

      <ul v-else-if="items.length" class="r-rows">
        <li
          v-for="item in items"
          :key="item.id"
          class="px-3.5 py-2.5 transition-colors hover:bg-[var(--r-surface-subtle)]"
        >
          <div class="flex items-start justify-between gap-2">
            <!-- Type Pill + Color Swatch + Source App -->
            <div class="flex items-center gap-1.5 min-w-0">
              <span
                v-if="item.color_hex"
                class="h-3.5 w-3.5 shrink-0 rounded-[4px] border border-[var(--r-line-strong)]"
                :style="{ backgroundColor: item.color_hex }"
                :title="item.color_hex"
              />
              <span
                class="rounded-[5px] px-1.5 py-[1px] text-[10px] font-semibold"
                :class="typeBadgeClass(item.content_type)"
              >
                {{ typeLabel(item.content_type) }}
              </span>
              <span
                v-if="item.is_pinned"
                class="rounded-[5px] bg-[var(--r-blush-tint)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-blush)]"
              >
                Pin
              </span>
              <span
                v-if="item.source_app"
                class="metric-num truncate text-[10.5px] text-[var(--r-subtle)]"
              >
                {{ shortAppName(item.source_app) }}
              </span>
            </div>

            <!-- Action Buttons -->
            <div class="flex items-center gap-0.5 shrink-0">
              <button
                type="button"
                @click="copyItem(item)"
                class="r-btn h-6 px-2 text-[11px]"
                :class="copiedId === item.id ? 'r-btn-active' : 'r-btn-secondary'"
                :aria-label="`Salin teks ${item.id}`"
                title="Salin kembali ke clipboard Windows"
              >
                <Check v-if="copiedId === item.id" class="h-3 w-3" :stroke-width="2.3" aria-hidden="true" />
                <Copy v-else class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
                <span>{{ copiedId === item.id ? 'Tersalin' : 'Salin' }}</span>
              </button>

              <button
                v-if="item.content_type === 'url'"
                type="button"
                @click="openLink(item.content)"
                class="r-icon-btn !h-6 !w-6"
                aria-label="Buka tautan di browser"
                title="Buka tautan"
              >
                <ExternalLink class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
              </button>

              <button
                type="button"
                @click="$emit('ask-rainy', item.content)"
                class="r-icon-btn !h-6 !w-6"
                aria-label="Kirim ke Chat Rainy"
                title="Tanya Rainy tentang teks ini"
              >
                <Sparkles class="h-3 w-3 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
              </button>

              <button
                type="button"
                @click="togglePin(item.id)"
                class="r-icon-btn !h-6 !w-6"
                :class="{ 'is-active': item.is_pinned }"
                :aria-label="item.is_pinned ? 'Lepas pin item' : 'Pin item ke atas'"
                :title="item.is_pinned ? 'Lepas pin' : 'Pin ke atas'"
              >
                <Pin class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
              </button>

              <button
                type="button"
                @click="removeItem(item.id)"
                class="r-icon-btn !h-6 !w-6 hover:!text-[var(--r-bad)]"
                aria-label="Hapus item clipboard"
                title="Hapus"
              >
                <Trash2 class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- Content Snippet -->
          <p
            class="mt-1.5 line-clamp-3 break-words text-[12px] leading-[1.45] text-[var(--r-ink)] select-text"
            :class="item.content_type === 'code' || item.content_type === 'color' ? 'metric-num text-[11.5px]' : ''"
          >
            {{ item.preview }}
          </p>
        </li>
      </ul>

      <div v-else class="px-4 py-7 text-center">
        <Clipboard class="mx-auto h-6 w-6 text-[var(--r-subtle)]" :stroke-width="1.65" aria-hidden="true" />
        <p class="mt-2 text-[12.5px] font-semibold text-[var(--r-ink-2)]">
          {{ searchQuery || activeType ? 'Tidak ada item yang cocok' : 'Riwayat clipboard masih kosong' }}
        </p>
        <p class="mt-1 max-w-[300px] mx-auto text-[11.5px] leading-relaxed text-[var(--r-muted)]">
          Salin teks, link, potongan kode, atau warna HEX di aplikasi mana saja. Password manager dan API key dilewati otomatis demi privasi.
        </p>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  Check,
  Clipboard,
  Copy,
  ExternalLink,
  Pin,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  X,
} from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

defineEmits(['ask-rainy'])

const api = useRainyApi()

const typeFilters = [
  { id: '', label: 'Semua' },
  { id: 'pinned', label: 'Pin' },
  { id: 'url', label: 'Link' },
  { id: 'code', label: 'Kode' },
  { id: 'color', label: 'Warna' },
]

const items = ref([])
const enabled = ref(true)
const totalCount = ref(0)
const pinnedCount = ref(0)
const loading = ref(false)
const errorMsg = ref('')
const searchQuery = ref('')
const activeType = ref('')
const copiedId = ref(null)

let searchDebounce = null

const unpinnedCount = computed(() => Math.max(0, totalCount.value - pinnedCount.value))

async function loadItems() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await api.getClipboard({
      q: searchQuery.value.trim(),
      type: activeType.value,
      limit: 60,
    })
    if (res && typeof res === 'object') {
      enabled.value = Boolean(res.enabled)
      items.value = Array.isArray(res.items) ? res.items : []
      totalCount.value = Number(res.total || 0)
      pinnedCount.value = Number(res.pinned || 0)
    }
  } catch {
    errorMsg.value = 'Gagal memuat riwayat clipboard lokal.'
  } finally {
    loading.value = false
  }
}

async function toggleRecording() {
  try {
    const res = await api.toggleClipboard(!enabled.value)
    enabled.value = Boolean(res?.enabled)
  } catch {
    errorMsg.value = 'Gagal mengubah status perekaman clipboard.'
  }
}

async function copyItem(item) {
  try {
    await api.copyClipboardItem(item.id)
    copiedId.value = item.id
    window.setTimeout(() => {
      if (copiedId.value === item.id) copiedId.value = null
    }, 1500)
  } catch {
    errorMsg.value = 'Gagal menyalin teks ke clipboard.'
  }
}

async function togglePin(itemId) {
  try {
    await api.pinClipboardItem(itemId)
    await loadItems()
  } catch {
    errorMsg.value = 'Gagal mengubah status pin.'
  }
}

async function removeItem(itemId) {
  try {
    await api.deleteClipboardItem(itemId)
    await loadItems()
  } catch {
    errorMsg.value = 'Gagal menghapus item clipboard.'
  }
}

async function clearUnpinned() {
  try {
    const res = await api.clearUnpinnedClipboard()
    if (res && Array.isArray(res.items)) {
      items.value = res.items
      totalCount.value = Number(res.total || 0)
      pinnedCount.value = Number(res.pinned || 0)
    } else {
      await loadItems()
    }
  } catch {
    errorMsg.value = 'Gagal membersihkan riwayat clipboard.'
  }
}

async function openLink(url) {
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

function typeLabel(t) {
  if (t === 'url') return 'Link'
  if (t === 'code') return 'Kode'
  if (t === 'color') return 'Warna'
  return 'Teks'
}

function typeBadgeClass(t) {
  if (t === 'url') return 'bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]'
  if (t === 'code') return 'bg-[var(--r-surface-active)] text-[var(--r-ink-2)]'
  if (t === 'color') return 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
  return 'bg-[var(--r-surface-active)] text-[var(--r-muted)]'
}

function shortAppName(proc) {
  return String(proc || '').replace(/\.exe$/i, '')
}

watch(activeType, () => {
  loadItems()
})

watch(searchQuery, () => {
  if (searchDebounce !== null) window.clearTimeout(searchDebounce)
  searchDebounce = window.setTimeout(loadItems, 160)
})

onMounted(() => {
  loadItems()
})
</script>
