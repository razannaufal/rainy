<template>
  <div class="flex h-full flex-col overflow-hidden">
    <!-- Live Model & Gemini Usage Sub-header -->
    <div
      v-if="hasGeminiApiKey"
      class="flex h-8 shrink-0 items-center justify-between gap-2 border-b border-[var(--r-line)] bg-[var(--r-ground-bar)] px-3.5 text-[11px]"
    >
      <div class="flex items-center gap-2 min-w-0">
        <span class="metric-num truncate font-medium text-[var(--r-muted)]">
          {{ activeModelLabel }}
        </span>
        <button
          v-if="usageSummary"
          type="button"
          @click="$emit('open-usage')"
          class="metric-num inline-flex shrink-0 items-center gap-1 rounded-[5px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-1.5 py-[1px] text-[10.5px] font-semibold text-[var(--r-accent-ink)] transition-colors hover:bg-[var(--r-accent-tint)]"
          title="Lihat detail pemakaian token Gemini di Pengaturan"
        >
          <span>{{ usageSummary.today.requests }} req</span>
          <span aria-hidden="true">·</span>
          <span>{{ formatCompactTokens(usageSummary.today.total_tokens) }} tok</span>
        </button>
      </div>
      <button
        v-if="messages.length > 0"
        type="button"
        @click="clearHistory"
        :disabled="streaming"
        class="inline-flex shrink-0 items-center gap-1 font-medium text-[var(--r-muted)] transition-colors hover:text-[var(--r-bad)] disabled:opacity-40"
        title="Hapus riwayat percakapan"
      >
        <Trash2 class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
        <span>Bersihkan</span>
      </button>
    </div>

    <!-- Scrollable Thread Body -->
    <div
      ref="scrollEl"
      class="rainy-scroll flex-1 overflow-y-auto px-3.5 py-3"
      @click="onThreadClick"
    >
      <!-- Case 1: Gemini API Key Not Configured Yet (First-Run Onboarding) -->
      <div v-if="!hasGeminiApiKey" class="space-y-3">
        <section class="r-surface-sky overflow-hidden">
          <div class="flex items-start gap-3 px-3.5 py-3.5">
            <div class="shrink-0 pt-0.5">
              <RainyMascot state="normal" :size="40" :interactive="false" :mini="true" />
            </div>
            <div class="min-w-0 flex-1">
              <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)]">
                Hubungkan Gemini API Key
              </h2>
              <p class="mt-0.5 text-[12px] leading-relaxed text-[var(--r-muted)]">
                Tab Home, Music, Tasks, dan News tetap aktif tanpa API Key. Tambahkan key Gemini untuk membuka asisten Chat & Tanya Layar. Disimpan terenkripsi di penyimpanan aman Windows.
              </p>
              <div class="mt-2.5 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  @click="$emit('open-ai-settings')"
                  class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]"
                >
                  <Settings class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
                  <span>Pengaturan AI & Gemini</span>
                </button>
                <button
                  type="button"
                  @click="openExternal('https://aistudio.google.com/apikey')"
                  class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11.5px]"
                >
                  <span>Buat Key Gratis</span>
                  <ArrowUpRight class="h-3 w-3 text-[var(--r-muted)]" :stroke-width="1.9" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>

          <form
            class="border-t border-[var(--r-line-sky)] bg-white/85 px-3.5 py-3 space-y-2"
            @submit.prevent="submitApiKey"
          >
            <div class="text-[11px] font-semibold text-[var(--r-muted)]">Atau tempel langsung di sini:</div>
            <div class="flex items-center gap-2">
              <input
                v-model="apiKeyDraft"
                type="password"
                autocomplete="off"
                placeholder="Tempel Gemini API Key (AIza...)"
                aria-label="Gemini API Key"
                class="r-input h-8 w-full px-2.5 text-[12.5px] metric-num"
              />
              <button
                type="submit"
                :disabled="!apiKeyDraft.trim() || savingKey"
                class="r-btn r-btn-primary h-8 shrink-0 px-3.5 text-[12px]"
              >
                {{ savingKey ? 'Cek...' : 'Simpan' }}
              </button>
            </div>
            <p v-if="keyError" class="text-[11.5px] text-[var(--r-bad)]">{{ keyError }}</p>
          </form>
        </section>

        <!-- Preview of Local Tools Available Once Connected -->
        <section class="r-surface overflow-hidden">
          <div class="border-b border-[var(--r-line)] px-3.5 py-2 text-[11.5px] font-medium text-[var(--r-muted)]">
            Alat lokal yang terhubung ke Rainy
          </div>
          <div class="r-rows">
            <div
              v-for="prompt in quickPrompts"
              :key="prompt"
              class="flex items-center justify-between gap-2 px-3.5 py-2.5 text-[12px] text-[var(--r-ink-2)]"
            >
              <span class="truncate">{{ prompt }}</span>
              <span class="shrink-0 text-[11px] text-[var(--r-subtle)]">Siap</span>
            </div>
          </div>
        </section>
      </div>

      <!-- Case 2: Empty Conversation (Ready to Chat) -->
      <div
        v-else-if="messages.length === 0 && !streaming && !loadingHistory"
        class="space-y-3"
      >
        <div class="flex flex-col items-center px-3 pt-4 pb-1 text-center">
          <RainyMascot state="normal" :size="58" :interactive="false" />
          <h2 class="mt-2 text-[15px] font-bold tracking-[-0.02em] text-[var(--r-ink)]">
            Ada yang perlu dicek?
          </h2>
          <p class="mt-1 max-w-[300px] text-[12px] leading-relaxed text-[var(--r-muted)]">
            Rainy bisa membaca kondisi sistem, cuaca, jadwal sholat, musik, tugas, saham tech, dan berita Indonesia secara langsung.
          </p>
        </div>

        <section class="r-surface-sky r-rows overflow-hidden">
          <button
            v-for="prompt in quickPrompts"
            :key="prompt"
            type="button"
            @click="sendMessage(prompt)"
            class="group flex w-full items-center justify-between gap-2.5 bg-white/70 px-3.5 py-2.5 text-left text-[12.5px] font-medium text-[var(--r-ink)] transition-colors duration-150 hover:bg-white"
          >
            <span class="leading-snug">{{ prompt }}</span>
            <ArrowRight
              class="r-row-arrow h-3.5 w-3.5 shrink-0 text-[var(--r-accent)]"
              :stroke-width="1.9"
              aria-hidden="true"
            />
          </button>
        </section>
      </div>

      <!-- Case 3: Conversation Messages -->
      <div v-else class="space-y-3">
        <div v-if="loadingHistory" class="py-8 text-center text-[12px] text-[var(--r-subtle)]">
          Memuat percakapan...
        </div>

        <template v-for="msg in messages" :key="msg.id">
          <!-- User Message -->
          <div v-if="msg.role === 'user'" class="flex justify-end">
            <div
              class="max-w-[85%] rounded-[12px] rounded-br-[4px] border border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] px-3 py-2 text-[12.5px] leading-[1.48] text-[var(--r-ink)] whitespace-pre-wrap break-words"
            >
              {{ msg.content }}
            </div>
          </div>

          <!-- Assistant (Rainy) Message -->
          <article
            v-else
            class="group r-surface px-3.5 py-2.5"
          >
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-1.5 min-w-0">
                <RainyMascot state="normal" :size="18" :interactive="false" :mini="true" />
                <span class="text-[11.5px] font-semibold text-[var(--r-ink)]">Rainy</span>
                <span
                  v-if="msg.used_fallback"
                  class="rounded-[5px] bg-[var(--r-warn-bg)] px-1.5 py-[1px] text-[10px] font-medium text-[var(--r-warn)] truncate"
                  title="Model utama sibuk, balasan ini diproses oleh model cadangan otomatis"
                >
                  Dijawab oleh model cadangan
                </span>
              </div>
              <div class="flex items-center gap-1.5 shrink-0">
                <span
                  v-if="msg.model_used"
                  class="metric-num text-[10.5px] text-[var(--r-subtle)]"
                >
                  {{ msg.model_used }}
                </span>
                <button
                  type="button"
                  @click="copyMessage(msg)"
                  class="r-icon-btn !h-6 !w-6 opacity-70 group-hover:opacity-100 focus-visible:opacity-100"
                  :aria-label="copiedMsgId === msg.id ? 'Pesan tersalin' : 'Salin jawaban Rainy'"
                  :title="copiedMsgId === msg.id ? 'Tersalin!' : 'Salin jawaban'"
                >
                  <Check v-if="copiedMsgId === msg.id" class="h-3 w-3 text-[var(--r-ok)]" :stroke-width="2.4" aria-hidden="true" />
                  <Copy v-else class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
                </button>
              </div>
            </div>

            <!-- Inline Tools Used Strip -->
            <div
              v-if="msg.tools_used && msg.tools_used.length"
              class="mt-1.5 flex flex-wrap gap-1"
            >
              <span
                v-for="(tool, idx) in msg.tools_used"
                :key="`${msg.id}-t-${idx}`"
                class="inline-flex items-center gap-1 rounded-[5px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-1.5 py-[1px] text-[10.5px] font-medium text-[var(--r-muted)]"
              >
                <Check
                  v-if="tool.ok !== false"
                  class="h-2.5 w-2.5 text-[var(--r-ok)]"
                  :stroke-width="2.5"
                />
                <AlertCircle
                  v-else
                  class="h-2.5 w-2.5 text-[var(--r-bad)]"
                  :stroke-width="2.2"
                />
                <span>{{ tool.label || tool.name || tool }}</span>
              </span>
            </div>

            <!-- Safe Rendered Markdown Reply -->
            <div
              class="rainy-md mt-2 text-[12.5px] leading-[1.55] text-[var(--r-ink)] break-words"
              v-html="renderSafeMarkdown(msg.content)"
            />
          </article>
        </template>

        <!-- Pending Optimistic User Turn + Live Streaming Assistant Reply -->
        <template v-if="streaming">
          <div v-if="pendingUserText" class="flex justify-end">
            <div
              class="max-w-[85%] rounded-[12px] rounded-br-[4px] border border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] px-3 py-2 text-[12.5px] leading-[1.48] text-[var(--r-ink)] whitespace-pre-wrap break-words"
            >
              {{ pendingUserText }}
            </div>
          </div>

          <article class="r-surface px-3.5 py-2.5">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-1.5">
                <RainyMascot state="thinking" :size="18" :interactive="false" :mini="true" />
                <span class="text-[11.5px] font-semibold text-[var(--r-ink)]">Rainy</span>
              </div>
              <span v-if="streamModel" class="metric-num text-[10.5px] text-[var(--r-subtle)]">
                {{ streamModel }}
              </span>
            </div>

            <!-- Live Tool Chips -->
            <div
              v-if="streamTools.length"
              class="mt-1.5 flex flex-wrap gap-1"
            >
              <span
                v-for="(tool, idx) in streamTools"
                :key="`live-t-${idx}`"
                class="inline-flex items-center gap-1 rounded-[5px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-1.5 py-[1px] text-[10.5px] font-medium text-[var(--r-muted)]"
              >
                <Loader2
                  v-if="tool.running"
                  class="h-2.5 w-2.5 animate-spin text-[var(--r-accent)]"
                  :stroke-width="2.2"
                />
                <Check
                  v-else-if="tool.ok !== false"
                  class="h-2.5 w-2.5 text-[var(--r-ok)]"
                  :stroke-width="2.5"
                />
                <AlertCircle
                  v-else
                  class="h-2.5 w-2.5 text-[var(--r-bad)]"
                  :stroke-width="2.2"
                />
                <span>{{ tool.label }}</span>
              </span>
            </div>

            <!-- Live Streamed Text or Calm Status -->
            <div
              v-if="streamText"
              class="rainy-md mt-2 text-[12.5px] leading-[1.55] text-[var(--r-ink)] break-words"
              v-html="renderSafeMarkdown(streamText)"
            />
            <div
              v-else
              class="mt-2 flex items-center gap-2 text-[12px] text-[var(--r-muted)]"
            >
              <Loader2 class="h-3.5 w-3.5 animate-spin text-[var(--r-accent)]" :stroke-width="2" />
              <span>{{ activeStatusText }}</span>
            </div>
          </article>
        </template>

        <!-- Error Banner with Retry (preserves user draft) -->
        <div
          v-if="chatError"
          role="alert"
          class="flex items-start justify-between gap-2 rounded-[8px] border border-[rgba(220,38,38,0.2)] bg-[var(--r-bad-bg)] px-3 py-2 text-[12px] text-[var(--r-bad)]"
        >
          <span class="leading-snug flex-1">{{ chatError }}</span>
          <div class="flex items-center gap-1.5 shrink-0">
            <button
              v-if="lastFailedPrompt && !streaming"
              type="button"
              @click="retryLastFailed"
              class="rounded-[5px] border border-[rgba(185,28,28,0.28)] bg-white/85 px-2 py-0.5 text-[11px] font-semibold text-[var(--r-bad)] transition-colors hover:bg-white"
            >
              Coba Lagi
            </button>
            <button
              type="button"
              @click="chatError = ''"
              class="shrink-0 text-[var(--r-bad)] opacity-80 hover:opacity-100"
              aria-label="Tutup pesan kesalahan"
              title="Tutup pesan kesalahan"
            >
              <X class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Phase 5C: Rainy Vision Capture Mode Picker (appears above composer when toggled) -->
    <div
      v-if="showVisionMenu && hasGeminiApiKey && !streaming"
      class="shrink-0 border-t border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3.5 py-2"
    >
      <div class="flex items-center justify-between gap-2 mb-1.5">
        <span class="text-[11px] font-semibold text-[var(--r-accent-ink)]">
          Rainy Vision · Tanya Layar (disimpan sementara di RAM)
        </span>
        <button
          type="button"
          @click="showVisionMenu = false"
          class="r-icon-btn !h-5 !w-5"
          aria-label="Tutup menu Tanya Layar"
        >
          <X class="h-3 w-3" aria-hidden="true" />
        </button>
      </div>
      <div class="grid grid-cols-3 gap-1.5">
        <button
          type="button"
          @click="captureScreen('region')"
          :disabled="capturingVision"
          class="r-btn r-btn-secondary h-7.5 px-2 text-[11px]"
          title="Pilih area layar (Alt+Shift+S)"
        >
          <Crop class="h-3.5 w-3.5 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
          <span>Pilih Area</span>
        </button>
        <button
          type="button"
          @click="captureScreen('active_window')"
          :disabled="capturingVision"
          class="r-btn r-btn-secondary h-7.5 px-2 text-[11px]"
          title="Tangkap jendela aplikasi aktif terakhir"
        >
          <AppWindow class="h-3.5 w-3.5 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
          <span>Jendela</span>
        </button>
        <button
          type="button"
          @click="captureScreen('clipboard')"
          :disabled="capturingVision"
          class="r-btn r-btn-secondary h-7.5 px-2 text-[11px]"
          title="Ambil gambar yang ada di clipboard Windows"
        >
          <ImagePlus class="h-3.5 w-3.5 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
          <span>Clipboard</span>
        </button>
      </div>
    </div>

    <!-- Phase 5C: Attached Vision Thumbnail + 4 Quick 1-Click Actions -->
    <div
      v-if="attachedVision && hasGeminiApiKey"
      class="shrink-0 border-t border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3.5 py-2.5 space-y-2"
    >
      <div class="flex items-center justify-between gap-2.5">
        <div class="flex items-center gap-2.5 min-w-0">
          <img
            :src="attachedVision.preview_data_url"
            alt="Pratinjau tangkapan layar Rainy Vision"
            class="h-10 w-14 shrink-0 rounded-[7px] border border-[var(--r-line-sky)] object-cover bg-white"
          />
          <div class="min-w-0">
            <div class="text-[11.5px] font-semibold text-[var(--r-ink)] truncate">
              Tangkapan layar terpasang
            </div>
            <div class="metric-num text-[10.5px] text-[var(--r-muted)]">
              {{ attachedVision.width }}x{{ attachedVision.height }} · {{ attachedVision.size_kb }} KB · RAM sementara
            </div>
          </div>
        </div>
        <button
          type="button"
          @click="clearAttachedVision"
          :disabled="streaming"
          class="r-icon-btn !h-6 !w-6 shrink-0"
          aria-label="Hapus lampiran tangkapan layar"
          title="Hapus lampiran"
        >
          <X class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
        </button>
      </div>

      <div class="flex flex-wrap gap-1">
        <button
          v-for="act in visionQuickActions"
          :key="act.label"
          type="button"
          :disabled="streaming"
          @click="sendMessage(act.prompt)"
          class="rounded-[6px] border border-[var(--r-line-sky)] bg-white px-2 py-1 text-[11px] font-semibold text-[var(--r-accent-ink)] transition-colors hover:bg-[var(--r-accent-tint)]"
        >
          {{ act.label }}
        </button>
      </div>
    </div>

    <!-- Pinned Bottom Composer -->
    <form
      class="shrink-0 border-t border-[var(--r-line)] bg-[var(--r-ground-bar)] px-3.5 py-3"
      @submit.prevent="onSubmitForm"
    >
      <div
        class="r-input flex items-end gap-1.5 rounded-[10px] px-2 py-1.5"
        :class="!hasGeminiApiKey ? 'opacity-60' : ''"
      >
        <button
          type="button"
          @click="showVisionMenu = !showVisionMenu"
          :disabled="!hasGeminiApiKey || streaming || capturingVision"
          class="r-icon-btn !h-7 !w-7 shrink-0"
          :class="{ 'is-active': showVisionMenu || Boolean(attachedVision) }"
          aria-label="Tanya Layar dengan Rainy Vision"
          title="Tanya Layar (Alt+Shift+S)"
        >
          <Loader2 v-if="capturingVision" class="h-3.5 w-3.5 animate-spin text-[var(--r-accent)]" aria-hidden="true" />
          <Camera v-else class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
        </button>

        <textarea
          ref="inputEl"
          v-model="draft"
          rows="1"
          :disabled="!hasGeminiApiKey || streaming"
          aria-label="Tulis pesan untuk Rainy"
          :placeholder="
            attachedVision
              ? 'Tanyakan tentang gambar ini atau klik aksi cepat di atas...'
              : hasGeminiApiKey
                ? 'Tulis pesan ke Rainy... (Enter untuk kirim)'
                : 'Atur Gemini API Key di atas untuk mulai chat'
          "
          class="rainy-scroll max-h-[88px] flex-1 resize-none bg-transparent py-1 text-[12.5px] leading-[1.4] text-[var(--r-ink)] placeholder:text-[var(--r-subtle)] focus:outline-none"
          @input="autoResize"
          @keydown="onComposerKeyDown"
          @paste="onComposerPaste"
        />

        <button
          v-if="streaming"
          type="button"
          @click="abortStream"
          class="r-btn r-btn-secondary h-7 w-7 shrink-0 !p-0"
          aria-label="Hentikan respons Rainy"
          title="Hentikan respons"
        >
          <Square class="h-3 w-3 fill-current text-[var(--r-ink)]" aria-hidden="true" />
        </button>
        <button
          v-else
          type="submit"
          :disabled="!hasGeminiApiKey || (!draft.trim() && !attachedVision)"
          class="r-btn r-btn-primary h-7 w-7 shrink-0 !p-0"
          aria-label="Kirim pesan"
          title="Kirim pesan (Enter)"
        >
          <ArrowUp class="h-3.5 w-3.5" :stroke-width="2.2" aria-hidden="true" />
        </button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  AlertCircle,
  AppWindow,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  Camera,
  Check,
  Copy,
  Crop,
  ImagePlus,
  Loader2,
  Settings,
  Square,
  Trash2,
  X,
} from 'lucide-vue-next'
import RainyMascot from './RainyMascot.vue'
import { useRainyApi } from '../composables/useRainyApi'

const props = defineProps({
  hasGeminiApiKey: {
    type: Boolean,
    default: false,
  },
  primaryModel: {
    type: String,
    default: 'gemini-3.5-flash-lite',
  },
  fallbackModel: {
    type: String,
    default: 'gemini-3.1-flash-lite',
  },
  focusSignal: {
    type: Number,
    default: 0,
  },
  prefillText: {
    type: String,
    default: '',
  },
  prefillSignal: {
    type: Number,
    default: 0,
  },
  incomingVision: {
    type: Object,
    default: null,
  },
  visionTriggerMode: {
    type: String,
    default: '',
  },
  visionTriggerSignal: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits([
  'todos-changed',
  'api-key-updated',
  'thinking-changed',
  'vision-busy-changed',
  'vision-consumed',
  'open-usage',
  'open-ai-settings',
])

const api = useRainyApi()

const visionQuickActions = [
  { label: 'Jelaskan ini', prompt: 'Jelaskan isi tangkapan layar ini secara ringkas dan jelas.' },
  { label: 'Terjemahkan ID', prompt: 'Terjemahkan teks di gambar ini ke Bahasa Indonesia yang natural.' },
  { label: 'Salin Teks (OCR)', prompt: 'Ekstrak dan tuliskan ulang seluruh teks yang terbaca di gambar ini dengan rapi.' },
  { label: 'Perbaiki Error', prompt: 'Analisis error atau masalah di gambar ini dan jelaskan langkah perbaikannya.' },
]

const quickPrompts = [
  'Cek suhu GPU, RAM, dan 3 proses terberat sekarang',
  'Bagaimana cuaca hari ini dan kapan sholat berikutnya?',
  'Ringkas berita teknologi Indonesia dan saham tech hari ini',
  'Tambahkan tugas review proyek jam 20:00 prioritas tinggi',
]

const scrollEl = ref(null)
const inputEl = ref(null)

const messages = ref([])
const loadingHistory = ref(false)
const draft = ref('')
const chatError = ref('')
const lastFailedPrompt = ref('')
const copiedMsgId = ref(null)

const apiKeyDraft = ref('')
const savingKey = ref(false)
const keyError = ref('')

const streaming = ref(false)
const pendingUserText = ref('')
const streamText = ref('')
const streamModel = ref('')
const activeStatusText = ref('Berpikir...')
const streamTools = ref([])

// Phase 5C: Rainy Vision attachment state
const showVisionMenu = ref(false)
const capturingVision = ref(false)
const attachedVision = ref(null)
const usageSummary = ref(null)

function formatCompactTokens(n) {
  const num = Number(n) || 0
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)} jt`
  if (num >= 1000) return `${(num / 1000).toFixed(1)} rb`
  return String(num)
}

async function loadUsageSummary() {
  try {
    const res = await api.getGeminiUsage()
    if (res && res.today) {
      usageSummary.value = res
    }
  } catch {
    // Keep resilient
  }
}

let activeAbortController = null

const activeModelLabel = computed(() => props.primaryModel || 'gemini-3.5-flash-lite')

function scrollToBottom() {
  nextTick(() => {
    const el = scrollEl.value
    if (el) {
      el.scrollTop = el.scrollHeight
    }
  })
}

function focusComposer() {
  nextTick(() => {
    if (props.hasGeminiApiKey && inputEl.value) {
      inputEl.value.focus()
    }
  })
}

function autoResize() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 88)}px`
}

function onComposerKeyDown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    onSubmitForm()
  }
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    const res = await api.getChatHistory(60)
    if (Array.isArray(res?.messages)) {
      messages.value = res.messages
    }
    scrollToBottom()
  } catch {
    // Keep resilient
  } finally {
    loadingHistory.value = false
  }
}

async function submitApiKey() {
  const clean = apiKeyDraft.value.trim()
  if (!clean || savingKey.value) return
  savingKey.value = true
  keyError.value = ''
  try {
    const res = await api.saveGeminiApiKey(clean, false)
    if (res?.saved && res?.has_gemini_api_key) {
      apiKeyDraft.value = ''
      emit('api-key-updated', {
        configured: true,
        status: res.api_key_status,
        keySource: res.key_source,
      })
      focusComposer()
    } else {
      keyError.value = res?.detail || 'API Key tidak valid.'
    }
  } catch (err) {
    keyError.value = err?.message || 'Gagal menyimpan API Key.'
  } finally {
    savingKey.value = false
  }
}

async function copyMessage(msg) {
  const text = String(msg?.content || '')
  if (!text) return
  try {
    await api.copyTextToClipboard(text)
  } catch {
    try {
      await navigator.clipboard.writeText(text)
    } catch {
      // Ignore clipboard permission fallback
    }
  }
  copiedMsgId.value = msg.id
  window.setTimeout(() => {
    if (copiedMsgId.value === msg.id) copiedMsgId.value = null
  }, 1800)
}

function retryLastFailed() {
  const prompt = (lastFailedPrompt.value || draft.value || '').trim()
  if (!prompt || streaming.value) return
  draft.value = ''
  nextTick(autoResize)
  sendMessage(prompt)
}

async function captureScreen(mode = 'region') {
  if (capturingVision.value || streaming.value) return
  showVisionMenu.value = false
  chatError.value = ''
  capturingVision.value = true
  emit('vision-busy-changed', true)
  try {
    const res = await api.captureVision(mode)
    if (res?.cancelled) {
      return
    }
    if (res?.ok && res.token) {
      if (attachedVision.value?.token) {
        api.deleteVision(attachedVision.value.token).catch(() => {})
      }
      attachedVision.value = res
      focusComposer()
    } else {
      chatError.value = res?.error || 'Gagal menangkap layar.'
    }
  } catch (err) {
    chatError.value = err?.message || 'Gagal menjalankan Rainy Vision.'
  } finally {
    capturingVision.value = false
    window.setTimeout(() => {
      emit('vision-busy-changed', false)
    }, 320)
  }
}

async function clearAttachedVision() {
  const tok = attachedVision.value?.token
  attachedVision.value = null
  if (tok) {
    api.deleteVision(tok).catch(() => {})
  }
}

function onComposerPaste(e) {
  const items = e?.clipboardData?.items
  if (!items || !props.hasGeminiApiKey || streaming.value) return
  for (const item of items) {
    if (item.type && item.type.startsWith('image/')) {
      e.preventDefault()
      captureScreen('clipboard')
      return
    }
  }
}

function onSubmitForm() {
  const text = draft.value.trim()
  if ((!text && !attachedVision.value) || streaming.value || !props.hasGeminiApiKey) return
  draft.value = ''
  nextTick(autoResize)
  sendMessage(text || 'Jelaskan isi tangkapan layar ini secara ringkas dan jelas.')
}

async function sendMessage(text) {
  const visionSnapshot = attachedVision.value
  const clean = (text || '').trim() || (visionSnapshot ? 'Jelaskan isi tangkapan layar ini secara ringkas dan jelas.' : '')
  if (!clean || streaming.value || !props.hasGeminiApiKey) return

  const imageToken = visionSnapshot?.token || null
  attachedVision.value = null
  showVisionMenu.value = false

  chatError.value = ''
  streaming.value = true
  pendingUserText.value = imageToken ? `[Tanya Layar] ${clean}` : clean
  streamText.value = ''
  streamModel.value = props.primaryModel || ''
  activeStatusText.value = imageToken ? 'Menganalisis tangkapan layar...' : 'Berpikir...'
  streamTools.value = []

  emit('thinking-changed', true)
  scrollToBottom()

  activeAbortController = new AbortController()
  let receivedDone = false

  try {
    await api.streamChat(
      clean,
      {
        onStatus: (p) => {
          if (p?.model) streamModel.value = p.model
          if (p?.phase === 'fallback') streamTools.value = []
          activeStatusText.value = p?.detail || 'Berpikir...'
        },
        onToolStart: (p) => {
          activeStatusText.value = p?.running_label || `Menjalankan ${p?.label || p?.name}...`
          streamTools.value.push({
            name: p?.name,
            label: p?.label || p?.name,
            running: true,
            ok: true,
          })
          scrollToBottom()
        },
        onToolDone: (p) => {
          for (let i = streamTools.value.length - 1; i >= 0; i--) {
            if (streamTools.value[i].name === p?.name && streamTools.value[i].running) {
              streamTools.value[i].running = false
              streamTools.value[i].ok = p?.ok !== false
              break
            }
          }
          activeStatusText.value = 'Menyusun jawaban...'
        },
        onToken: (p) => {
          if (p?.text) {
            streamText.value += p.text
            scrollToBottom()
          }
        },
        onDone: (p) => {
          receivedDone = true
          lastFailedPrompt.value = ''
          if (p?.user_message) messages.value.push(p.user_message)
          if (p?.assistant_message) messages.value.push(p.assistant_message)
          if (p?.usage_summary) usageSummary.value = p.usage_summary
          if (p?.todos_changed) {
            emit('todos-changed')
          }
          scrollToBottom()
        },
        onError: (p) => {
          chatError.value = p?.detail || 'Gagal memproses respons Gemini.'
          lastFailedPrompt.value = clean
          if (!draft.value.trim()) {
            draft.value = clean
          }
          if (visionSnapshot && p?.code !== 'vision_expired') {
            attachedVision.value = visionSnapshot
          }
        },
      },
      activeAbortController.signal,
      imageToken,
    )

    if (!receivedDone && !chatError.value && streamText.value.trim()) {
      await loadHistory()
    }
  } catch (err) {
    if (err?.name !== 'AbortError') {
      chatError.value = err?.message || 'Koneksi streaming terputus.'
      lastFailedPrompt.value = clean
      if (!draft.value.trim()) {
        draft.value = clean
      }
    }
  } finally {
    activeAbortController = null
    streaming.value = false
    pendingUserText.value = ''
    streamText.value = ''
    streamTools.value = []
    emit('thinking-changed', false)
    scrollToBottom()
    focusComposer()
  }
}

function abortStream() {
  if (activeAbortController) {
    activeAbortController.abort()
  }
}

async function clearHistory() {
  if (streaming.value) return
  try {
    await api.clearChatHistory()
    messages.value = []
    chatError.value = ''
    focusComposer()
  } catch {
    // Ignore errors
  }
}

async function openExternal(url) {
  if (!url) return
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

function onThreadClick(e) {
  const link = e.target?.closest?.('a[data-external-url]')
  if (link) {
    e.preventDefault()
    openExternal(link.getAttribute('data-external-url'))
  }
}

function escapeHtml(raw) {
  return String(raw || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function formatInlineMarkdown(escaped) {
  let out = escaped
  // Markdown links [label](https://...)
  out = out.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" data-external-url="$2" class="text-[var(--r-accent)] hover:underline">$1</a>',
  )
  // Inline code `...`
  out = out.replace(
    /`([^`]+)`/g,
    '<code class="metric-num rounded-[4px] bg-[var(--r-surface-active)] px-1 py-[0.5px] text-[11.5px] text-[var(--r-ink)]">$1</code>',
  )
  // Bold **...**
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-[var(--r-ink)]">$1</strong>')
  // Italic *...*
  out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
  return out
}

function renderSafeMarkdown(rawText) {
  const lines = escapeHtml(rawText).split(/\r?\n/)
  const html = []
  let inList = false

  const closeList = () => {
    if (inList) {
      html.push('</ul>')
      inList = false
    }
  }

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed) {
      closeList()
      continue
    }

    const bulletMatch = trimmed.match(/^[-*•]\s+(.*)$/)
    const orderedMatch = trimmed.match(/^\d+\.\s+(.*)$/)

    if (bulletMatch || orderedMatch) {
      if (!inList) {
        html.push('<ul class="my-1.5 space-y-1 pl-4 list-disc">')
        inList = true
      }
      const itemText = bulletMatch ? bulletMatch[1] : orderedMatch[1]
      html.push(`<li>${formatInlineMarkdown(itemText)}</li>`)
      continue
    }

    closeList()

    const headingMatch = trimmed.match(/^#{1,3}\s+(.*)$/)
    if (headingMatch) {
      html.push(
        `<div class="mt-2 mb-1 text-[12.5px] font-semibold text-[var(--r-ink)]">${formatInlineMarkdown(headingMatch[1])}</div>`,
      )
      continue
    }

    html.push(`<p class="my-1 first:mt-0 last:mb-0">${formatInlineMarkdown(trimmed)}</p>`)
  }

  closeList()
  return html.join('')
}

watch(
  () => props.focusSignal,
  () => {
    focusComposer()
  },
)

watch(
  () => props.hasGeminiApiKey,
  (ok) => {
    if (ok) focusComposer()
  },
)

watch(
  () => props.prefillSignal,
  () => {
    if (props.prefillText) {
      draft.value = props.prefillText
      nextTick(() => {
        autoResize()
        focusComposer()
      })
    }
  },
)

watch(
  () => props.incomingVision,
  (val) => {
    if (val && val.token) {
      attachedVision.value = val
      showVisionMenu.value = false
      emit('vision-consumed')
      focusComposer()
    }
  },
  { immediate: true },
)

watch(
  () => props.visionTriggerSignal,
  () => {
    if (props.visionTriggerMode) {
      captureScreen(props.visionTriggerMode)
    }
  },
)

onMounted(() => {
  loadHistory()
  if (props.hasGeminiApiKey) {
    loadUsageSummary()
  }
  if (props.prefillText && !draft.value) {
    draft.value = props.prefillText
    nextTick(autoResize)
  }
  focusComposer()
})

onBeforeUnmount(() => {
  if (activeAbortController) {
    activeAbortController.abort()
  }
})
</script>
