/**
 * Phase 6A: Rainy Procedural Ambient Soundscape Engine (0 KB Audio, 100% Offline).
 *
 * Synthesizes 5 independent stereo/filtered ambient layers strictly via Web Audio API:
 * 1. rain_light  - Soft window drizzle (pink noise bandpass + gentle droplet shimmer)
 * 2. rain_heavy  - Heavy rain & occasional distant low thunder rumble
 * 3. brown_noise - Warm integrated brown noise / night wind (deep focus)
 * 4. fireplace   - Hearth low warmth + procedural wood crackle bursts
 * 5. cafe        - Warm low-mid room murmur bed with subtle swell
 *
 * Lazy-initializes AudioContext on first Play so idle RAM stays untouched.
 */

import { computed, ref } from 'vue'

const STORAGE_KEY = 'rainy:soundscape:v1'

export const SOUND_CHANNELS = [
  {
    id: 'rain_light',
    label: 'Hujan Ringan',
    subtitle: 'Gerimis halus di kaca jendela',
    icon: 'cloud-drizzle',
  },
  {
    id: 'rain_heavy',
    label: 'Hujan Deras & Guntur',
    subtitle: 'Hujan lebat dengan gemuruh jauh',
    icon: 'cloud-rain',
  },
  {
    id: 'brown_noise',
    label: 'Brown Noise / Angin',
    subtitle: 'Meredam bising sekitar untuk fokus',
    icon: 'wind',
  },
  {
    id: 'fireplace',
    label: 'Perapian Hangat',
    subtitle: 'Derik kayu halus dan hangat',
    icon: 'flame',
  },
  {
    id: 'cafe',
    label: 'Kafe Tenang',
    subtitle: 'Suasana ruang hangat frekuensi rendah',
    icon: 'coffee',
  },
]

export const SOUND_PRESETS = [
  {
    id: 'hujan_malam',
    label: 'Hujan Malam',
    levels: { rain_light: 65, rain_heavy: 40, brown_noise: 30, fireplace: 0, cafe: 0 },
  },
  {
    id: 'deep_focus',
    label: 'Deep Focus',
    levels: { rain_light: 35, rain_heavy: 0, brown_noise: 68, fireplace: 0, cafe: 22 },
  },
  {
    id: 'kedai_kopi',
    label: 'Kedai Kopi',
    levels: { rain_light: 45, rain_heavy: 0, brown_noise: 15, fireplace: 20, cafe: 62 },
  },
  {
    id: 'santai',
    label: 'Santai',
    levels: { rain_light: 50, rain_heavy: 0, brown_noise: 20, fireplace: 58, cafe: 0 },
  },
]

export const SLEEP_OPTIONS = [
  { minutes: 0, label: 'Off' },
  { minutes: 15, label: '15m' },
  { minutes: 30, label: '30m' },
  { minutes: 60, label: '60m' },
]

function loadSaved() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw)
  } catch {
    return null
  }
}

const saved = loadSaved()

const isPlaying = ref(false)
const masterVolume = ref(
  typeof saved?.masterVolume === 'number'
    ? Math.max(0, Math.min(100, saved.masterVolume))
    : 72,
)
const activePresetId = ref(saved?.activePresetId || 'hujan_malam')
const syncWithPomodoro = ref(Boolean(saved?.syncWithPomodoro))
const levels = ref({
  rain_light: 65,
  rain_heavy: 40,
  brown_noise: 30,
  fireplace: 0,
  cafe: 0,
  ...(saved?.levels || {}),
})
const customPresets = ref(
  Array.isArray(saved?.customPresets)
    ? saved.customPresets.filter((p) => p && typeof p.id === 'string' && typeof p.label === 'string' && p.levels)
    : [],
)

// Sleep timer state
const sleepMinutes = ref(0) // 0 | 15 | 30 | 60
const sleepRemainingSec = ref(0)
let sleepEndMs = 0
let sleepTimerId = null

// Web Audio graph references (created lazily on first play)
let audioCtx = null
let masterGain = null
let channelGains = {}
let thunderTimerId = null
let fadeStopTimerId = null

function persistState() {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        masterVolume: masterVolume.value,
        activePresetId: activePresetId.value,
        syncWithPomodoro: syncWithPomodoro.value,
        levels: { ...levels.value },
        customPresets: customPresets.value,
      }),
    )
  } catch {
    // Ignore storage quota errors
  }
}

// ---------------------------------------------------------------------------
// Procedural Buffer Generators (0 KB external assets)
// ---------------------------------------------------------------------------

function createPinkNoiseBuffer(ctx, durationSec = 4.0) {
  const len = Math.floor(ctx.sampleRate * durationSec)
  const buf = ctx.createBuffer(2, len, ctx.sampleRate)
  for (let ch = 0; ch < 2; ch += 1) {
    const data = buf.getChannelData(ch)
    let b0 = 0
    let b1 = 0
    let b2 = 0
    let b3 = 0
    let b4 = 0
    let b5 = 0
    let b6 = 0
    for (let i = 0; i < len; i += 1) {
      const white = Math.random() * 2 - 1
      b0 = 0.99886 * b0 + white * 0.0555179
      b1 = 0.99332 * b1 + white * 0.0750759
      b2 = 0.96900 * b2 + white * 0.1538520
      b3 = 0.86650 * b3 + white * 0.3104856
      b4 = 0.55000 * b4 + white * 0.5329522
      b5 = -0.7616 * b5 - white * 0.0168980
      data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.055
      b6 = white * 0.115926
    }
  }
  return buf
}

function createBrownNoiseBuffer(ctx, durationSec = 5.0) {
  const len = Math.floor(ctx.sampleRate * durationSec)
  const buf = ctx.createBuffer(2, len, ctx.sampleRate)
  for (let ch = 0; ch < 2; ch += 1) {
    const data = buf.getChannelData(ch)
    let last = 0
    for (let i = 0; i < len; i += 1) {
      const white = Math.random() * 2 - 1
      last = (last + 0.02 * white) / 1.02
      data[i] = Math.max(-1, Math.min(1, last * 2.6))
    }
  }
  return buf
}

function createCrackleBuffer(ctx, durationSec = 4.5) {
  const len = Math.floor(ctx.sampleRate * durationSec)
  const buf = ctx.createBuffer(2, len, ctx.sampleRate)
  for (let ch = 0; ch < 2; ch += 1) {
    const data = buf.getChannelData(ch)
    // Sparse short exponential wood-crackle impulses
    for (let i = 0; i < len; i += 1) {
      if (Math.random() < 0.00055) {
        const amp = 0.28 + Math.random() * 0.55
        const decay = 40 + Math.floor(Math.random() * 140)
        for (let k = 0; k < decay && i + k < len; k += 1) {
          const env = Math.exp(-k / (decay * 0.25))
          data[i + k] += (Math.random() * 2 - 1) * amp * env
        }
      }
    }
  }
  return buf
}

function makeLoopingSource(ctx, buffer) {
  const src = ctx.createBufferSource()
  src.buffer = buffer
  src.loop = true
  return src
}

function triggerDistantThunder() {
  if (!audioCtx || !masterGain || !isPlaying.value) return
  const heavyLevel = Number(levels.value.rain_heavy || 0)
  if (heavyLevel < 20 || audioCtx.state !== 'running') return

  try {
    const now = audioCtx.currentTime
    const dur = 3.2 + Math.random() * 2.4
    const buf = createBrownNoiseBuffer(audioCtx, dur)
    const src = audioCtx.createBufferSource()
    src.buffer = buf

    const lp = audioCtx.createBiquadFilter()
    lp.type = 'lowpass'
    lp.frequency.setValueAtTime(115, now)
    lp.frequency.exponentialRampToValueAtTime(52, now + dur)

    const env = audioCtx.createGain()
    const peak = (heavyLevel / 100) * 0.26
    env.gain.setValueAtTime(0.0001, now)
    env.gain.linearRampToValueAtTime(peak, now + 0.35)
    env.gain.exponentialRampToValueAtTime(peak * 0.42, now + 1.2)
    env.gain.exponentialRampToValueAtTime(0.0001, now + dur)

    src.connect(lp)
    lp.connect(env)
    env.connect(masterGain)
    src.start(now)
    src.stop(now + dur + 0.05)
  } catch {
    // Thunder burst is optional
  }
}

function scheduleNextThunder() {
  if (thunderTimerId !== null) {
    window.clearTimeout(thunderTimerId)
    thunderTimerId = null
  }
  if (!isPlaying.value) return
  const delayMs = 13000 + Math.floor(Math.random() * 17000)
  thunderTimerId = window.setTimeout(() => {
    thunderTimerId = null
    triggerDistantThunder()
    scheduleNextThunder()
  }, delayMs)
}

function ensureAudioGraph() {
  if (audioCtx !== null) return audioCtx
  const AudioCtx = window.AudioContext || window.webkitAudioContext
  if (!AudioCtx) return null

  const ctx = new AudioCtx()
  const pinkBuf = createPinkNoiseBuffer(ctx, 4.0)
  const brownBuf = createBrownNoiseBuffer(ctx, 5.0)
  const crackleBuf = createCrackleBuffer(ctx, 4.5)

  masterGain = ctx.createGain()
  masterGain.gain.setValueAtTime(0.0001, ctx.currentTime)
  masterGain.connect(ctx.destination)

  // 1. Rain Light (window drizzle: high-passed pink + gentle shimmer LFO)
  const rlSrc = makeLoopingSource(ctx, pinkBuf)
  const rlBp = ctx.createBiquadFilter()
  rlBp.type = 'bandpass'
  rlBp.frequency.value = 1450
  rlBp.Q.value = 0.65
  const rlShelf = ctx.createBiquadFilter()
  rlShelf.type = 'highshelf'
  rlShelf.frequency.value = 3200
  rlShelf.gain.value = 3.5
  const rlGain = ctx.createGain()
  rlGain.gain.value = 0
  rlSrc.connect(rlBp)
  rlBp.connect(rlShelf)
  rlShelf.connect(rlGain)
  rlGain.connect(masterGain)
  rlSrc.start()

  // 2. Rain Heavy (fuller broadband rain bed)
  const rhSrc = makeLoopingSource(ctx, pinkBuf)
  const rhLp = ctx.createBiquadFilter()
  rhLp.type = 'lowpass'
  rhLp.frequency.value = 1750
  const rhMid = ctx.createBiquadFilter()
  rhMid.type = 'peaking'
  rhMid.frequency.value = 480
  rhMid.gain.value = 4.0
  const rhGain = ctx.createGain()
  rhGain.gain.value = 0
  rhSrc.connect(rhLp)
  rhLp.connect(rhMid)
  rhMid.connect(rhGain)
  rhGain.connect(masterGain)
  rhSrc.start()

  // 3. Brown Noise / Night Wind (deep soothing lowpass + gentle breath LFO)
  const bnSrc = makeLoopingSource(ctx, brownBuf)
  const bnLp = ctx.createBiquadFilter()
  bnLp.type = 'lowpass'
  bnLp.frequency.value = 330
  const bnLfo = ctx.createOscillator()
  bnLfo.frequency.value = 0.08
  const bnLfoDepth = ctx.createGain()
  bnLfoDepth.gain.value = 55
  bnLfo.connect(bnLfoDepth)
  bnLfoDepth.connect(bnLp.frequency)
  const bnGain = ctx.createGain()
  bnGain.gain.value = 0
  bnSrc.connect(bnLp)
  bnLp.connect(bnGain)
  bnGain.connect(masterGain)
  bnSrc.start()
  bnLfo.start()

  // 4. Fireplace (soft hearth rumble + crackle bursts)
  const fpWarmSrc = makeLoopingSource(ctx, brownBuf)
  const fpWarmLp = ctx.createBiquadFilter()
  fpWarmLp.type = 'lowpass'
  fpWarmLp.frequency.value = 210
  const fpWarmMix = ctx.createGain()
  fpWarmMix.gain.value = 0.35

  const fpCrackleSrc = makeLoopingSource(ctx, crackleBuf)
  const fpCrackleBp = ctx.createBiquadFilter()
  fpCrackleBp.type = 'bandpass'
  fpCrackleBp.frequency.value = 2500
  fpCrackleBp.Q.value = 1.1
  const fpCrackleMix = ctx.createGain()
  fpCrackleMix.gain.value = 0.85

  const fpGain = ctx.createGain()
  fpGain.gain.value = 0
  fpWarmSrc.connect(fpWarmLp)
  fpWarmLp.connect(fpWarmMix)
  fpWarmMix.connect(fpGain)
  fpCrackleSrc.connect(fpCrackleBp)
  fpCrackleBp.connect(fpCrackleMix)
  fpCrackleMix.connect(fpGain)
  fpGain.connect(masterGain)
  fpWarmSrc.start()
  fpCrackleSrc.start()

  // 5. Cafe / Warm Room Ambience (low-mid diffused bed + soft breathing swell)
  const cfSrc = makeLoopingSource(ctx, pinkBuf)
  const cfBp = ctx.createBiquadFilter()
  cfBp.type = 'bandpass'
  cfBp.frequency.value = 520
  cfBp.Q.value = 0.9
  const cfLfo = ctx.createOscillator()
  cfLfo.frequency.value = 0.14
  const cfLfoGain = ctx.createGain()
  cfLfoGain.gain.value = 80
  cfLfo.connect(cfLfoGain)
  cfLfoGain.connect(cfBp.frequency)
  const cfGain = ctx.createGain()
  cfGain.gain.value = 0
  cfSrc.connect(cfBp)
  cfBp.connect(cfGain)
  cfGain.connect(masterGain)
  cfSrc.start()
  cfLfo.start()

  channelGains = {
    rain_light: rlGain,
    rain_heavy: rhGain,
    brown_noise: bnGain,
    fireplace: fpGain,
    cafe: cfGain,
  }
  audioCtx = ctx
  syncAudioGains(0.05)
  return ctx
}

// Per-channel perceptual scaling so all 5 layers sit harmoniously at 50-70%
const CHANNEL_SCALE = {
  rain_light: 0.42,
  rain_heavy: 0.36,
  brown_noise: 0.34,
  fireplace: 0.44,
  cafe: 0.32,
}

function syncAudioGains(rampSec = 0.12) {
  if (!audioCtx || !masterGain) return
  const now = audioCtx.currentTime
  const targetMaster = isPlaying.value ? Math.pow(masterVolume.value / 100, 1.35) * 0.85 : 0.0001
  masterGain.gain.setTargetAtTime(Math.max(0.0001, targetMaster), now, rampSec)

  for (const [id, gainNode] of Object.entries(channelGains)) {
    const raw = Math.max(0, Math.min(100, Number(levels.value[id] || 0)))
    const shaped = raw > 0 ? Math.pow(raw / 100, 1.4) * (CHANNEL_SCALE[id] || 0.35) : 0
    gainNode.gain.setTargetAtTime(shaped, now, rampSec)
  }
}

// ---------------------------------------------------------------------------
// Sleep Timer Helpers
// ---------------------------------------------------------------------------

function clearSleepInterval() {
  if (sleepTimerId !== null) {
    window.clearInterval(sleepTimerId)
    sleepTimerId = null
  }
}

function tickSleepTimer() {
  if (!sleepEndMs || !isPlaying.value) {
    clearSleepInterval()
    return
  }
  const left = Math.max(0, Math.ceil((sleepEndMs - Date.now()) / 1000))
  sleepRemainingSec.value = left
  if (left <= 0) {
    sleepMinutes.value = 0
    sleepEndMs = 0
    clearSleepInterval()
    pause(2.5) // Smooth 2.5s fade-out when sleep timer ends
  }
}

// ---------------------------------------------------------------------------
// Public Controls
// ---------------------------------------------------------------------------

function start() {
  if (fadeStopTimerId !== null) {
    window.clearTimeout(fadeStopTimerId)
    fadeStopTimerId = null
  }
  // If user muted every channel to 0, restore default Hujan Malam mix cleanly
  const hasAny = Object.values(levels.value).some((v) => Number(v) > 0)
  if (!hasAny) {
    applyPreset('hujan_malam', false)
  }

  const ctx = ensureAudioGraph()
  if (!ctx) return
  if (ctx.state === 'suspended') {
    ctx.resume().catch(() => {})
  }
  isPlaying.value = true
  syncAudioGains(0.18)
  scheduleNextThunder()

  if (sleepMinutes.value > 0 && sleepRemainingSec.value > 0) {
    sleepEndMs = Date.now() + sleepRemainingSec.value * 1000
    clearSleepInterval()
    sleepTimerId = window.setInterval(tickSleepTimer, 1000)
  }
}

function pause(fadeSec = 0.25) {
  if (!isPlaying.value) return
  isPlaying.value = false
  if (thunderTimerId !== null) {
    window.clearTimeout(thunderTimerId)
    thunderTimerId = null
  }
  clearSleepInterval()
  syncAudioGains(Math.max(0.08, fadeSec * 0.35))

  if (fadeStopTimerId !== null) {
    window.clearTimeout(fadeStopTimerId)
  }
  fadeStopTimerId = window.setTimeout(() => {
    fadeStopTimerId = null
    if (!isPlaying.value && audioCtx && audioCtx.state === 'running') {
      audioCtx.suspend().catch(() => {})
    }
  }, Math.round(fadeSec * 1000 + 250))
}

function toggle() {
  if (isPlaying.value) {
    pause()
  } else {
    start()
  }
}

function setMasterVolume(val) {
  masterVolume.value = Math.max(0, Math.min(100, Math.round(Number(val) || 0)))
  syncAudioGains(0.06)
  persistState()
}

function setChannelLevel(channelId, val) {
  if (!(channelId in levels.value)) return
  levels.value = {
    ...levels.value,
    [channelId]: Math.max(0, Math.min(100, Math.round(Number(val) || 0))),
  }
  activePresetId.value = 'custom'
  syncAudioGains(0.08)
  persistState()
}

function applyPreset(presetId, autoPlay = true) {
  const preset =
    SOUND_PRESETS.find((p) => p.id === presetId) ||
    customPresets.value.find((p) => p.id === presetId)
  if (!preset) return
  activePresetId.value = preset.id
  levels.value = {
    rain_light: 0,
    rain_heavy: 0,
    brown_noise: 0,
    fireplace: 0,
    cafe: 0,
    ...(preset.levels || {}),
  }
  persistState()
  if (autoPlay && !isPlaying.value) {
    start()
  } else {
    syncAudioGains(0.16)
  }
}

function saveCustomPreset(rawLabel) {
  const label = String(rawLabel || '').trim().slice(0, 28)
  if (!label) return null
  const slug =
    'custom_' +
    label
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '') +
    '_' +
    String(Date.now()).slice(-4)
  const entry = {
    id: slug,
    label,
    levels: {
      rain_light: Math.max(0, Math.min(100, Number(levels.value.rain_light) || 0)),
      rain_heavy: Math.max(0, Math.min(100, Number(levels.value.rain_heavy) || 0)),
      brown_noise: Math.max(0, Math.min(100, Number(levels.value.brown_noise) || 0)),
      fireplace: Math.max(0, Math.min(100, Number(levels.value.fireplace) || 0)),
      cafe: Math.max(0, Math.min(100, Number(levels.value.cafe) || 0)),
    },
  }
  const next = [...customPresets.value.filter((p) => p.label.toLowerCase() !== label.toLowerCase()), entry].slice(-8)
  customPresets.value = next
  activePresetId.value = entry.id
  persistState()
  return entry
}

function deleteCustomPreset(presetId) {
  customPresets.value = customPresets.value.filter((p) => p.id !== presetId)
  if (activePresetId.value === presetId) {
    activePresetId.value = 'custom'
  }
  persistState()
}

function hydrateCustomPresets(serverList) {
  if (!Array.isArray(serverList) || !serverList.length) return
  const valid = serverList.filter((p) => p && typeof p.id === 'string' && typeof p.label === 'string' && p.levels)
  if (valid.length && !customPresets.value.length) {
    customPresets.value = valid.slice(0, 8)
    persistState()
  }
}

function setSleepTimer(minutes) {
  const clean = Math.max(0, Number(minutes) || 0)
  sleepMinutes.value = clean
  clearSleepInterval()
  if (clean <= 0) {
    sleepRemainingSec.value = 0
    sleepEndMs = 0
    return
  }
  sleepRemainingSec.value = clean * 60
  if (isPlaying.value) {
    sleepEndMs = Date.now() + clean * 60 * 1000
    sleepTimerId = window.setInterval(tickSleepTimer, 1000)
  }
}

function setSyncWithPomodoro(enabled) {
  syncWithPomodoro.value = Boolean(enabled)
  persistState()
}

function onPomodoroStateChange(running, mode) {
  if (!syncWithPomodoro.value) return
  if (running && mode === 'focus') {
    if (!isPlaying.value) start()
  } else if (isPlaying.value) {
    pause(0.6)
  }
}

export function useSoundscape() {
  const activeChannelCount = computed(
    () => Object.values(levels.value).filter((v) => Number(v) > 0).length,
  )

  const activePresetLabel = computed(() => {
    const found =
      SOUND_PRESETS.find((p) => p.id === activePresetId.value) ||
      customPresets.value.find((p) => p.id === activePresetId.value)
    return found ? found.label : 'Campuran Kustom'
  })

  const formattedSleepRemaining = computed(() => {
    const s = Math.max(0, sleepRemainingSec.value)
    if (s <= 0) return ''
    const mm = String(Math.floor(s / 60)).padStart(2, '0')
    const ss = String(s % 60).padStart(2, '0')
    return `${mm}:${ss}`
  })

  return {
    isPlaying,
    masterVolume,
    activePresetId,
    activePresetLabel,
    syncWithPomodoro,
    levels,
    customPresets,
    sleepMinutes,
    sleepRemainingSec,
    formattedSleepRemaining,
    activeChannelCount,
    start,
    pause,
    toggle,
    setMasterVolume,
    setChannelLevel,
    applyPreset,
    saveCustomPreset,
    deleteCustomPreset,
    hydrateCustomPresets,
    setSleepTimer,
    setSyncWithPomodoro,
    onPomodoroStateChange,
  }
}
