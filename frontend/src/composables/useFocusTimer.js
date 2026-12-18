/**
 * Persistent reactive Pomodoro Focus Timer composable.
 * Uses wall-clock timestamps so the countdown stays accurate across tab switches
 * and even when PanelWindow is hidden.
 */

import { computed, ref } from 'vue'
import { useSoundscape } from './useSoundscape'

export const FOCUS_MODES = {
  focus: { id: 'focus', label: 'Fokus', minutes: 25 },
  short: { id: 'short', label: 'Istirahat', minutes: 5 },
  long: { id: 'long', label: 'Panjang', minutes: 15 },
}

const STORAGE_KEY = 'rainy:pomodoro:v1'

function clampMin(val, min, max, fallback) {
  const n = Math.round(Number(val))
  if (!Number.isFinite(n)) return fallback
  return Math.max(min, Math.min(max, n))
}

function loadPersistedState() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return { completedFocusCount: 0, soundMuted: false, durations: { focus: 25, short: 5, long: 15 } }
    const parsed = JSON.parse(raw)
    return {
      completedFocusCount: Math.max(0, Number(parsed?.completedFocusCount) || 0),
      soundMuted: Boolean(parsed?.soundMuted),
      durations: {
        focus: clampMin(parsed?.durations?.focus, 5, 120, 25),
        short: clampMin(parsed?.durations?.short, 1, 30, 5),
        long: clampMin(parsed?.durations?.long, 5, 60, 15),
      },
    }
  } catch {
    return { completedFocusCount: 0, soundMuted: false, durations: { focus: 25, short: 5, long: 15 } }
  }
}

function savePersistedState(count, muted, dur) {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        completedFocusCount: Math.max(0, Number(count) || 0),
        soundMuted: Boolean(muted),
        durations: dur || durations.value,
      }),
    )
  } catch {
    // Ignore storage quota / private mode issues
  }
}

const persisted = loadPersistedState()

const durations = ref({ ...persisted.durations })
const mode = ref('focus')
const remainingSec = ref(durations.value.focus * 60)
const isRunning = ref(false)
const completedFocusCount = ref(persisted.completedFocusCount)
const soundMuted = ref(persisted.soundMuted)
const justFinishedLabel = ref('')

let endTimestampMs = 0
let tickInterval = null

function sendDesktopNotification(title, body) {
  try {
    if (typeof window === 'undefined' || !('Notification' in window)) return
    if (window.Notification.permission === 'granted') {
      new window.Notification(title, { body, silent: true })
    }
  } catch {
    // Desktop notification is optional
  }
}

function requestNotificationPermissionIfDefault() {
  try {
    if (typeof window === 'undefined' || !('Notification' in window)) return
    if (window.Notification.permission === 'default') {
      window.Notification.requestPermission().catch(() => {})
    }
  } catch {
    // Optional
  }
}

function playGentleChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext
    if (!AudioCtx) return
    const ctx = new AudioCtx()
    const now = ctx.currentTime
    const notes = [587.33, 880.0] // D5 -> A5 gentle fifth bell
    notes.forEach((freq, idx) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'sine'
      osc.frequency.setValueAtTime(freq, now + idx * 0.16)
      gain.gain.setValueAtTime(0.001, now + idx * 0.16)
      gain.gain.exponentialRampToValueAtTime(0.11, now + idx * 0.16 + 0.03)
      gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.16 + 0.65)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(now + idx * 0.16)
      osc.stop(now + idx * 0.16 + 0.7)
    })
    window.setTimeout(() => ctx.close().catch(() => {}), 1400)
  } catch {
    // Audio playback is optional
  }
}

function stopTicker() {
  if (tickInterval !== null) {
    window.clearInterval(tickInterval)
    tickInterval = null
  }
}

function syncTick() {
  if (!isRunning.value) return
  const left = Math.max(0, Math.ceil((endTimestampMs - Date.now()) / 1000))
  remainingSec.value = left
  if (left <= 0) {
    isRunning.value = false
    stopTicker()
    useSoundscape().onPomodoroStateChange(false, mode.value)
    if (!soundMuted.value) {
      playGentleChime()
    }
    if (mode.value === 'focus') {
      completedFocusCount.value += 1
      savePersistedState(completedFocusCount.value, soundMuted.value, durations.value)
      justFinishedLabel.value = 'Sesi fokus selesai! Saatnya istirahat sebentar.'
      sendDesktopNotification('Rainy Pomodoro', `Sesi fokus ${durations.value.focus} menit selesai! Saatnya istirahat sebentar.`)
    } else {
      justFinishedLabel.value = 'Waktu istirahat selesai! Siap fokus lagi.'
      sendDesktopNotification('Rainy Pomodoro', 'Waktu istirahat selesai. Siap lanjut fokus!')
    }
  }
}

export function useFocusTimer() {
  const focusModes = computed(() => [
    { id: 'focus', label: 'Fokus', minutes: durations.value.focus },
    { id: 'short', label: 'Istirahat', minutes: durations.value.short },
    { id: 'long', label: 'Panjang', minutes: durations.value.long },
  ])

  const totalSec = computed(() => (durations.value[mode.value] || 25) * 60)

  const formattedTime = computed(() => {
    const s = Math.max(0, remainingSec.value)
    const mm = String(Math.floor(s / 60)).padStart(2, '0')
    const ss = String(s % 60).padStart(2, '0')
    return `${mm}:${ss}`
  })

  const progressPercent = computed(() => {
    const total = totalSec.value
    if (total <= 0) return 0
    const elapsed = total - remainingSec.value
    return Math.max(0, Math.min(100, (elapsed / total) * 100))
  })

  function configureDurations(next = {}) {
    const prevDur = durations.value
    const nextDur = {
      focus: clampMin(next.focus ?? prevDur.focus, 5, 120, 25),
      short: clampMin(next.short ?? prevDur.short, 1, 30, 5),
      long: clampMin(next.long ?? prevDur.long, 5, 60, 15),
    }
    const curModeChanged = nextDur[mode.value] !== prevDur[mode.value]
    const wasAtFull = remainingSec.value === prevDur[mode.value] * 60
    durations.value = nextDur
    savePersistedState(completedFocusCount.value, soundMuted.value, nextDur)
    if (!isRunning.value && (curModeChanged || wasAtFull)) {
      remainingSec.value = nextDur[mode.value] * 60
    }
  }

  function selectMode(nextMode) {
    if (!FOCUS_MODES[nextMode]) return
    stopTicker()
    isRunning.value = false
    mode.value = nextMode
    remainingSec.value = (durations.value[nextMode] || 25) * 60
    justFinishedLabel.value = ''
    useSoundscape().onPomodoroStateChange(false, nextMode)
  }

  function start() {
    if (isRunning.value) return
    requestNotificationPermissionIfDefault()
    if (remainingSec.value <= 0) {
      remainingSec.value = (durations.value[mode.value] || 25) * 60
    }
    justFinishedLabel.value = ''
    endTimestampMs = Date.now() + remainingSec.value * 1000
    isRunning.value = true
    stopTicker()
    tickInterval = window.setInterval(syncTick, 250)
    useSoundscape().onPomodoroStateChange(true, mode.value)
  }

  function pause() {
    if (!isRunning.value) return
    syncTick()
    isRunning.value = false
    stopTicker()
    useSoundscape().onPomodoroStateChange(false, mode.value)
  }

  function toggle() {
    if (isRunning.value) {
      pause()
    } else {
      start()
    }
  }

  function reset() {
    stopTicker()
    isRunning.value = false
    remainingSec.value = (durations.value[mode.value] || 25) * 60
    justFinishedLabel.value = ''
    useSoundscape().onPomodoroStateChange(false, mode.value)
  }

  function toggleMute() {
    soundMuted.value = !soundMuted.value
    savePersistedState(completedFocusCount.value, soundMuted.value, durations.value)
  }

  return {
    mode,
    durations,
    focusModes,
    remainingSec,
    isRunning,
    completedFocusCount,
    soundMuted,
    justFinishedLabel,
    formattedTime,
    progressPercent,
    configureDurations,
    selectMode,
    start,
    pause,
    toggle,
    reset,
    toggleMute,
  }
}
