<template>
  <main class="flex h-screen w-screen items-center justify-center bg-transparent px-1.5 py-1 overflow-hidden select-none">
    <!-- Mode 1: Gentle Micro-Care Nudge Pill (6s polite bubble, never steals focus) -->
    <Transition name="pill">
      <div
        v-if="activeNudge"
        class="flex h-[42px] w-full max-w-[324px] items-center justify-between gap-2 rounded-full border border-[var(--r-accent-border)] bg-[var(--r-surface)] px-3 shadow-[0_6px_18px_rgba(15,23,42,0.2)]"
      >
        <div class="flex items-center gap-2 min-w-0 flex-1">
          <span
            class="h-2 w-2 shrink-0 rounded-full"
            :class="nudgeDotClass"
            aria-hidden="true"
          />
          <div class="min-w-0 flex-1 leading-tight">
            <div class="truncate text-[11px] font-bold text-[var(--r-ink)]">
              {{ activeNudge.title }}
            </div>
            <div class="truncate text-[10.5px] font-medium text-[var(--r-muted)]">
              {{ activeNudge.message }}
            </div>
          </div>
        </div>
        <div class="flex shrink-0 items-center gap-1">
          <button
            v-if="activeNudge.action === 'open_processes'"
            type="button"
            @click="onNudgeAction"
            class="rounded-full bg-[var(--r-accent)] px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-[var(--r-accent-hover)]"
          >
            {{ activeNudge.action_label || 'Cek' }}
          </button>
          <button
            type="button"
            @click="dismissCurrentNudge"
            class="rounded-full border border-[var(--r-line-strong)] bg-[var(--r-surface-active)] px-2 py-0.5 text-[10px] font-semibold text-[var(--r-ink)] hover:bg-[var(--r-surface-subtle)]"
          >
            OK
          </button>
        </div>
      </div>

      <!-- Mode 2: Floating Mini-Lyrics Pill (Click-through 1-line karaoke) -->
      <div
        v-else-if="visibleLyricLine"
        class="pointer-events-none flex h-[40px] w-full max-w-[324px] items-center gap-2 rounded-full border border-[var(--r-accent-border)] bg-[var(--r-surface)] px-3.5 shadow-[0_6px_18px_rgba(15,23,42,0.18)]"
      >
        <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--r-surface-sky)] text-[var(--r-accent)]">
          <Music2 class="h-3 w-3" :stroke-width="2.1" aria-hidden="true" />
        </span>
        <Transition name="lyric" mode="out-in">
          <p
            :key="visibleLyricLine"
            class="min-w-0 flex-1 truncate text-[12px] font-semibold tracking-[-0.01em] text-[var(--r-ink)]"
          >
            {{ visibleLyricLine }}
          </p>
        </Transition>
      </div>
    </Transition>
  </main>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Music2 } from 'lucide-vue-next'
import { getPywebviewApi, useRainyApi } from '../composables/useRainyApi'
import { useTheme } from '../composables/useTheme'

const api = useRainyApi()
const theme = useTheme()

const STATE_POLL_IDLE_MS = 18000
const STATE_POLL_ACTIVE_MS = 3500
const SMTC_POLL_MS = 1800
const TICK_MS = 200
const PAUSE_HIDE_DELAY_MS = 5000
const NUDGE_AUTO_HIDE_MS = 6500

const floatingLyricsEnabled = ref(false)
const panelVisible = ref(false)
const fullscreenQuiet = ref(false)
const activeNudge = ref(null)

// Live lyric sync state
const localLyricLine = ref('')
const smtcPlaying = ref(false)
const smtcHasTrack = ref(false)
const smtcDuration = ref(0)
const syncedLines = ref([])
const currentPos = ref(0)

let smtcAnchorPos = 0
let smtcAnchorMs = 0
let smtcTrackKey = ''
let pausedSinceMs = 0
let overlayShown = false
let overlayInteractive = false
let lastNudgeId = ''

let stateTimer = null
let smtcTimer = null
let tickTimer = null
let nudgeHideTimer = null

const nudgeDotClass = computed(() => {
  const kind = activeNudge.value?.kind
  if (kind === 'hardware') return 'bg-[#B91C1C]'
  if (kind === 'prayer') return 'bg-[#0369A1]'
  return 'bg-[#166534]'
})

const smtcActiveLine = computed(() => {
  if (!smtcHasTrack.value || !syncedLines.value.length) return ''
  if (!smtcPlaying.value && pausedSinceMs > 0 && Date.now() - pausedSinceMs > PAUSE_HIDE_DELAY_MS) {
    return ''
  }
  const pos = currentPos.value + 0.25
  let text = ''
  for (let i = 0; i < syncedLines.value.length; i += 1) {
    if (syncedLines.value[i].time_sec <= pos) {
      text = syncedLines.value[i].text
    } else {
      break
    }
  }
  return text
})

const visibleLyricLine = computed(() => {
  if (!floatingLyricsEnabled.value || panelVisible.value || fullscreenQuiet.value) {
    return ''
  }
  if (localLyricLine.value) return localLyricLine.value
  return smtcActiveLine.value
})

function syncNativeVisibility() {
  const wantNudge = Boolean(activeNudge.value && !fullscreenQuiet.value)
  const wantLyric = Boolean(!wantNudge && visibleLyricLine.value)
  const wantVisible = wantNudge || wantLyric
  const wantInteractive = wantNudge

  if (wantVisible !== overlayShown || wantInteractive !== overlayInteractive) {
    overlayShown = wantVisible
    overlayInteractive = wantInteractive
    const bridge = getPywebviewApi()
    if (bridge && typeof bridge.set_overlay_visible === 'function') {
      bridge.set_overlay_visible(wantVisible, wantInteractive)
    }
  }
}

function clearNudgeTimer() {
  if (nudgeHideTimer !== null) {
    window.clearTimeout(nudgeHideTimer)
    nudgeHideTimer = null
  }
}

async function dismissCurrentNudge() {
  const nid = activeNudge.value?.id || ''
  activeNudge.value = null
  clearNudgeTimer()
  syncNativeVisibility()
  if (nid) {
    api.ackCareNudge(nid, true).catch(() => {})
  }
}

async function onNudgeAction() {
  const act = activeNudge.value?.action
  await dismissCurrentNudge()
  if (act === 'open_processes') {
    const bridge = getPywebviewApi()
    if (bridge && typeof bridge.open_panel_processes === 'function') {
      bridge.open_panel_processes()
    } else {
      api.togglePanel(false).catch(() => {})
    }
  }
}

async function fetchLyricsForSmtc(title, artist, album, duration) {
  try {
    const res = await api.getMusicLyrics({ title, artist, album, duration })
    if (res?.available && res?.synced && Array.isArray(res.synced_lines)) {
      syncedLines.value = res.synced_lines
    } else {
      syncedLines.value = []
    }
  } catch {
    syncedLines.value = []
  }
  syncNativeVisibility()
}

async function pollSmtc() {
  if (!floatingLyricsEnabled.value || panelVisible.value || fullscreenQuiet.value) {
    smtcHasTrack.value = false
    syncedLines.value = []
    syncNativeVisibility()
    return
  }
  try {
    const data = await api.getMusicNowPlaying('', false)
    if (!data || !data.has_track || data.lyrics_eligible === false) {
      smtcHasTrack.value = false
      smtcPlaying.value = false
      syncedLines.value = []
      smtcTrackKey = ''
      syncNativeVisibility()
      return
    }
    smtcHasTrack.value = true
    const playing = Boolean(data.is_playing)
    if (playing) {
      pausedSinceMs = 0
    } else if (!pausedSinceMs) {
      pausedSinceMs = Date.now()
    }
    smtcPlaying.value = playing
    smtcDuration.value = Number(data.duration_sec || 0)
    smtcAnchorPos = Number(data.position_sec || 0)
    smtcAnchorMs = Date.now()
    currentPos.value = smtcAnchorPos

    const nextKey = `${data.title || ''}|${data.artist || ''}`
    if (nextKey !== smtcTrackKey) {
      smtcTrackKey = nextKey
      syncedLines.value = []
      fetchLyricsForSmtc(data.title || '', data.artist || '', data.album || '', data.duration_sec || null)
    }
    syncNativeVisibility()
  } catch {
    // Keep resilient
  }
}

function tickPosition() {
  if (smtcHasTrack.value && smtcPlaying.value && smtcAnchorMs > 0) {
    const elapsed = Math.max(0, (Date.now() - smtcAnchorMs) / 1000)
    const next = smtcAnchorPos + elapsed
    currentPos.value = smtcDuration.value > 0 ? Math.min(smtcDuration.value, next) : next
  }
  syncNativeVisibility()
}

function stopLyricLoops() {
  if (smtcTimer !== null) {
    window.clearInterval(smtcTimer)
    smtcTimer = null
  }
  if (tickTimer !== null) {
    window.clearInterval(tickTimer)
    tickTimer = null
  }
}

function syncPollingCadence() {
  const shouldTrackLyrics =
    floatingLyricsEnabled.value && !panelVisible.value && !fullscreenQuiet.value

  if (shouldTrackLyrics) {
    if (smtcTimer === null) {
      pollSmtc()
      smtcTimer = window.setInterval(pollSmtc, SMTC_POLL_MS)
    }
    if (tickTimer === null) {
      tickTimer = window.setInterval(tickPosition, TICK_MS)
    }
  } else {
    stopLyricLoops()
    smtcHasTrack.value = false
    localLyricLine.value = ''
  }

  if (stateTimer !== null) {
    window.clearInterval(stateTimer)
    stateTimer = null
  }
  const stateInterval = floatingLyricsEnabled.value ? STATE_POLL_ACTIVE_MS : STATE_POLL_IDLE_MS
  stateTimer = window.setInterval(pollOverlayState, stateInterval)
  syncNativeVisibility()
}

async function pollOverlayState() {
  try {
    const st = await api.getOverlayState()
    if (!st || typeof st !== 'object') return
    const prevEnabled = floatingLyricsEnabled.value
    const prevPanel = panelVisible.value
    const prevQuiet = fullscreenQuiet.value

    floatingLyricsEnabled.value = Boolean(st.floating_lyrics_enabled)
    panelVisible.value = Boolean(st.panel_visible)
    fullscreenQuiet.value = Boolean(st.fullscreen_quiet)
    localLyricLine.value = st.local_lyric?.active ? String(st.local_lyric.line || '') : ''

    const incomingNudge = st.care_nudge || null
    if (incomingNudge && incomingNudge.id && incomingNudge.id !== lastNudgeId && !fullscreenQuiet.value) {
      lastNudgeId = incomingNudge.id
      activeNudge.value = incomingNudge
      clearNudgeTimer()
      nudgeHideTimer = window.setTimeout(() => {
        dismissCurrentNudge()
      }, NUDGE_AUTO_HIDE_MS)
    } else if (fullscreenQuiet.value && activeNudge.value) {
      activeNudge.value = null
      clearNudgeTimer()
    }

    if (
      prevEnabled !== floatingLyricsEnabled.value ||
      prevPanel !== panelVisible.value ||
      prevQuiet !== fullscreenQuiet.value
    ) {
      syncPollingCadence()
    } else {
      syncNativeVisibility()
    }
  } catch {
    // Keep resilient
  }
}

onMounted(() => {
  window.__rainyOverlaySync = () => {
    pollOverlayState()
  }
  window.__rainySyncTheme = (payload) => {
    if (payload && typeof payload === 'object') {
      theme.setAppearance(payload.theme_mode, payload.accent_color)
    }
  }
  api
    .getSettings()
    .then((res) => {
      if (res?.settings) {
        theme.setAppearance(res.settings.theme_mode, res.settings.accent_color)
      }
    })
    .catch(() => {})
  pollOverlayState().finally(() => {
    syncPollingCadence()
  })
})

onBeforeUnmount(() => {
  clearNudgeTimer()
  stopLyricLoops()
  if (stateTimer !== null) {
    window.clearInterval(stateTimer)
    stateTimer = null
  }
  delete window.__rainyOverlaySync
  delete window.__rainySyncTheme
})
</script>

<style scoped>
.pill-enter-active,
.pill-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.pill-enter-from,
.pill-leave-to {
  opacity: 0;
  transform: translateY(4px);
}

.lyric-enter-active,
.lyric-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.lyric-enter-from {
  opacity: 0;
  transform: translateY(3px);
}

.lyric-leave-to {
  opacity: 0;
  transform: translateY(-3px);
}
</style>
