/**
 * Persistent singleton Music Player composable for Rainy.
 *
 * Unifies 3 playback sources seamlessly across tab switches and panel hide/show:
 * 1. `system`: Live Windows SMTC session (Spotify, Chrome/YouTube Music, Edge, VLC, etc.)
 * 2. `local`: Built-in HTML5 <audio> player for user's local MP3/FLAC/M4A/WAV/OGG files
 * 3. `preview`: Built-in HTML5 <audio> player for 30s iTunes previews from Search / Artist views
 *
 * Automatically fetches synced/plain lyrics from LRCLIB (or local .lrc/embedded tags)
 * and computes the real-time active lyric line index at 200ms granularity.
 */

import { computed, ref } from 'vue'
import { useRainyApi } from './useRainyApi'

const api = useRainyApi()

const SYSTEM_POLL_ACTIVE_MS = 1600
const SYSTEM_POLL_BG_MS = 4500
const TICK_INTERVAL_MS = 180

const API_BASE = window.location.protocol === 'file:' ? 'http://127.0.0.1:8765' : ''

// ---------------------------------------------------------------------------
// Singleton Reactive State
// ---------------------------------------------------------------------------

const sourceMode = ref('system') // 'system' | 'local' | 'preview'
const selectedSessionId = ref('')
const isDialogOpen = ref(false)

const systemState = ref({
  supported: true,
  available: false,
  has_track: false,
  lyrics_eligible: false,
  session_id: '',
  app_name: '',
  status: 'idle',
  is_playing: false,
  title: '',
  artist: '',
  album: '',
  position_sec: 0,
  duration_sec: 0,
  has_timeline: false,
  has_artwork: false,
  artwork_url: '',
  controls: {
    can_play: true,
    can_pause: true,
    can_toggle: true,
    can_next: true,
    can_previous: true,
    can_seek: false,
  },
  sessions: [],
  resumable_sessions: [],
  filtered_count: 0,
  server_ts_ms: 0,
})

// Internal HTML5 <audio> player state (used by `local` and `preview`)
const internalTrack = ref(null)
const internalQueue = ref([])
const internalQueueIndex = ref(-1)
const internalPlaying = ref(false)
const internalLoading = ref(false)
const internalPosition = ref(0)
const internalDuration = ref(0)
const internalError = ref('')

const volume = ref(0.85)
const muted = ref(false)
const shuffle = ref(false)
const repeatMode = ref('off') // 'off' | 'all' | 'one'

// Interpolated display position (smoothly updated every 180ms)
const displayPosition = ref(0)
const controlBusy = ref(false)

// Lyrics state
const lyrics = ref({
  available: false,
  synced: false,
  instrumental: false,
  source: '',
  lrclib_id: null,
  track_name: '',
  artist_name: '',
  album_name: '',
  duration_sec: null,
  synced_lines: [],
  plain_lines: [],
  candidates: [],
  query_used: null,
  error: '',
  stale: false,
})
const lyricsLoading = ref(false)
const lyricsKey = ref('')

// Local library state
const localLibrary = ref({
  available: true,
  default_music_dir: '',
  folders: [],
  explicit_files_count: 0,
  count: 0,
  tracks: [],
})
const localLibraryLoading = ref(false)
const localLibraryLoaded = ref(false)

// Artist profile overlay state
const artistProfile = ref(null)
const artistLoading = ref(false)
const artistError = ref('')

// Internal non-reactive timers / audio element
let audioEl = null
let systemPollTimer = null
let tickTimer = null
let activeMusicTab = false
let systemPollInFlight = false
let systemAnchorPos = 0
let systemAnchorLocalMs = 0
let lyricsReqSeq = 0
let artistReqSeq = 0

function resolveMediaUrl(url) {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  return `${API_BASE}${url}`
}

// ---------------------------------------------------------------------------
// Singleton HTML5 Audio Engine
// ---------------------------------------------------------------------------

function ensureAudioElement() {
  if (audioEl !== null) return audioEl
  const el = new Audio()
  el.preload = 'metadata'
  el.volume = muted.value ? 0 : volume.value

  el.addEventListener('loadstart', () => {
    internalLoading.value = true
    internalError.value = ''
  })
  el.addEventListener('canplay', () => {
    internalLoading.value = false
    if (Number.isFinite(el.duration) && el.duration > 0) {
      internalDuration.value = el.duration
    }
  })
  el.addEventListener('loadedmetadata', () => {
    if (Number.isFinite(el.duration) && el.duration > 0) {
      internalDuration.value = el.duration
    }
  })
  el.addEventListener('play', () => {
    internalPlaying.value = true
    internalLoading.value = false
  })
  el.addEventListener('pause', () => {
    internalPlaying.value = false
  })
  el.addEventListener('timeupdate', () => {
    if (sourceMode.value !== 'system') {
      internalPosition.value = el.currentTime || 0
      displayPosition.value = internalPosition.value
      pushLocalLyricToOverlayIfNeeded()
    }
  })
  el.addEventListener('ended', () => {
    internalPlaying.value = false
    if (sourceMode.value === 'local') {
      if (repeatMode.value === 'one') {
        el.currentTime = 0
        el.play().catch(() => {})
      } else {
        playNextInternal(true)
      }
    } else if (sourceMode.value === 'preview') {
      if (repeatMode.value === 'one') {
        el.currentTime = 0
        el.play().catch(() => {})
      } else {
        internalPosition.value = 0
        displayPosition.value = 0
      }
    }
  })
  el.addEventListener('error', () => {
    internalPlaying.value = false
    internalLoading.value = false
    if (sourceMode.value === 'local') {
      internalError.value = 'File audio lokal tidak ditemukan atau rusak. Muat ulang pustaka musik.'
    } else {
      internalError.value = 'Audio preview tidak dapat diputar saat ini.'
    }
  })

  audioEl = el
  return el
}

function pauseInternalAudio() {
  if (audioEl && !audioEl.paused) {
    try {
      audioEl.pause()
    } catch {
      // Ignore pause errors
    }
  }
  internalPlaying.value = false
}

// ---------------------------------------------------------------------------
// Computed Active Track & Unified Player Interface
// ---------------------------------------------------------------------------

const currentTrack = computed(() => {
  if (sourceMode.value === 'system') {
    const s = systemState.value
    if (!s.has_track) return null
    return {
      id: s.session_id || 'system',
      source: 'system',
      sourceLabel: s.app_name || 'Windows Media',
      title: s.title || '',
      artist: s.artist || '',
      artist_id: '',
      album: s.album || '',
      artwork_url: resolveMediaUrl(s.artwork_url),
      duration_sec: s.duration_sec || 0,
      has_timeline: Boolean(s.has_timeline),
      can_seek: Boolean(s.controls?.can_seek && s.duration_sec > 0),
      can_next: Boolean(s.controls?.can_next),
      can_previous: Boolean(s.controls?.can_previous),
      track_url: '',
      local_track_id: null,
    }
  }

  const t = internalTrack.value
  if (!t) return null
  const isPreview = sourceMode.value === 'preview'
  return {
    id: t.id,
    source: sourceMode.value,
    sourceLabel: isPreview ? 'Preview 30 dtk' : 'Musik Lokal',
    title: t.title || '',
    artist: t.artist || '',
    artist_id: t.artist_id || '',
    album: t.album || '',
    artwork_url: resolveMediaUrl(t.artwork_url),
    duration_sec: internalDuration.value || (isPreview ? 30 : t.duration_sec || 0),
    full_duration_sec: t.duration_sec || 0,
    has_timeline: true,
    can_seek: Boolean(t.stream_url || t.preview_url),
    can_next: internalQueue.value.length > 1,
    can_previous: internalQueue.value.length > 1 || internalPosition.value > 3,
    track_url: t.track_url || '',
    has_audio: Boolean(t.stream_url || t.preview_url),
    local_track_id: sourceMode.value === 'local' ? t.id : null,
  }
})

const isPlaying = computed(() => {
  if (sourceMode.value === 'system') {
    return Boolean(systemState.value.is_playing && systemState.value.has_track)
  }
  return internalPlaying.value
})

const durationSec = computed(() => {
  if (sourceMode.value === 'system') {
    return Number(systemState.value.duration_sec || 0)
  }
  return Number(internalDuration.value || internalTrack.value?.duration_sec || 0)
})

const progressPercent = computed(() => {
  const dur = durationSec.value
  if (!dur || dur <= 0) return 0
  return Math.max(0, Math.min(100, (displayPosition.value / dur) * 100))
})

const isSyncedKaraokeActive = computed(
  () => Boolean(lyrics.value.available && lyrics.value.synced && sourceMode.value !== 'preview'),
)

const activeLyricIndex = computed(() => {
  if (!isSyncedKaraokeActive.value) return -1
  const lines = lyrics.value.synced_lines
  if (!Array.isArray(lines) || !lines.length) return -1
  const pos = displayPosition.value + 0.25
  let idx = -1
  for (let i = 0; i < lines.length; i += 1) {
    if (lines[i].time_sec <= pos) {
      idx = i
    } else {
      break
    }
  }
  return idx
})

const hasActiveSystemSession = computed(
  () => Boolean(systemState.value.available && systemState.value.has_track),
)

const resumableSessions = computed(() =>
  Array.isArray(systemState.value.resumable_sessions)
    ? systemState.value.resumable_sessions
    : [],
)

// ---------------------------------------------------------------------------
// Lyrics Engine
// ---------------------------------------------------------------------------

function resetLyricsState() {
  lyrics.value = {
    available: false,
    synced: false,
    instrumental: false,
    source: '',
    lrclib_id: null,
    track_name: '',
    artist_name: '',
    album_name: '',
    duration_sec: null,
    synced_lines: [],
    plain_lines: [],
    candidates: [],
    query_used: null,
    error: '',
    stale: false,
  }
}

async function fetchLyricsForCurrent(options = {}) {
  const track = currentTrack.value
  const targetTitle = (options.title ?? track?.title ?? '').trim()
  const targetArtist = (options.artist ?? track?.artist ?? '').trim()
  const targetAlbum = (options.album ?? track?.album ?? '').trim()
  const targetDuration = options.duration ?? track?.full_duration_sec ?? track?.duration_sec ?? null
  const localTrackId = options.local_track_id ?? track?.local_track_id ?? null
  const candidateId = options.candidate_id ?? null
  const forceRefresh = Boolean(options.refresh)

  if (!targetTitle && candidateId === null) {
    lyricsKey.value = ''
    resetLyricsState()
    return
  }

  const nextKey = `${localTrackId || ''}|${targetTitle.toLowerCase()}|${targetArtist.toLowerCase()}`
  if (!forceRefresh && candidateId === null && !options.manual && nextKey === lyricsKey.value && (lyrics.value.available || lyrics.value.error)) {
    return
  }

  lyricsKey.value = nextKey
  const reqId = ++lyricsReqSeq
  lyricsLoading.value = true

  try {
    const res = await api.getMusicLyrics({
      title: targetTitle,
      artist: targetArtist,
      album: targetAlbum,
      duration: targetDuration,
      local_track_id: localTrackId,
      candidate_id: candidateId,
      refresh: forceRefresh,
      manual: Boolean(options.manual),
    })
    if (reqId !== lyricsReqSeq) return
    if (res && typeof res === 'object') {
      // Preserve candidates list when switching between candidates
      const prevCandidates = lyrics.value.candidates || []
      lyrics.value = {
        ...res,
        candidates:
          Array.isArray(res.candidates) && res.candidates.length > 0
            ? res.candidates
            : candidateId !== null
              ? prevCandidates
              : [],
      }
    }
  } catch {
    if (reqId !== lyricsReqSeq) return
    resetLyricsState()
    lyrics.value.error = 'Gagal menghubungi layanan lirik.'
  } finally {
    if (reqId === lyricsReqSeq) {
      lyricsLoading.value = false
    }
  }
}

// ---------------------------------------------------------------------------
// System SMTC Polling & Timeline Interpolation
// ---------------------------------------------------------------------------

let lastPushedLocalLine = ''
let lastPushTs = 0

function pushLocalLyricToOverlayIfNeeded() {
  if (sourceMode.value !== 'local') {
    if (lastPushedLocalLine) {
      lastPushedLocalLine = ''
      api.pushOverlayLyric({ active: false, line: '', source: 'local' }).catch(() => {})
    }
    return
  }
  const idx = activeLyricIndex.value
  const line =
    internalPlaying.value && isSyncedKaraokeActive.value && idx >= 0
      ? String(lyrics.value.synced_lines[idx]?.text || '')
      : ''
  const now = Date.now()
  if (line !== lastPushedLocalLine || (line && now - lastPushTs > 3500)) {
    lastPushedLocalLine = line
    lastPushTs = now
    api
      .pushOverlayLyric({
        active: Boolean(line),
        line,
        title: internalTrack.value?.title || '',
        artist: internalTrack.value?.artist || '',
        source: 'local',
      })
      .catch(() => {})
  }
}

function syncDisplayTick() {
  if (sourceMode.value === 'system') {
    const s = systemState.value
    if (!s.has_track) {
      displayPosition.value = 0
      return
    }
    if (s.is_playing && systemAnchorLocalMs > 0) {
      const elapsed = Math.max(0, (Date.now() - systemAnchorLocalMs) / 1000)
      const next = systemAnchorPos + elapsed
      displayPosition.value = s.duration_sec > 0 ? Math.min(s.duration_sec, next) : next
    } else {
      displayPosition.value = systemAnchorPos
    }
  } else if (audioEl && !audioEl.paused) {
    internalPosition.value = audioEl.currentTime || 0
    displayPosition.value = internalPosition.value
    pushLocalLyricToOverlayIfNeeded()
  }
}

function ensureTickerRunning() {
  if (tickTimer !== null) return
  tickTimer = window.setInterval(syncDisplayTick, TICK_INTERVAL_MS)
}

function stopTicker() {
  if (tickTimer !== null) {
    window.clearInterval(tickTimer)
    tickTimer = null
  }
}

async function pollSystemNowPlaying({ allowPaused = false } = {}) {
  if (systemPollInFlight) return
  systemPollInFlight = true
  try {
    const data = await api.getMusicNowPlaying(selectedSessionId.value, allowPaused)
    if (!data || typeof data !== 'object') return

    // Clear stale preferred session if that app has closed or disappeared
    if (
      selectedSessionId.value &&
      Array.isArray(data.sessions) &&
      !data.sessions.some((s) => s.id === selectedSessionId.value)
    ) {
      selectedSessionId.value = ''
    }

    const prevKey = `${systemState.value.title || ''}|${systemState.value.artist || ''}`
    const prevHadTrack = Boolean(systemState.value.has_track)
    systemState.value = data
    systemAnchorPos = Number(data.position_sec || 0)
    systemAnchorLocalMs = Date.now()

    if (sourceMode.value === 'system') {
      displayPosition.value = systemAnchorPos
      const nextKey = `${data.title || ''}|${data.artist || ''}`
      if (data.has_track) {
        if (data.lyrics_eligible === false) {
          if (nextKey !== prevKey || !prevHadTrack) {
            lyricsKey.value = nextKey
            resetLyricsState()
            lyrics.value.error =
              'Pencarian lirik otomatis dilewati untuk audio ini. Gunakan Cari Manual jika diperlukan.'
          }
        } else if (nextKey !== prevKey || (!lyricsKey.value && !lyricsLoading.value)) {
          fetchLyricsForCurrent()
        }
      } else if (prevHadTrack || lyricsKey.value || lyrics.value.available || lyrics.value.error) {
        lyricsReqSeq += 1
        lyricsLoading.value = false
        lyricsKey.value = ''
        resetLyricsState()
      }
    }
  } catch {
    // Keep last state gracefully if backend hiccups
  } finally {
    systemPollInFlight = false
  }
}

function restartSystemPolling() {
  if (systemPollTimer !== null) {
    window.clearInterval(systemPollTimer)
    systemPollTimer = null
  }
  const interval = activeMusicTab ? SYSTEM_POLL_ACTIVE_MS : SYSTEM_POLL_BG_MS
  systemPollTimer = window.setInterval(pollSystemNowPlaying, interval)
}

function setMusicTabActive(active) {
  activeMusicTab = Boolean(active)
  if (activeMusicTab) {
    ensureTickerRunning()
    pollSystemNowPlaying()
    restartSystemPolling()
    if (!localLibraryLoaded.value) {
      loadLocalLibrary()
    }
  } else {
    restartSystemPolling()
    if (!internalPlaying.value && !systemState.value.is_playing) {
      stopTicker()
    }
  }
}

function startBackgroundMonitoring() {
  ensureTickerRunning()
  pollSystemNowPlaying()
  restartSystemPolling()
}

function stopAllMonitoring() {
  if (systemPollTimer !== null) {
    window.clearInterval(systemPollTimer)
    systemPollTimer = null
  }
  stopTicker()
}

// ---------------------------------------------------------------------------
// Playback Actions (Unified across System / Local / Preview)
// ---------------------------------------------------------------------------

async function switchToSystemMode(sessionId = '', { allowPaused = false } = {}) {
  if (sessionId) {
    selectedSessionId.value = sessionId
  }
  pauseInternalAudio()
  sourceMode.value = 'system'
  lyricsKey.value = ''
  await pollSystemNowPlaying({ allowPaused })
  if (systemState.value.has_track && systemState.value.lyrics_eligible !== false) {
    fetchLyricsForCurrent()
  } else if (!systemState.value.has_track) {
    resetLyricsState()
  }
}

async function resumeIdleSession(sessionId) {
  if (!sessionId || controlBusy.value) return
  controlBusy.value = true
  try {
    pauseInternalAudio()
    sourceMode.value = 'system'
    selectedSessionId.value = sessionId
    lyricsKey.value = ''
    const res = await api.controlMusic({
      action: 'play',
      session_id: sessionId,
    })
    if (res?.now_playing) {
      systemState.value = res.now_playing
      systemAnchorPos = Number(res.now_playing.position_sec || 0)
      systemAnchorLocalMs = Date.now()
      displayPosition.value = systemAnchorPos
      if (res.now_playing.has_track && res.now_playing.lyrics_eligible !== false) {
        fetchLyricsForCurrent()
      }
    } else {
      await pollSystemNowPlaying({ allowPaused: true })
    }
  } finally {
    controlBusy.value = false
  }
}

async function playLocalTrack(track, queueList = null) {
  if (!track) return
  const list = Array.isArray(queueList) && queueList.length ? queueList : localLibrary.value.tracks
  internalQueue.value = list
  internalQueueIndex.value = Math.max(0, list.findIndex((t) => t.id === track.id))
  internalTrack.value = track
  sourceMode.value = 'local'
  internalError.value = ''
  internalPosition.value = 0
  internalDuration.value = Number(track.duration_sec || 0)
  displayPosition.value = 0

  const el = ensureAudioElement()
  el.src = resolveMediaUrl(track.stream_url)
  el.currentTime = 0
  ensureTickerRunning()
  el.play().catch(() => {
    internalPlaying.value = false
    internalError.value = 'Pemutaran otomatis diblokir browser. Tekan Putar untuk memulai.'
  })

  lyricsKey.value = ''
  fetchLyricsForCurrent()
}

async function playSearchTrack(track, queueList = null, { autoPlay = true } = {}) {
  if (!track) return
  const list = Array.isArray(queueList) && queueList.length ? queueList : [track]
  internalQueue.value = list
  internalQueueIndex.value = Math.max(0, list.findIndex((t) => t.id === track.id))
  internalTrack.value = track
  sourceMode.value = 'preview'
  internalError.value = ''
  internalPosition.value = 0
  internalDuration.value = track.preview_url ? 30 : Number(track.duration_sec || 0)
  displayPosition.value = 0

  const el = ensureAudioElement()
  if (track.preview_url) {
    el.src = track.preview_url
    el.currentTime = 0
    ensureTickerRunning()
    if (autoPlay) {
      el.play().catch(() => {
        internalPlaying.value = false
        internalError.value = 'Preview audio gagal diputar. Tekan Putar untuk mencoba lagi.'
      })
    } else {
      pauseInternalAudio()
    }
  } else {
    pauseInternalAudio()
    el.removeAttribute('src')
    internalError.value = 'Preview audio tidak tersedia untuk lagu ini, lirik tetap ditampilkan.'
  }

  lyricsKey.value = ''
  fetchLyricsForCurrent()
}

async function togglePlayPause() {
  if (sourceMode.value === 'system') {
    if (controlBusy.value) return
    controlBusy.value = true
    try {
      const res = await api.controlMusic({
        action: 'play_pause',
        session_id: selectedSessionId.value || systemState.value.session_id || null,
      })
      if (res?.now_playing) {
        systemState.value = res.now_playing
        systemAnchorPos = Number(res.now_playing.position_sec || 0)
        systemAnchorLocalMs = Date.now()
        displayPosition.value = systemAnchorPos
      } else {
        await pollSystemNowPlaying()
      }
    } finally {
      controlBusy.value = false
    }
    return
  }

  const el = ensureAudioElement()
  if (!el.src) return
  if (el.paused) {
    ensureTickerRunning()
    internalError.value = ''
    el.play().catch(() => {
      internalPlaying.value = false
      internalError.value = 'Audio gagal diputar saat ini.'
    })
  } else {
    el.pause()
  }
}

async function playNextInternal(fromAutoEnd = false) {
  const queue = internalQueue.value
  if (!queue.length) return
  let nextIdx = internalQueueIndex.value + 1
  if (shuffle.value && queue.length > 1) {
    do {
      nextIdx = Math.floor(Math.random() * queue.length)
    } while (nextIdx === internalQueueIndex.value)
  } else if (nextIdx >= queue.length) {
    if (repeatMode.value === 'all' || !fromAutoEnd) {
      nextIdx = 0
    } else {
      return
    }
  }
  const target = queue[nextIdx]
  if (!target) return
  if (sourceMode.value === 'local') {
    await playLocalTrack(target, queue)
  } else {
    await playSearchTrack(target, queue, { autoPlay: true })
  }
}

async function nextTrack() {
  if (sourceMode.value === 'system') {
    if (controlBusy.value) return
    controlBusy.value = true
    try {
      const res = await api.controlMusic({
        action: 'next',
        session_id: selectedSessionId.value || systemState.value.session_id || null,
      })
      if (res?.now_playing) {
        systemState.value = res.now_playing
        systemAnchorPos = Number(res.now_playing.position_sec || 0)
        systemAnchorLocalMs = Date.now()
        displayPosition.value = systemAnchorPos
        lyricsKey.value = ''
        fetchLyricsForCurrent()
      } else {
        await pollSystemNowPlaying()
      }
    } finally {
      controlBusy.value = false
    }
    return
  }
  await playNextInternal(false)
}

async function previousTrack() {
  if (sourceMode.value === 'system') {
    if (controlBusy.value) return
    controlBusy.value = true
    try {
      const res = await api.controlMusic({
        action: 'previous',
        session_id: selectedSessionId.value || systemState.value.session_id || null,
      })
      if (res?.now_playing) {
        systemState.value = res.now_playing
        systemAnchorPos = Number(res.now_playing.position_sec || 0)
        systemAnchorLocalMs = Date.now()
        displayPosition.value = systemAnchorPos
        lyricsKey.value = ''
        fetchLyricsForCurrent()
      } else {
        await pollSystemNowPlaying()
      }
    } finally {
      controlBusy.value = false
    }
    return
  }

  const el = ensureAudioElement()
  if (el.currentTime > 3) {
    el.currentTime = 0
    internalPosition.value = 0
    displayPosition.value = 0
    return
  }
  const queue = internalQueue.value
  if (!queue.length) return
  const prevIdx =
    internalQueueIndex.value > 0 ? internalQueueIndex.value - 1 : queue.length - 1
  const target = queue[prevIdx]
  if (!target) return
  if (sourceMode.value === 'local') {
    await playLocalTrack(target, queue)
  } else {
    await playSearchTrack(target, queue, { autoPlay: true })
  }
}

async function seekTo(seconds) {
  const dur = durationSec.value
  const target = Math.max(0, dur > 0 ? Math.min(dur, Number(seconds) || 0) : Number(seconds) || 0)

  if (sourceMode.value === 'system') {
    if (!systemState.value.controls?.can_seek) return
    displayPosition.value = target
    systemAnchorPos = target
    systemAnchorLocalMs = Date.now()
    try {
      const res = await api.controlMusic({
        action: 'seek',
        session_id: selectedSessionId.value || systemState.value.session_id || null,
        position_sec: target,
      })
      if (res?.now_playing) {
        systemState.value = res.now_playing
        systemAnchorPos = Number(res.now_playing.position_sec || target)
        systemAnchorLocalMs = Date.now()
      }
    } catch {
      // Ignore transient seek failures
    }
    return
  }

  const el = ensureAudioElement()
  if (!el.src) return
  try {
    el.currentTime = target
    internalPosition.value = target
    displayPosition.value = target
  } catch {
    // Ignore seek error while loading
  }
}

function setVolume(nextVal) {
  const clamped = Math.max(0, Math.min(1, Number(nextVal) || 0))
  volume.value = clamped
  if (clamped > 0 && muted.value) {
    muted.value = false
  }
  if (audioEl) {
    audioEl.volume = muted.value ? 0 : clamped
  }
}

function toggleMute() {
  muted.value = !muted.value
  if (audioEl) {
    audioEl.volume = muted.value ? 0 : volume.value
  }
}

function toggleShuffle() {
  shuffle.value = !shuffle.value
}

function cycleRepeat() {
  if (repeatMode.value === 'off') repeatMode.value = 'all'
  else if (repeatMode.value === 'all') repeatMode.value = 'one'
  else repeatMode.value = 'off'
}

// ---------------------------------------------------------------------------
// Local Library & Artist Profile Actions
// ---------------------------------------------------------------------------

async function loadLocalLibrary() {
  localLibraryLoading.value = true
  try {
    const res = await api.getLocalMusicLibrary()
    if (res && typeof res === 'object') {
      localLibrary.value = res
      localLibraryLoaded.value = true
    }
  } catch {
    // Keep resilient
  } finally {
    localLibraryLoading.value = false
  }
}

async function pickLocalMusic(mode = 'folder') {
  isDialogOpen.value = true
  try {
    const res = await api.pickLocalMusic(mode)
    if (res?.library) {
      localLibrary.value = res.library
      localLibraryLoaded.value = true
    } else if (res?.ok && !res?.cancelled) {
      await loadLocalLibrary()
    }
    return res
  } finally {
    // Tiny grace delay so window blur right as dialog closes doesn't hide panel
    window.setTimeout(() => {
      isDialogOpen.value = false
    }, 350)
  }
}

async function addLocalFolder(path) {
  const res = await api.addMusicFolder(path)
  if (res && typeof res === 'object') {
    localLibrary.value = res
    localLibraryLoaded.value = true
  }
  return res
}

async function removeLocalFolder(path) {
  const res = await api.removeMusicFolder(path)
  if (res && typeof res === 'object') {
    localLibrary.value = res
  }
  return res
}

async function openArtist(artistName, artistId = '') {
  const cleanName = (artistName || '').trim()
  if (!cleanName && !artistId) return
  const reqId = ++artistReqSeq
  artistLoading.value = true
  artistError.value = ''
  artistProfile.value = {
    name: cleanName || 'Memuat artis...',
    artist_id: artistId || '',
    genre: '',
    artwork_url: '',
    tracks: [],
    albums: [],
  }
  try {
    const res = await api.getMusicArtist({ name: cleanName, artist_id: artistId })
    if (reqId !== artistReqSeq) return
    if (res?.available) {
      artistProfile.value = res
    } else {
      artistError.value = res?.error || 'Info artis belum ditemukan.'
    }
  } catch {
    if (reqId !== artistReqSeq) return
    artistError.value = 'Gagal memuat halaman artis.'
  } finally {
    if (reqId === artistReqSeq) {
      artistLoading.value = false
    }
  }
}

function closeArtist() {
  artistProfile.value = null
  artistError.value = ''
}

export function formatDuration(seconds) {
  const s = Math.max(0, Math.floor(Number(seconds) || 0))
  const m = Math.floor(s / 60)
  const rem = s % 60
  return `${m}:${String(rem).padStart(2, '0')}`
}

export function useMusicPlayer() {
  return {
    sourceMode,
    selectedSessionId,
    isDialogOpen,
    systemState,
    currentTrack,
    isPlaying,
    internalLoading,
    internalError,
    displayPosition,
    durationSec,
    progressPercent,
    controlBusy,
    volume,
    muted,
    shuffle,
    repeatMode,
    lyrics,
    lyricsLoading,
    isSyncedKaraokeActive,
    activeLyricIndex,
    hasActiveSystemSession,
    resumableSessions,
    localLibrary,
    localLibraryLoading,
    artistProfile,
    artistLoading,
    artistError,

    setMusicTabActive,
    startBackgroundMonitoring,
    stopAllMonitoring,
    pollSystemNowPlaying,
    switchToSystemMode,
    resumeIdleSession,
    playLocalTrack,
    playSearchTrack,
    togglePlayPause,
    nextTrack,
    previousTrack,
    seekTo,
    setVolume,
    toggleMute,
    toggleShuffle,
    cycleRepeat,
    fetchLyricsForCurrent,
    loadLocalLibrary,
    pickLocalMusic,
    addLocalFolder,
    removeLocalFolder,
    openArtist,
    closeArtist,
  }
}
