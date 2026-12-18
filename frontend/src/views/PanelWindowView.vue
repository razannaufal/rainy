<template>
  <div class="h-screen w-screen bg-transparent overflow-hidden">
    <div class="r-shell flex h-full w-full flex-col overflow-hidden">
      <!-- Crisp Native Utility Header (46px) -->
      <header
        class="flex h-[46px] shrink-0 items-center justify-between gap-2 bg-[var(--r-ground-bar)] px-3.5"
        :class="showSettings ? 'border-b border-[var(--r-line)]' : ''"
      >
        <div class="flex items-center gap-2 min-w-0">
          <RainyMascot :state="mascotState" :size="26" :interactive="false" :mini="true" />
          <h1 class="text-[14.5px] font-bold tracking-[-0.025em] text-[var(--r-ink)] leading-none">
            Rainy
          </h1>
          <span
            class="h-1.5 w-1.5 shrink-0 rounded-full"
            :class="backendOnline ? 'bg-[#166534]' : 'bg-[#b91c1c]'"
            :title="backendOnline ? 'Layanan lokal aktif (127.0.0.1:8765)' : 'Layanan lokal offline'"
            aria-hidden="true"
          />
        </div>

        <div class="flex items-center gap-1">
          <!-- Active Pomodoro indicator OR active Music pill OR quiet live readout -->
          <button
            v-if="focusTimer.isRunning.value"
            type="button"
            @click="openTasksTab"
            class="metric-num mr-1 inline-flex h-6 items-center gap-1.5 rounded-[6px] border border-[var(--r-blush-border)] bg-[var(--r-blush-tint)] px-2 text-[11.5px] font-semibold text-[var(--r-blush)] transition-colors hover:bg-[#fae2dc]"
            title="Timer Pomodoro aktif, klik untuk buka Tasks"
            aria-label="Timer Pomodoro aktif, buka tab Tasks"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-[var(--r-blush)]" aria-hidden="true" />
            <span>{{ focusTimer.formattedTime.value }}</span>
          </button>
          <button
            v-else-if="musicPlayer.isPlaying.value && musicPlayer.currentTrack.value?.title && activeTab !== 'music'"
            type="button"
            @click="openMusicTab"
            class="mr-1 inline-flex h-6 max-w-[138px] items-center gap-1.5 rounded-[6px] border border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] px-2 text-[11px] font-semibold text-[var(--r-accent-ink)] transition-colors hover:bg-[#cdeafd]"
            :title="`Sedang diputar: ${musicPlayer.currentTrack.value.title}, klik untuk buka Music`"
            :aria-label="`Sedang diputar ${musicPlayer.currentTrack.value.title}, buka tab Music`"
          >
            <Music2 class="h-3 w-3 shrink-0" :stroke-width="2" aria-hidden="true" />
            <span class="truncate">{{ musicPlayer.currentTrack.value.title }}</span>
          </button>
          <span
            v-else
            class="metric-num mr-1.5 text-[11.5px] font-medium text-[var(--r-muted)]"
            title="Ringkasan langsung"
          >
            {{ topPillText }}
          </span>

          <!-- Command Palette Trigger (Ctrl+K) -->
          <button
            type="button"
            @click="showPalette = !showPalette"
            class="r-icon-btn"
            :class="{ 'is-active': showPalette }"
            aria-label="Buka Command Palette (Ctrl+K)"
            title="Pencarian cepat, kalkulator & launcher (Ctrl+K)"
          >
            <Search class="h-[15px] w-[15px]" :stroke-width="1.8" aria-hidden="true" />
          </button>

          <!-- Show / Hide Floating Mascot -->
          <button
            type="button"
            @click="toggleMascotVisible"
            class="r-icon-btn"
            :class="{ 'is-active': !windowState.mascot_visible }"
            :aria-label="windowState.mascot_visible ? 'Sembunyikan maskot Rainy' : 'Tampilkan kembali maskot Rainy'"
            :title="
              windowState.mascot_visible
                ? 'Sembunyikan maskot Rainy (tetap bisa dipanggil lewat Alt+Space atau Tray)'
                : 'Tampilkan kembali maskot Rainy'
            "
          >
            <EyeOff v-if="windowState.mascot_visible" class="h-[15px] w-[15px]" :stroke-width="1.75" aria-hidden="true" />
            <Eye v-else class="h-[15px] w-[15px]" :stroke-width="1.75" aria-hidden="true" />
          </button>

          <!-- Pin Window -->
          <button
            type="button"
            @click="togglePin"
            class="r-icon-btn"
            :class="{ 'is-active': settings.panel_pinned }"
            :aria-label="settings.panel_pinned ? 'Lepas pin panel' : 'Pin panel agar tetap terbuka'"
            :title="settings.panel_pinned ? 'Lepas pin panel' : 'Pin panel agar tetap terbuka'"
          >
            <Pin class="h-[15px] w-[15px]" :stroke-width="1.75" aria-hidden="true" />
          </button>

          <!-- Settings Toggle -->
          <button
            type="button"
            @click="showSettings = !showSettings"
            class="r-icon-btn"
            :class="{ 'is-active': showSettings }"
            :aria-label="showSettings ? 'Tutup pengaturan' : 'Buka pengaturan'"
            title="Pengaturan"
          >
            <Settings class="h-[15px] w-[15px]" :stroke-width="1.75" aria-hidden="true" />
          </button>

          <!-- Close Panel (Esc) -->
          <button
            type="button"
            @click="closePanel"
            class="r-icon-btn"
            aria-label="Tutup panel"
            title="Tutup panel (Esc)"
          >
            <X class="h-[15px] w-[15px]" :stroke-width="1.75" aria-hidden="true" />
          </button>
        </div>
      </header>

      <!-- Editorial Underline Tab Bar -->
      <nav
        v-if="!showSettings"
        class="flex h-[39px] shrink-0 items-stretch border-b border-[var(--r-line)] bg-[var(--r-ground-bar)] px-2"
        aria-label="Navigasi Rainy"
        role="tablist"
      >
        <button
          v-for="tab in visibleTabs"
          :key="tab.id"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.id"
          @click="activeTab = tab.id"
          class="relative flex flex-1 items-center justify-center gap-1 text-[12px] font-semibold transition-colors duration-150"
          :class="
            activeTab === tab.id
              ? 'text-[var(--r-ink)]'
              : 'text-[var(--r-muted)] hover:text-[var(--r-ink)]'
          "
        >
          <component
            :is="tab.icon"
            class="h-[13.5px] w-[13.5px] shrink-0"
            :class="activeTab === tab.id ? 'text-[var(--r-accent)]' : ''"
            :stroke-width="activeTab === tab.id ? 2.1 : 1.75"
            aria-hidden="true"
          />
          <span>{{ tab.label }}</span>
          <span
            v-if="tab.id === 'music' && musicPlayer.isPlaying.value"
            class="h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--r-blush)]"
            aria-hidden="true"
          />
          <span
            v-if="tab.id === 'tasks' && activeTodos > 0"
            class="metric-num rounded-[4px] px-1 py-[1px] text-[10px] font-semibold leading-tight"
            :class="
              activeTab === 'tasks'
                ? 'bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]'
                : 'bg-[var(--r-surface-active)] text-[var(--r-muted)]'
            "
          >
            {{ activeTodos }}
          </span>
          <span
            v-if="activeTab === tab.id"
            class="absolute right-1.5 bottom-0 left-1.5 h-[2px] rounded-full bg-[var(--r-accent)]"
          />
        </button>
      </nav>

      <!-- Settings Back Bar -->
      <div
        v-else
        class="flex h-[39px] shrink-0 items-center justify-between border-b border-[var(--r-line)] bg-[var(--r-ground-bar)] px-3.5"
      >
        <button
          type="button"
          @click="showSettings = false"
          class="r-btn r-btn-quiet h-7 px-2 -ml-2 text-[12.5px] text-[var(--r-ink)]"
        >
          <ArrowLeft class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
          <span>Kembali</span>
        </button>
        <span class="text-[12px] font-semibold text-[var(--r-muted)]">Pengaturan</span>
      </div>

      <!-- Backend Offline / Reconnecting Strip -->
      <div
        v-if="!backendOnline"
        role="alert"
        class="flex shrink-0 items-center justify-between gap-2 border-b border-[rgba(185,28,28,0.2)] bg-[var(--r-bad-bg)] px-3.5 py-1.5 text-[11.5px] text-[var(--r-bad)]"
      >
        <span class="truncate">Backend lokal terputus, mencoba terhubung ulang...</span>
        <button
          type="button"
          @click="retryBackendConnection"
          class="shrink-0 font-semibold underline"
        >
          Coba lagi
        </button>
      </div>

      <!-- Main Body (Chat & Music own their own scroll + pinned chrome) -->
      <main
        class="flex-1 min-h-0"
        :class="
          !showSettings && (activeTab === 'chat' || activeTab === 'music')
            ? 'flex flex-col overflow-hidden'
            : 'rainy-scroll overflow-y-auto px-3.5 py-3'
        "
      >
        <!-- Settings Screen -->
        <SettingsView
          v-if="showSettings"
          :settings="settings"
          :window-state="windowState"
          :current-state="mascotState"
          :active-override="settings.state_override || ''"
          :has-gemini-api-key="hasGeminiApiKey"
          :has-openai-api-key="hasOpenaiApiKey"
          :api-key-status="apiKeyStatus"
          :key-source="keySource"
          :recommended-models="recommendedModels"
          :hotkey-presets="hotkeyPresets"
          :hotkey-status="hotkeyStatus"
          :accent-colors="accentColors"
          :watchlist-presets="watchlistPresets"
          :ai-personas="aiPersonas"
          :ai-tools-catalog="aiToolsCatalog"
          :focus-section="settingsFocusSection"
          :app-version="appVersion"
          :rainy-rss-mb="rainyRssMb"
          @select-state="onSelectMascotState"
          @update-setting="onUpdateSetting"
          @settings-synced="onSettingsSynced"
          @reset-mascot="onResetMascot"
          @toggle-mascot-visible="onSetMascotVisible"
          @dock-mascot="onDockMascot"
          @api-key-updated="onApiKeyUpdated"
          @openai-key-updated="onOpenaiKeyUpdated"
          @open-shortcuts="showShortcuts = true"
        />

        <!-- Tab 1: Home (Live Dashboard) -->
        <div v-else-if="activeTab === 'home'" class="r-view-enter space-y-3">
          <AmbientCard
            v-if="homeWidgets.ambient"
            :mascot="telemetry.mascot"
            :weather="telemetry.weather"
            :prayer="telemetry.prayer"
            :city="settings.city"
            :show-processes="showProcesses"
            :refreshing-ambient="refreshingAmbient"
            :refresh-cooldown="ambientCooldownActive"
            @toggle-processes="toggleProcesses"
            @refresh-ambient="refreshAmbient"
            @open-location-settings="openSettingsAt('location')"
          />

          <DailyBriefingCard
            v-if="homeWidgets.briefing"
            :has-gemini-api-key="aiReady"
            :expand-signal="briefingExpandSignal"
            @ask-ai-briefing="onAskAiBriefing"
            @open-tasks="openTasksTab"
          />

          <HardwareGrid
            v-if="homeWidgets.hardware"
            :telemetry="telemetry"
            :show-processes="showProcesses"
            :speedtest-running="speedtestRunning"
            :speedtest-result="speedtestResult"
            :speedtest-error="speedtestError"
            @run-speedtest="runSpeedtest"
            @cancel-speedtest="cancelSpeedtest"
            @dismiss-speedtest="dismissSpeedtest"
          />

          <section
            v-if="!homeWidgets.ambient && !homeWidgets.briefing && !homeWidgets.hardware"
            class="r-surface p-5 text-center space-y-2"
          >
            <p class="text-[13px] font-semibold text-[var(--r-ink)]">Semua widget Home sedang disembunyikan</p>
            <p class="text-[11.5px] text-[var(--r-muted)]">Aktifkan kembali kartu cuaca, ringkasan, atau telemetri di Pengaturan Tampilan.</p>
            <button
              type="button"
              @click="openSettingsAt('appearance')"
              class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]"
            >
              Atur Widget Home
            </button>
          </section>
        </div>

        <!-- Tab 2: AI Agent Chat (Gemini / Ollama / OpenAI-Compatible) -->
        <ChatView
          v-else-if="activeTab === 'chat'"
          class="r-view-enter"
          :has-gemini-api-key="aiReady"
          :primary-model="activeChatModelLabel"
          :fallback-model="settings.fallback_model || 'gemini-3.1-flash-lite'"
          :focus-signal="chatFocusSignal"
          :prefill-text="chatPrefillText"
          :prefill-signal="chatPrefillSignal"
          :incoming-vision="incomingVision"
          :vision-trigger-mode="visionTriggerMode"
          :vision-trigger-signal="visionTriggerSignal"
          @todos-changed="onAgentTodosChanged"
          @api-key-updated="onApiKeyUpdated"
          @thinking-changed="onAgentThinkingChanged"
          @vision-busy-changed="visionBusy = $event"
          @vision-consumed="incomingVision = null"
          @open-usage="openSettingsAt('ai')"
          @open-ai-settings="openSettingsAt('ai')"
        />

        <!-- Tab 3: Music Player, Synced Lyrics, Artist & Ambient Soundscape -->
        <MusicView
          v-else-if="activeTab === 'music'"
          class="r-view-enter"
          :requested-sub-tab="musicSubTabRequest"
          :sub-tab-signal="musicSubTabSignal"
          :floating-lyrics-enabled="Boolean(settings.floating_lyrics_enabled)"
          @toggle-floating-lyrics="onToggleFloatingLyrics"
        />

        <!-- Tab 4: Tasks, Smart Clipboard & Quick Scratchpad -->
        <TasksView
          v-else-if="activeTab === 'tasks'"
          class="r-view-enter"
          :requested-sub-tab="tasksSubTabRequest"
          :sub-tab-signal="tasksSubTabSignal"
          @todos-changed="onTodosChanged"
          @ask-rainy="onAskRainyFromClipboard"
        />

        <!-- Tab 5: Watchlist & Berita RSS -->
        <NewsView
          v-else-if="activeTab === 'news'"
          class="r-view-enter"
          @open-content-settings="openSettingsAt('content')"
        />
      </main>

      <!-- Minimal Status Footer (30px) -->
      <footer
        class="flex h-[30px] shrink-0 items-center justify-between border-t border-[var(--r-line)] bg-[var(--r-ground-bar)] px-3.5 text-[11px] text-[var(--r-muted)]"
      >
        <div class="flex items-center gap-1 truncate">
          <button
            type="button"
            @click="openSettingsAt('location')"
            class="truncate font-medium transition-colors hover:text-[var(--r-accent-ink)] hover:underline"
            title="Klik untuk mengubah kota cuaca dan jadwal sholat"
          >
            {{ settings.city || 'Jakarta' }}
          </button>
          <template v-if="lastUpdatedLabel">
            <span aria-hidden="true">·</span>
            <span class="metric-num shrink-0">{{ lastUpdatedLabel }}</span>
          </template>
        </div>
        <button
          type="button"
          @click="showShortcuts = true"
          class="flex items-center gap-1 shrink-0 rounded-[6px] px-1 py-0.5 transition-colors hover:bg-[var(--r-surface-active)]"
          aria-label="Buka panduan seluruh shortcut Rainy"
          title="Klik untuk melihat seluruh panduan shortcut (?)"
        >
          <kbd class="r-kbd">Ctrl+K</kbd>
          <kbd class="r-kbd">{{ activeHotkeyCompact }}</kbd>
          <kbd class="r-kbd !text-[var(--r-accent-ink)] !border-[var(--r-accent-border)] !bg-[var(--r-surface-sky)]">?</kbd>
        </button>
      </footer>

      <!-- Phase 5A: Command Palette Overlay (Ctrl+K) -->
      <CommandPalette
        v-if="showPalette"
        @close="showPalette = false"
        @run-command="onRunPaletteCommand"
        @run-macro="onRunMacro"
      />

      <!-- Interactive Shortcut Guide Modal (?) -->
      <ShortcutGuideModal
        v-if="showShortcuts"
        :main-hotkey-keys="hotkeyStatus?.main?.keys || ['Alt', 'Space']"
        @close="showShortcuts = false"
        @open-palette="openPaletteFromGuide"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  ArrowLeft,
  CheckSquare,
  Eye,
  EyeOff,
  LayoutGrid,
  MessageCircle,
  Music2,
  Newspaper,
  Pin,
  Search,
  Settings,
  X,
} from 'lucide-vue-next'
import AmbientCard from '../components/AmbientCard.vue'
import ChatView from '../components/ChatView.vue'
import CommandPalette from '../components/CommandPalette.vue'
import DailyBriefingCard from '../components/DailyBriefingCard.vue'
import HardwareGrid from '../components/HardwareGrid.vue'
import MusicView from '../components/MusicView.vue'
import NewsView from '../components/NewsView.vue'
import RainyMascot from '../components/RainyMascot.vue'
import SettingsView from '../components/SettingsView.vue'
import ShortcutGuideModal from '../components/ShortcutGuideModal.vue'
import TasksView from '../components/TasksView.vue'
import { useFocusTimer } from '../composables/useFocusTimer'
import { useMusicPlayer } from '../composables/useMusicPlayer'
import { getPywebviewApi, useRainyApi } from '../composables/useRainyApi'
import { useSoundscape } from '../composables/useSoundscape'
import { useTheme } from '../composables/useTheme'

const TELEMETRY_POLL_MS = 2000

const api = useRainyApi()
const focusTimer = useFocusTimer()
const musicPlayer = useMusicPlayer()
const soundscape = useSoundscape()
const theme = useTheme()

const tabs = [
  { id: 'home', label: 'Home', icon: LayoutGrid },
  { id: 'chat', label: 'Chat', icon: MessageCircle },
  { id: 'music', label: 'Music', icon: Music2 },
  { id: 'tasks', label: 'Tasks', icon: CheckSquare },
  { id: 'news', label: 'News', icon: Newspaper },
]

const activeTab = ref('home')
const showSettings = ref(false)
const settingsFocusSection = ref('')
const showPalette = ref(false)
const showShortcuts = ref(false)
const showProcesses = ref(false)
const backendOnline = ref(true)
const lastUpdatedLabel = ref('')
const refreshingAmbient = ref(false)
const ambientCooldownActive = ref(false)
const activeTodos = ref(0)
const hasGeminiApiKey = ref(false)
const hasOpenaiApiKey = ref(false)
const aiReadyServer = ref(null)
const apiKeyStatus = ref({ status: 'empty', label: 'Belum Diisi', detail: '' })
const keySource = ref('none')
const recommendedModels = ref([])
const hotkeyPresets = ref([])
const accentColors = ref([])
const watchlistPresets = ref({})
const aiPersonas = ref([])
const aiToolsCatalog = ref([])
const hotkeyStatus = ref({
  main: { preset: 'alt+space', label: 'Alt + Space', keys: ['Alt', 'Space'], active: false, conflict: false, error: '' },
  vision: { label: 'Alt + Shift + S', active: false, conflict: false, error: '' },
})
const appVersion = ref('0.1-beta')
const rainyRssMb = ref(0)
const chatFocusSignal = ref(0)
const agentThinkingLocal = ref(false)
const visionBusy = ref(false)

// Phase 5 cross-tab handoff refs
const chatPrefillText = ref('')
const chatPrefillSignal = ref(0)
const incomingVision = ref(null)
const visionTriggerMode = ref('')
const visionTriggerSignal = ref(0)
const tasksSubTabRequest = ref('todos')
const tasksSubTabSignal = ref(0)
const musicSubTabRequest = ref('')
const musicSubTabSignal = ref(0)
const briefingExpandSignal = ref(0)

const speedtestRunning = ref(false)
const speedtestResult = ref(null)
const speedtestError = ref('')
const speedtestDismissed = ref(false)

const telemetry = ref({
  cpu: {},
  ram: {},
  gpu: {},
  battery: {},
  disks: [],
  network: {},
  weather: null,
  prayer: null,
  last_speedtest: null,
  active_todos: 0,
  mascot: { state: 'normal', reason: '', is_override: false },
})

const settings = ref({
  city: 'Jakarta',
  always_on_top: true,
  panel_pinned: false,
  auto_start: false,
  mascot_x: null,
  mascot_y: null,
  mascot_dock_edge: '',
  primary_model: 'gemini-3.5-flash-lite',
  fallback_model: 'gemini-3.1-flash-lite',
  global_hotkey: 'alt+space',
  state_override: '',
  care_prayer_enabled: true,
  care_eye_break_minutes: 0,
  care_hardware_enabled: true,
  care_fullscreen_quiet: true,
  floating_lyrics_enabled: false,
  theme_mode: 'light',
  accent_color: 'cerulean',
  panel_size: 'default',
  hidden_tabs: [],
  home_widgets: { ambient: true, briefing: true, hardware: true },
  stock_watchlist: [],
  custom_rss_feeds: [],
  include_default_rss: true,
  pomodoro_focus_min: 25,
  pomodoro_short_min: 5,
  pomodoro_long_min: 15,
  threshold_cpu_temp: 85,
  threshold_gpu_temp: 80,
  threshold_ram_percent: 92,
  threshold_battery_low: 20,
  custom_sound_presets: [],
  ai_provider: 'gemini',
  ollama_base_url: 'http://127.0.0.1:11434',
  ollama_model: 'llama3.2',
  openai_base_url: 'https://api.openai.com/v1',
  openai_model: 'gpt-4o-mini',
  ai_persona_preset: 'default',
  ai_custom_prompt: '',
  ai_language: 'id',
  ai_disabled_tools: [],
  custom_macros: [],
})

const visibleTabs = computed(() => {
  const hidden = new Set(Array.isArray(settings.value.hidden_tabs) ? settings.value.hidden_tabs : [])
  return tabs.filter((t) => t.id === 'home' || !hidden.has(t.id))
})

const homeWidgets = computed(() => {
  const hw = settings.value.home_widgets
  if (!hw || typeof hw !== 'object') return { ambient: true, briefing: true, hardware: true }
  return {
    ambient: hw.ambient !== false,
    briefing: hw.briefing !== false,
    hardware: hw.hardware !== false,
  }
})

const aiReady = computed(() => {
  if (typeof aiReadyServer.value === 'boolean') return aiReadyServer.value
  const prov = settings.value.ai_provider || 'gemini'
  if (prov === 'ollama') return true
  if (prov === 'openai_compat') return hasOpenaiApiKey.value
  return hasGeminiApiKey.value
})

const activeChatModelLabel = computed(() => {
  const prov = settings.value.ai_provider || 'gemini'
  if (prov === 'ollama') return `ollama/${settings.value.ollama_model || 'llama3.2'}`
  if (prov === 'openai_compat') return settings.value.openai_model || 'gpt-4o-mini'
  return settings.value.primary_model || 'gemini-3.5-flash-lite'
})

const windowState = ref({
  mascot_visible: true,
  dock_edge: '',
  always_on_top: true,
  panel_pinned: false,
})

const mascotState = computed(() =>
  agentThinkingLocal.value ? 'thinking' : telemetry.value?.mascot?.state || 'normal',
)

const activeHotkeyCompact = computed(() => {
  const raw = hotkeyStatus.value?.main?.label || 'Alt + Space'
  return raw.replace(/\s*\+\s*/g, '+')
})

const topPillText = computed(() => {
  const weather = telemetry.value?.weather
  if (weather?.available && weather.temp_c !== null && weather.temp_c !== undefined) {
    return `${Math.round(weather.temp_c)}°C`
  }
  const gpu = telemetry.value?.gpu
  const cpu = telemetry.value?.cpu
  if (gpu?.available && gpu?.temp_c !== null && gpu?.temp_c !== undefined) {
    return `GPU ${Math.round(gpu.temp_c)}°C`
  }
  if (cpu?.percent !== null && cpu?.percent !== undefined) {
    return `CPU ${Math.round(cpu.percent)}%`
  }
  return ''
})

let pollTimer = null
let ambientCooldownTimer = null
let speedtestAbortCtrl = null
let panelIsVisible = true

async function fetchTelemetry() {
  try {
    const data = await api.getTelemetry(showProcesses.value)
    telemetry.value = data
    if (typeof data?.active_todos === 'number') {
      activeTodos.value = data.active_todos
    }
    if (data?.last_speedtest && !speedtestDismissed.value && !speedtestResult.value) {
      speedtestResult.value = data.last_speedtest
    }
    backendOnline.value = true
    const now = new Date()
    lastUpdatedLabel.value = now.toLocaleTimeString('id-ID', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    backendOnline.value = false
  }
}

function openSettingsAt(section = '') {
  settingsFocusSection.value = section
  showSettings.value = true
}

async function refreshAmbient() {
  if (refreshingAmbient.value || ambientCooldownActive.value) return
  refreshingAmbient.value = true
  ambientCooldownActive.value = true
  if (ambientCooldownTimer !== null) {
    window.clearTimeout(ambientCooldownTimer)
  }
  ambientCooldownTimer = window.setTimeout(() => {
    ambientCooldownActive.value = false
    ambientCooldownTimer = null
  }, 4000)
  try {
    const [w, p] = await Promise.all([
      api.getWeather(true).catch(() => null),
      api.getPrayer(true).catch(() => null),
    ])
    if (w) telemetry.value = { ...telemetry.value, weather: w }
    if (p) telemetry.value = { ...telemetry.value, prayer: p }
    await fetchTelemetry()
  } finally {
    refreshingAmbient.value = false
  }
}

async function runSpeedtest() {
  if (speedtestRunning.value) return
  speedtestRunning.value = true
  speedtestError.value = ''
  speedtestDismissed.value = false
  speedtestAbortCtrl = new AbortController()
  try {
    const res = await api.runSpeedtest(speedtestAbortCtrl.signal)
    if (res?.ok) {
      speedtestResult.value = res
    } else if (res?.cancelled) {
      speedtestError.value = 'Speedtest dibatalkan.'
    } else {
      speedtestError.value = res?.error || 'Speedtest gagal dijalankan.'
    }
  } catch (err) {
    if (err?.name === 'AbortError') {
      speedtestError.value = 'Speedtest dibatalkan.'
    } else {
      speedtestError.value = 'Tidak dapat terhubung ke server Cloudflare Speedtest.'
    }
  } finally {
    speedtestAbortCtrl = null
    speedtestRunning.value = false
  }
}

async function cancelSpeedtest() {
  if (!speedtestRunning.value) return
  if (speedtestAbortCtrl) {
    speedtestAbortCtrl.abort()
  }
  api.cancelSpeedtest().catch(() => {})
}

function dismissSpeedtest() {
  speedtestResult.value = null
  speedtestError.value = ''
  speedtestDismissed.value = true
}

function onTodosChanged(activeCount) {
  if (typeof activeCount === 'number') {
    activeTodos.value = activeCount
  }
}

function onAgentTodosChanged() {
  fetchTelemetry()
}

function onApiKeyUpdated(payload) {
  if (typeof payload === 'boolean') {
    hasGeminiApiKey.value = payload
  } else if (payload && typeof payload === 'object') {
    hasGeminiApiKey.value = Boolean(payload.configured)
    if (payload.status) apiKeyStatus.value = payload.status
    if (payload.keySource) keySource.value = payload.keySource
  }
  if ((settings.value.ai_provider || 'gemini') === 'gemini') {
    aiReadyServer.value = hasGeminiApiKey.value
  }
}

function onOpenaiKeyUpdated(res) {
  if (typeof res?.has_openai_api_key === 'boolean') {
    hasOpenaiApiKey.value = res.has_openai_api_key
  }
  if (typeof res?.ai_ready === 'boolean') {
    aiReadyServer.value = res.ai_ready
  }
}

function onAgentThinkingChanged(thinking) {
  agentThinkingLocal.value = Boolean(thinking)
  if (!thinking) {
    fetchTelemetry()
  }
}

async function retryBackendConnection() {
  await Promise.all([fetchSettings(), fetchTelemetry()])
}

function openTasksTab() {
  showSettings.value = false
  activeTab.value = 'tasks'
}

function openMusicTab(subTab = '') {
  showSettings.value = false
  activeTab.value = 'music'
  if (subTab) {
    musicSubTabRequest.value = subTab
    musicSubTabSignal.value += 1
  }
}

function onToggleFloatingLyrics() {
  onUpdateSetting({ floating_lyrics_enabled: !settings.value.floating_lyrics_enabled })
}

function onAskAiBriefing(promptText) {
  const text = String(promptText || '').trim()
  if (!text) return
  showSettings.value = false
  activeTab.value = 'chat'
  chatPrefillText.value = text
  chatPrefillSignal.value += 1
  chatFocusSignal.value += 1
}

function onAskRainyFromClipboard(snippet) {
  const text = String(snippet || '').trim()
  if (!text) return
  showSettings.value = false
  activeTab.value = 'chat'
  chatPrefillText.value = `Bantu analisis/jelaskan teks ini:\n\n${text}`
  chatPrefillSignal.value += 1
  chatFocusSignal.value += 1
}

function openTasksWithSubTab(subTab) {
  showSettings.value = false
  activeTab.value = 'tasks'
  tasksSubTabRequest.value = subTab
  tasksSubTabSignal.value += 1
}

function triggerVisionCaptureInChat(mode) {
  showSettings.value = false
  activeTab.value = 'chat'
  visionTriggerMode.value = mode
  visionTriggerSignal.value += 1
}

function onRunPaletteCommand(cmdId) {
  if (cmdId === 'cmd:vision_region') {
    triggerVisionCaptureInChat('region')
  } else if (cmdId === 'cmd:vision_window') {
    triggerVisionCaptureInChat('active_window')
  } else if (cmdId === 'cmd:vision_clipboard') {
    triggerVisionCaptureInChat('clipboard')
  } else if (cmdId === 'cmd:pomodoro') {
    openTasksWithSubTab('todos')
    if (!focusTimer.isRunning.value) {
      focusTimer.toggle()
    }
  } else if (cmdId === 'cmd:soundscape') {
    soundscape.toggle()
    openMusicTab('soundscape')
  } else if (cmdId === 'cmd:briefing') {
    showSettings.value = false
    activeTab.value = 'home'
    briefingExpandSignal.value += 1
  } else if (cmdId === 'cmd:clipboard') {
    openTasksWithSubTab('clipboard')
  } else if (cmdId === 'cmd:notes') {
    openTasksWithSubTab('notes')
  } else if (cmdId === 'cmd:speedtest') {
    showSettings.value = false
    activeTab.value = 'home'
    runSpeedtest()
  } else if (cmdId === 'cmd:music') {
    openMusicTab()
  } else if (cmdId === 'cmd:settings') {
    showSettings.value = true
  } else if (cmdId === 'cmd:shortcuts') {
    showShortcuts.value = true
  } else if (cmdId === 'cmd:toggle_mascot') {
    toggleMascotVisible()
  }
}

async function onRunMacro(macro) {
  const steps = Array.isArray(macro?.steps) ? macro.steps : []
  for (const st of steps) {
    if (!st || typeof st !== 'object') continue
    if (st.type === 'pomodoro') {
      focusTimer.selectMode(st.mode || 'focus')
      if (st.auto_start !== false) {
        focusTimer.start()
      }
    } else if (st.type === 'soundscape') {
      if (st.action === 'stop') {
        soundscape.pause()
      } else if (st.action === 'preset' && st.preset) {
        soundscape.applyPreset(st.preset, true)
      } else {
        soundscape.start()
      }
    } else if (st.type === 'open_tab' && st.tab) {
      showSettings.value = false
      if (visibleTabs.value.some((t) => t.id === st.tab)) {
        activeTab.value = st.tab
      }
    } else if (st.type === 'ask_ai' && st.prompt) {
      onAskAiBriefing(st.prompt)
    } else if (st.type === 'launch_app' || st.type === 'open_url' || st.type === 'music') {
      try {
        await api.runMacroStep(st)
      } catch {
        // Keep remaining macro steps resilient
      }
    }
  }
}

function openPaletteFromGuide() {
  showShortcuts.value = false
  showPalette.value = true
}

function applySettingsResponse(settingsRes) {
  if (!settingsRes || typeof settingsRes !== 'object') return
  if (settingsRes.settings) {
    settings.value = { ...settings.value, ...settingsRes.settings }
    theme.setAppearance(settings.value.theme_mode, settings.value.accent_color)
    focusTimer.configureDurations({
      focus: settings.value.pomodoro_focus_min,
      short: settings.value.pomodoro_short_min,
      long: settings.value.pomodoro_long_min,
    })
    if (Array.isArray(settings.value.custom_sound_presets)) {
      soundscape.hydrateCustomPresets(settings.value.custom_sound_presets)
    }
    const hidden = new Set(Array.isArray(settings.value.hidden_tabs) ? settings.value.hidden_tabs : [])
    if (activeTab.value !== 'home' && hidden.has(activeTab.value)) {
      activeTab.value = 'home'
    }
  }
  if (typeof settingsRes.has_gemini_api_key === 'boolean') {
    hasGeminiApiKey.value = settingsRes.has_gemini_api_key
  }
  if (typeof settingsRes.has_openai_api_key === 'boolean') {
    hasOpenaiApiKey.value = settingsRes.has_openai_api_key
  }
  if (typeof settingsRes.ai_ready === 'boolean') {
    aiReadyServer.value = settingsRes.ai_ready
  }
  if (settingsRes.api_key_status) {
    apiKeyStatus.value = settingsRes.api_key_status
  }
  if (settingsRes.key_source) {
    keySource.value = settingsRes.key_source
  }
  if (Array.isArray(settingsRes.recommended_models)) {
    recommendedModels.value = settingsRes.recommended_models
  }
  if (Array.isArray(settingsRes.hotkey_presets)) {
    hotkeyPresets.value = settingsRes.hotkey_presets
  }
  if (settingsRes.hotkey_status) {
    hotkeyStatus.value = settingsRes.hotkey_status
  }
  if (Array.isArray(settingsRes.accent_colors)) {
    accentColors.value = settingsRes.accent_colors
  }
  if (settingsRes.watchlist_presets && typeof settingsRes.watchlist_presets === 'object') {
    watchlistPresets.value = settingsRes.watchlist_presets
  }
  if (Array.isArray(settingsRes.ai_personas)) {
    aiPersonas.value = settingsRes.ai_personas
  }
  if (Array.isArray(settingsRes.ai_tools_catalog)) {
    aiToolsCatalog.value = settingsRes.ai_tools_catalog
  }
  if (settingsRes.app_version) {
    appVersion.value = settingsRes.app_version
  }
  if (typeof settingsRes.rainy_rss_mb === 'number') {
    rainyRssMb.value = settingsRes.rainy_rss_mb
  }
}

async function fetchSettings() {
  try {
    const [settingsRes, winRes] = await Promise.all([
      api.getSettings(),
      api.getWindowState().catch(() => null),
    ])
    applySettingsResponse(settingsRes)
    if (winRes) {
      applyWindowState(winRes)
    }
  } catch {
    // Ignore transient errors
  }
}

function applyWindowState(ws) {
  if (!ws || typeof ws !== 'object') return
  if (typeof ws.mascot_visible === 'boolean') {
    windowState.value.mascot_visible = ws.mascot_visible
  }
  if (typeof ws.dock_edge === 'string') {
    windowState.value.dock_edge = ws.dock_edge
    settings.value.mascot_dock_edge = ws.dock_edge
  }
  if (typeof ws.always_on_top === 'boolean') {
    windowState.value.always_on_top = ws.always_on_top
    settings.value.always_on_top = ws.always_on_top
  }
  if (typeof ws.panel_pinned === 'boolean') {
    windowState.value.panel_pinned = ws.panel_pinned
    settings.value.panel_pinned = ws.panel_pinned
  }
  if (ws.mascot_x !== undefined && ws.mascot_x !== null) {
    settings.value.mascot_x = ws.mascot_x
  }
  if (ws.mascot_y !== undefined && ws.mascot_y !== null) {
    settings.value.mascot_y = ws.mascot_y
  }
  if (ws.hotkey_status) {
    hotkeyStatus.value = ws.hotkey_status
  }
}

function startPolling() {
  stopPolling()
  fetchTelemetry()
  pollTimer = window.setInterval(fetchTelemetry, TELEMETRY_POLL_MS)
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function toggleProcesses() {
  showProcesses.value = !showProcesses.value
  fetchTelemetry()
}

async function togglePin() {
  await onUpdateSetting({ panel_pinned: !settings.value.panel_pinned })
}

async function toggleMascotVisible() {
  await onSetMascotVisible(!windowState.value.mascot_visible)
}

async function onSetMascotVisible(visible) {
  try {
    const res = await api.setMascotVisibility(visible)
    applyWindowState(res)
  } catch {
    // Keep UI resilient
  }
}

async function onDockMascot(edge) {
  try {
    const res = await api.dockMascot(edge)
    applyWindowState(res)
  } catch {
    // Keep UI resilient
  }
}

function onSettingsSynced(res) {
  applySettingsResponse(res)
}

async function onUpdateSetting(partial) {
  try {
    const res = await api.updateSettings(partial)
    applySettingsResponse(res)
    if (partial && 'city' in partial) {
      ambientCooldownActive.value = false
      refreshAmbient()
    }
  } catch {
    // Keep UI resilient
  }
}

async function onSelectMascotState(stateValue) {
  try {
    const res = await api.setTestMascotState(stateValue)
    settings.value.state_override = stateValue
    if (res?.mascot) {
      telemetry.value = { ...telemetry.value, mascot: res.mascot }
    }
    const bridge = getPywebviewApi()
    if (bridge && typeof bridge.notify_mascot_state === 'function') {
      bridge.notify_mascot_state(res?.mascot?.state || '')
    }
  } catch {
    // Ignore errors
  }
}

async function onResetMascot() {
  try {
    const res = await api.resetMascotPosition()
    applyWindowState(res)
    await fetchSettings()
  } catch {
    // Ignore errors
  }
}

async function closePanel() {
  await api.hidePanel(true)
}

function onKeyDown(e) {
  if (e.defaultPrevented || window.__rainyRecordingHotkey) return
  const tag = (e.target?.tagName || '').toLowerCase()
  const isTyping = tag === 'input' || tag === 'textarea' || tag === 'select' || Boolean(e.target?.isContentEditable)

  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    showShortcuts.value = false
    showPalette.value = !showPalette.value
    return
  }
  if ((e.ctrlKey || e.metaKey) && e.key === ',') {
    e.preventDefault()
    showPalette.value = false
    showShortcuts.value = false
    showSettings.value = !showSettings.value
    return
  }
  if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && ['1', '2', '3', '4', '5'].includes(e.key)) {
    const idx = Number(e.key) - 1
    if (visibleTabs.value[idx]) {
      e.preventDefault()
      showPalette.value = false
      showShortcuts.value = false
      showSettings.value = false
      activeTab.value = visibleTabs.value[idx].id
      return
    }
  }
  if (e.key === '?' && !isTyping && !e.ctrlKey && !e.altKey && !e.metaKey) {
    e.preventDefault()
    showPalette.value = false
    showShortcuts.value = !showShortcuts.value
    return
  }
  if (e.key === 'Escape') {
    if (showPalette.value) {
      showPalette.value = false
    } else if (showShortcuts.value) {
      showShortcuts.value = false
    } else if (activeTab.value === 'music' && !showSettings.value && musicPlayer.artistProfile.value) {
      musicPlayer.closeArtist()
    } else if (showSettings.value) {
      showSettings.value = false
    } else {
      closePanel()
    }
  }
}

function onWindowBlur() {
  if (!panelIsVisible) return
  if (settings.value.panel_pinned) return
  if (musicPlayer.isDialogOpen.value || visionBusy.value) return
  api.hidePanel(false)
}

onMounted(async () => {
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('blur', onWindowBlur)

  window.__rainySetPanelVisible = (visible, options = {}) => {
    panelIsVisible = Boolean(visible)
    if (panelIsVisible) {
      if (options?.focusChat) {
        showSettings.value = false
        activeTab.value = 'chat'
        chatFocusSignal.value += 1
      }
      fetchSettings()
      startPolling()
      musicPlayer.startBackgroundMonitoring()
    } else {
      stopPolling()
      musicPlayer.stopAllMonitoring()
    }
  }

  window.__rainySyncWindowState = (ws) => {
    applyWindowState(ws)
  }

  window.__rainyAttachVision = (visionPayload) => {
    if (!visionPayload || !visionPayload.token) return
    showSettings.value = false
    showPalette.value = false
    activeTab.value = 'chat'
    incomingVision.value = visionPayload
    chatFocusSignal.value += 1
  }

  window.__rainyOpenProcesses = () => {
    showSettings.value = false
    showPalette.value = false
    activeTab.value = 'home'
    showProcesses.value = true
    fetchTelemetry()
  }

  await fetchSettings()

  const winState = await api.getWindowState().catch(() => null)
  if (winState && winState.desktop_shell_attached && !winState.panel_visible) {
    panelIsVisible = false
    stopPolling()
    musicPlayer.stopAllMonitoring()
  } else {
    panelIsVisible = true
    startPolling()
    musicPlayer.startBackgroundMonitoring()
  }
})

onBeforeUnmount(() => {
  stopPolling()
  if (ambientCooldownTimer !== null) {
    window.clearTimeout(ambientCooldownTimer)
    ambientCooldownTimer = null
  }
  if (speedtestAbortCtrl) {
    speedtestAbortCtrl.abort()
    speedtestAbortCtrl = null
  }
  musicPlayer.stopAllMonitoring()
  window.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('blur', onWindowBlur)
  delete window.__rainySetPanelVisible
  delete window.__rainySyncWindowState
  delete window.__rainyAttachVision
  delete window.__rainyOpenProcesses
})
</script>
