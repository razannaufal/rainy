<template>
  <div class="space-y-3">
    <!-- Top Section Switcher + Refresh -->
    <div class="flex items-center justify-between gap-2">
      <div class="r-segment text-[11.5px]">
        <button
          v-for="tab in viewTabs"
          :key="tab.id"
          type="button"
          @click="activeSection = tab.id"
          class="r-segment-item px-2.5 py-1"
          :class="{ 'is-active': activeSection === tab.id }"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="flex items-center gap-1.5">
        <button
          type="button"
          @click="$emit('open-content-settings')"
          class="r-btn r-btn-secondary h-7 px-2 text-[11.5px]"
          title="Atur Watchlist (US/IDX/Crypto) dan sumber RSS kustom"
        >
          <SlidersHorizontal class="h-3 w-3 text-[var(--r-muted)]" :stroke-width="1.9" aria-hidden="true" />
          <span>Atur</span>
        </button>
        <button
          type="button"
          @click="refreshAll"
          :disabled="loadingStocks || loadingNews || refreshCooldown"
          class="r-btn r-btn-secondary h-7 px-2.5 text-[12px]"
          :title="refreshCooldown ? 'Tunggu beberapa detik sebelum memuat ulang' : 'Perbarui data watchlist dan berita'"
        >
          <RefreshCw
            class="h-3 w-3 text-[var(--r-muted)]"
            :stroke-width="1.8"
            :class="{ 'animate-spin': loadingStocks || loadingNews }"
          />
          <span>{{ refreshCooldown ? 'Tunggu...' : 'Perbarui' }}</span>
        </button>
      </div>
    </div>

    <!-- ==================================================================
         SECTION 1: SAHAM PERUSAHAAN TECH (Precision Hairline Watchlist)
         ================================================================== -->
    <section
      v-if="activeSection === 'all' || activeSection === 'stocks'"
      class="r-surface overflow-hidden"
    >
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3.5 py-2.5">
        <div class="flex items-center gap-1.5 min-w-0">
          <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)] shrink-0">
            {{ stockMeta.is_custom ? 'Watchlist' : 'Saham Tech' }}
          </h2>
          <span
            v-if="stockMeta.market_status_label"
            class="shrink-0 rounded-[5px] px-1.5 py-[1px] text-[10px] font-semibold"
            :class="marketStatusBadgeClass"
          >
            {{ stockMeta.market_status_label }}
          </span>
          <span class="truncate text-[11px] text-[var(--r-muted)]">
            {{ stockSummaryLabel }}
          </span>
        </div>

        <button
          v-if="activeSection === 'all' && stocks.length > 6"
          type="button"
          @click="activeSection = 'stocks'"
          class="shrink-0 text-[11.5px] font-semibold text-[var(--r-accent-ink)] hover:underline"
        >
          Semua ({{ stocks.length }})
        </button>
        <span
          v-else-if="stockMeta.updated_at"
          class="metric-num shrink-0 text-[10.5px]"
          :class="stockMeta.stale ? 'font-medium text-[var(--r-warn)]' : 'text-[var(--r-subtle)]'"
        >
          {{ stockMeta.stale ? `Data terakhir: ${stockMeta.updated_at} · Offline` : stockMeta.updated_at }}
        </span>
      </div>
      <div
        v-if="stockMeta.stale && stockMeta.updated_at && activeSection === 'all' && stocks.length > 6"
        class="flex items-center justify-between gap-2 border-b border-[rgba(180,83,9,0.16)] bg-[var(--r-warn-bg)] px-3.5 py-1 text-[11px] text-[var(--r-warn)]"
      >
        <span class="metric-num">Data terakhir: {{ stockMeta.updated_at }} · Offline</span>
        <button
          type="button"
          @click="refreshAll"
          :disabled="loadingStocks || refreshCooldown"
          class="font-semibold underline disabled:opacity-50"
        >
          Coba Lagi
        </button>
      </div>

      <!-- Loading Skeleton -->
      <div v-if="loadingStocks && !stocks.length" class="grid grid-cols-2 gap-px bg-[var(--r-line)]">
        <div
          v-for="n in 4"
          :key="n"
          class="bg-[var(--r-surface)] p-3 animate-pulse"
        >
          <div class="h-3 w-12 rounded bg-[var(--r-surface-active)]" />
          <div class="mt-2.5 h-4 w-20 rounded bg-[var(--r-surface-active)]" />
        </div>
      </div>

      <!-- Error State -->
      <div v-else-if="stockError && !stocks.length" class="px-4 py-5 text-center">
        <p class="text-[12px] font-medium text-[var(--r-ink-2)]">{{ stockError }}</p>
        <button
          type="button"
          @click="loadStocks(true)"
          class="r-btn r-btn-secondary mt-2.5 h-7 px-3 text-[11.5px]"
        >
          Coba Lagi
        </button>
      </div>

      <!-- Live Tech Stock Hairline Matrix (Zero Nested Bubble Cards) -->
      <div v-else class="grid grid-cols-2 gap-px bg-[var(--r-line)]">
        <button
          v-for="item in visibleStocks"
          :key="item.symbol"
          type="button"
          @click="openLink(item.url)"
          class="r-matrix-cell r-matrix-cell--interactive flex flex-col justify-between p-3 text-left cursor-pointer"
          :title="`Buka ${item.name} (${item.symbol}) di Yahoo Finance`"
        >
          <div class="flex items-start justify-between gap-1.5">
            <div class="min-w-0">
              <div class="metric-num text-[12.5px] font-semibold text-[var(--r-ink)] leading-none">
                {{ item.symbol }}
              </div>
              <div class="mt-1 truncate text-[11px] text-[var(--r-muted)] leading-none">
                {{ item.name }}
              </div>
            </div>

            <!-- Intraday Sparkline (with flat dashed fallback if incomplete) -->
            <svg
              class="h-5 w-11 shrink-0 overflow-visible"
              viewBox="0 0 48 22"
              aria-hidden="true"
            >
              <polyline
                fill="none"
                :stroke="
                  !hasValidSparkline(item.sparkline) || Math.abs(item.change_percent) < 0.005
                    ? '#525F72'
                    : item.is_up
                      ? '#166534'
                      : '#B91C1C'
                "
                :stroke-dasharray="hasValidSparkline(item.sparkline) ? undefined : '2.5 2.5'"
                stroke-width="1.6"
                stroke-linecap="round"
                stroke-linejoin="round"
                :points="buildSparklinePoints(item.sparkline)"
              />
            </svg>
          </div>

          <div class="mt-2.5 flex items-baseline justify-between gap-1">
            <span class="metric-num text-[13px] font-semibold text-[var(--r-ink)] leading-none truncate">
              {{ formatQuotePrice(item) }}
            </span>
            <span
              class="metric-num rounded-[5px] px-1.5 py-[2px] text-[10.5px] font-medium leading-none"
              :class="
                Math.abs(item.change_percent) < 0.005
                  ? 'bg-[var(--r-surface-active)] text-[var(--r-muted)]'
                  : item.is_up
                    ? 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
                    : 'bg-[var(--r-bad-bg)] text-[var(--r-bad)]'
              "
            >
              {{ item.change_percent > 0 ? '+' : '' }}{{ item.change_percent.toFixed(2) }}%
            </span>
          </div>
        </button>
      </div>
    </section>

    <!-- ==================================================================
         SECTION 2: BERITA TECH BAHASA INDONESIA (Editorial Hairline Feed)
         ================================================================== -->
    <section
      v-if="activeSection === 'all' || activeSection === 'news'"
      class="r-surface overflow-hidden"
    >
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line)] px-3.5 py-2.5">
        <h3 class="text-[13px] font-semibold tracking-[-0.015em] text-[var(--r-ink)]">
          {{ newsMeta.has_custom_feeds ? 'Berita & RSS' : 'Berita Tech Indonesia' }}
        </h3>
        <span
          class="metric-num text-[10.5px]"
          :class="newsMeta.stale ? 'font-medium text-[var(--r-warn)]' : 'text-[var(--r-subtle)]'"
        >
          {{
            newsMeta.updated_at
              ? (newsMeta.stale ? `Data terakhir: ${newsMeta.updated_at} · Offline` : `Update ${newsMeta.updated_at}`)
              : 'RSS Indonesia'
          }}
        </span>
      </div>

      <!-- Loading Skeleton -->
      <div v-if="loadingNews && !articles.length" class="r-rows">
        <div
          v-for="n in 4"
          :key="n"
          class="px-3.5 py-3 animate-pulse"
        >
          <div class="h-2.5 w-24 rounded bg-[var(--r-surface-active)]" />
          <div class="mt-2 h-3.5 w-full rounded bg-[var(--r-surface-active)]" />
          <div class="mt-1.5 h-3 w-3/4 rounded bg-[var(--r-surface-active)]" />
        </div>
      </div>

      <!-- Error State -->
      <div v-else-if="newsError && !articles.length" class="px-4 py-6 text-center">
        <p class="text-[12.5px] font-medium text-[var(--r-ink-2)]">{{ newsError }}</p>
        <button
          type="button"
          @click="loadNews(true)"
          class="r-btn r-btn-primary mt-3 h-7 px-3 text-[12px]"
        >
          Coba Lagi
        </button>
      </div>

      <!-- Editorial Article Rows -->
      <div v-else class="r-rows">
        <button
          v-for="(article, idx) in articles"
          :key="`tech-id-${idx}-${article.url}`"
          type="button"
          @click="openLink(article.url)"
          class="group block w-full px-3.5 py-3 text-left transition-colors duration-150 hover:bg-[var(--r-surface-subtle)] cursor-pointer"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5 text-[11px] min-w-0">
              <span class="font-medium text-[var(--r-accent-ink)] shrink-0">
                {{ article.source }}
              </span>
              <span class="text-[var(--r-subtle)]">·</span>
              <span class="metric-num truncate text-[var(--r-subtle)]">
                {{ article.age_label }}
              </span>
            </div>
            <ArrowUpRight
              class="r-row-arrow h-3.5 w-3.5 shrink-0 text-[var(--r-subtle)]"
              :stroke-width="1.8"
              aria-hidden="true"
            />
          </div>

          <h4 class="mt-1 line-clamp-2 text-[13px] font-medium leading-[1.38] tracking-[-0.01em] text-[var(--r-ink)] transition-colors duration-150 group-hover:text-[var(--r-accent)]">
            {{ article.title }}
          </h4>

          <p
            v-if="article.summary"
            class="mt-1 line-clamp-2 text-[11.5px] leading-[1.45] text-[var(--r-muted)]"
          >
            {{ article.summary }}
          </p>
        </button>
      </div>
    </section>

    <p class="pb-1 text-center text-[11px] text-[var(--r-subtle)] truncate px-2">
      Yahoo Finance · {{ activeNewsSourcesLabel }}
    </p>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowUpRight, RefreshCw, SlidersHorizontal } from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

defineEmits(['open-content-settings'])

const api = useRainyApi()

const viewTabs = [
  { id: 'all', label: 'Semua' },
  { id: 'stocks', label: 'Watchlist' },
  { id: 'news', label: 'Berita' },
]

const activeSection = ref('all')

const stocks = ref([])
const loadingStocks = ref(false)
const stockError = ref('')
const stockMeta = ref({
  updated_at: '',
  stale: false,
  is_custom: false,
  market_status: '',
  market_status_label: '',
})

const articles = ref([])
const loadingNews = ref(false)
const newsError = ref('')
const newsMeta = ref({ updated_at: '', stale: false, sources: [], has_custom_feeds: false })
const refreshCooldown = ref(false)
let refreshCooldownTimer = null

const visibleStocks = computed(() =>
  activeSection.value === 'stocks' ? stocks.value : stocks.value.slice(0, 6),
)

const marketStatusBadgeClass = computed(() => {
  if (stockMeta.value.stale) return 'bg-[var(--r-warn-bg)] text-[var(--r-warn)]'
  if (stockMeta.value.market_status === 'open') return 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
  return 'bg-white/80 text-[var(--r-muted)]'
})

const stockSummaryLabel = computed(() => {
  if (!stocks.value.length) return 'Yahoo Finance'
  const up = stocks.value.filter((s) => Number(s.change_percent) >= 0.005).length
  const down = stocks.value.filter((s) => Number(s.change_percent) <= -0.005).length
  return `${up} naik · ${down} turun`
})

const activeNewsSourcesLabel = computed(() => {
  if (Array.isArray(newsMeta.value.sources) && newsMeta.value.sources.length) {
    return newsMeta.value.sources.slice(0, 5).join(', ')
  }
  return 'CNBC Tech, CNN Teknologi, DetikINET, Antara Tekno'
})

function formatQuotePrice(item) {
  const n = Number(item?.price)
  if (!Number.isFinite(n)) return '--'
  const cur = String(item?.currency || 'USD').toUpperCase()
  if (cur === 'IDR') {
    return `Rp ${Math.round(n).toLocaleString('id-ID')}`
  }
  const decimals = Math.abs(n) > 0 && Math.abs(n) < 1 ? 4 : Math.abs(n) >= 1000 ? 0 : 2
  const numStr = n.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
  if (cur === 'USD') return `$${numStr}`
  if (cur === 'EUR') return `€${numStr}`
  if (cur === 'JPY') return `¥${Math.round(n).toLocaleString('en-US')}`
  return `${cur} ${numStr}`
}

function hasValidSparkline(series) {
  if (!Array.isArray(series) || series.length < 2) return false
  const nums = series.map((v) => Number(v)).filter((v) => Number.isFinite(v))
  return nums.length >= 2
}

function buildSparklinePoints(series) {
  if (!Array.isArray(series) || series.length < 2) {
    return '2,11 46,11'
  }
  const nums = series.map((v) => Number(v)).filter((v) => Number.isFinite(v))
  if (nums.length < 2) return '2,11 46,11'
  const min = Math.min(...nums)
  const max = Math.max(...nums)
  const span = max - min || 1
  const w = 44
  const h = 16
  return nums
    .map((val, idx) => {
      const x = 2 + (idx / (nums.length - 1)) * w
      const y = 3 + (1 - (val - min) / span) * h
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}

async function loadStocks(forceRefresh = false) {
  loadingStocks.value = true
  stockError.value = ''
  try {
    const res = await api.getTechStocks(forceRefresh)
    if (res?.available && Array.isArray(res.items)) {
      stocks.value = res.items
      stockMeta.value = {
        updated_at: res.updated_at || '',
        stale: Boolean(res.stale),
        is_custom: Boolean(res.is_custom),
        market_status: res.market_status || '',
        market_status_label: res.market_status_label || (res.stale ? 'Data Tertunda' : ''),
      }
    } else {
      stockError.value = res?.error || 'Data saham belum tersedia.'
    }
  } catch {
    stockError.value = 'Gagal memuat saham tech. Periksa koneksi internet.'
  } finally {
    loadingStocks.value = false
  }
}

async function loadNews(forceRefresh = false) {
  loadingNews.value = true
  newsError.value = ''
  try {
    const res = await api.getNews('tech', forceRefresh)
    if (res?.available && Array.isArray(res.articles)) {
      articles.value = res.articles
      newsMeta.value = {
        updated_at: res.updated_at || '',
        stale: Boolean(res.stale),
        sources: Array.isArray(res.sources) ? res.sources : [],
        has_custom_feeds: Boolean(res.has_custom_feeds),
      }
    } else {
      articles.value = []
      newsError.value = res?.error || 'Belum ada berita tersedia.'
    }
  } catch {
    newsError.value = 'Gagal memuat berita tech Indonesia.'
  } finally {
    loadingNews.value = false
  }
}

async function refreshAll() {
  if (loadingStocks.value || loadingNews.value || refreshCooldown.value) return
  refreshCooldown.value = true
  if (refreshCooldownTimer !== null) window.clearTimeout(refreshCooldownTimer)
  refreshCooldownTimer = window.setTimeout(() => {
    refreshCooldown.value = false
    refreshCooldownTimer = null
  }, 4000)
  await Promise.all([loadStocks(true), loadNews(true)])
}

async function openLink(url) {
  if (!url) return
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

onMounted(() => {
  loadStocks(false)
  loadNews(false)
})

onBeforeUnmount(() => {
  if (refreshCooldownTimer !== null) {
    window.clearTimeout(refreshCooldownTimer)
    refreshCooldownTimer = null
  }
})
</script>
