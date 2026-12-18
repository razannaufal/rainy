/**
 * Lightweight API & pywebview bridge helper for Rainy Phase 1.
 * All telemetry requests stay strictly on localhost (127.0.0.1:8765).
 */

const API_BASE =
  window.location.protocol === 'file:'
    ? 'http://127.0.0.1:8765'
    : ''

async function requestJson(path, options = {}) {
  const controller = new AbortController()
  const timeoutMs = options.timeoutMs ?? 9000
  const externalSignal = options.signal
  const onExternalAbort = () => controller.abort()
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort()
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true })
    }
  }
  const timer = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const { signal: _ignoredSignal, timeoutMs: _ignoredTimeout, ...fetchOpts } = options
    const res = await fetch(`${API_BASE}${path}`, {
      headers: {
        'Content-Type': 'application/json',
        ...(fetchOpts.headers || {}),
      },
      ...fetchOpts,
      signal: controller.signal,
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try {
        const body = await res.json()
        if (body?.detail) detail = body.detail
      } catch {
        // Keep HTTP status fallback
      }
      throw new Error(detail)
    }
    return await res.json()
  } finally {
    clearTimeout(timer)
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort)
    }
  }
}

export function getPywebviewApi() {
  return window.pywebview && window.pywebview.api ? window.pywebview.api : null
}

export function useRainyApi() {
  return {
    getHealth: () => requestJson('/api/health', { timeoutMs: 4000 }),

    getTelemetry: (includeProcesses = false) =>
      requestJson(
        `/api/dashboard/telemetry?include_processes=${includeProcesses ? 'true' : 'false'}`,
        { timeoutMs: 6000 },
      ),

    getAmbient: () => requestJson('/api/dashboard/ambient', { timeoutMs: 5000 }),

    getDailyBriefing: () => requestJson('/api/briefing', { timeoutMs: 8000 }),

    getCareStatus: () => requestJson('/api/care/status', { timeoutMs: 5000 }),

    ackCareNudge: (nudgeId = '', resetEyeBreak = false) =>
      requestJson('/api/care/ack', {
        method: 'POST',
        body: JSON.stringify({ nudge_id: nudgeId, reset_eye_break: Boolean(resetEyeBreak) }),
        timeoutMs: 4000,
      }),

    pushOverlayLyric: (payload) =>
      requestJson('/api/overlay/lyric', {
        method: 'POST',
        body: JSON.stringify(payload),
        timeoutMs: 3000,
      }),

    getOverlayState: () => requestJson('/api/overlay/state', { timeoutMs: 4000 }),

    getWeather: (refresh = false) =>
      requestJson(`/api/weather?refresh=${refresh ? 'true' : 'false'}`, { timeoutMs: 12000 }),

    detectLocation: (apply = false) =>
      requestJson(`/api/location/detect?apply=${apply ? 'true' : 'false'}`, { timeoutMs: 9000 }),

    getPrayer: (refresh = false) =>
      requestJson(`/api/prayer?refresh=${refresh ? 'true' : 'false'}`, { timeoutMs: 12000 }),

    getTodos: (includeDone = true) =>
      requestJson(`/api/todos?include_done=${includeDone ? 'true' : 'false'}`, { timeoutMs: 5000 }),

    createTodo: (payload) =>
      requestJson('/api/todos', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),

    updateTodo: (id, payload) =>
      requestJson(`/api/todos/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),

    toggleTodo: (id) =>
      requestJson(`/api/todos/${id}/toggle`, {
        method: 'POST',
      }),

    deleteTodo: (id) =>
      requestJson(`/api/todos/${id}`, {
        method: 'DELETE',
      }),

    clearCompletedTodos: () =>
      requestJson('/api/todos/completed', {
        method: 'DELETE',
      }),

    getNews: (category = 'tech', refresh = false) =>
      requestJson(
        `/api/news?category=${encodeURIComponent(category)}&refresh=${refresh ? 'true' : 'false'}`,
        { timeoutMs: 14000 },
      ),

    getTechStocks: (refresh = false) =>
      requestJson(
        `/api/stocks?refresh=${refresh ? 'true' : 'false'}`,
        { timeoutMs: 14000 },
      ),

    getMusicNowPlaying: (sessionId = '', allowPaused = false) => {
      const params = new URLSearchParams()
      if (sessionId) params.set('session_id', sessionId)
      if (allowPaused) params.set('allow_paused', 'true')
      const qs = params.toString() ? `?${params.toString()}` : ''
      return requestJson(`/api/music/now-playing${qs}`, { timeoutMs: 5000 })
    },

    controlMusic: ({ action, session_id = null, position_sec = null }) =>
      requestJson('/api/music/control', {
        method: 'POST',
        body: JSON.stringify({ action, session_id, position_sec }),
        timeoutMs: 6000,
      }),

    getMusicLyrics: ({
      title = '',
      artist = '',
      album = '',
      duration = null,
      local_track_id = null,
      candidate_id = null,
      refresh = false,
      manual = false,
    }) => {
      const params = new URLSearchParams()
      if (title) params.set('title', title)
      if (artist) params.set('artist', artist)
      if (album) params.set('album', album)
      if (duration !== null && duration !== undefined && duration > 0) {
        params.set('duration', String(Math.round(duration)))
      }
      if (local_track_id) params.set('local_track_id', local_track_id)
      if (candidate_id !== null && candidate_id !== undefined) {
        params.set('candidate_id', String(candidate_id))
      }
      if (refresh) params.set('refresh', 'true')
      if (manual) params.set('manual', 'true')
      return requestJson(`/api/music/lyrics?${params.toString()}`, { timeoutMs: 12000 })
    },

    searchMusic: (q, limit = 12) =>
      requestJson(
        `/api/music/search?q=${encodeURIComponent(q)}&limit=${limit}`,
        { timeoutMs: 12000 },
      ),

    getMusicArtist: ({ name = '', artist_id = '' }) => {
      const params = new URLSearchParams()
      if (name) params.set('name', name)
      if (artist_id) params.set('artist_id', artist_id)
      return requestJson(`/api/music/artist?${params.toString()}`, { timeoutMs: 12000 })
    },

    getLocalMusicLibrary: () =>
      requestJson('/api/music/local/library', { timeoutMs: 10000 }),

    addMusicFolder: (path) =>
      requestJson('/api/music/local/folders', {
        method: 'POST',
        body: JSON.stringify({ path }),
        timeoutMs: 10000,
      }),

    removeMusicFolder: (path) =>
      requestJson(`/api/music/local/folders?path=${encodeURIComponent(path)}`, {
        method: 'DELETE',
        timeoutMs: 10000,
      }),

    removeLocalMusicFile: (trackId) =>
      requestJson(`/api/music/local/files/${encodeURIComponent(trackId)}`, {
        method: 'DELETE',
        timeoutMs: 10000,
      }),

    pickLocalMusic: (mode = 'folder') =>
      requestJson('/api/music/local/pick', {
        method: 'POST',
        body: JSON.stringify({ mode }),
        timeoutMs: 125000,
      }),

    getLastSpeedtest: () => requestJson('/api/network/speedtest/last', { timeoutMs: 4000 }),

    runSpeedtest: (signal = undefined) =>
      requestJson('/api/network/speedtest', {
        method: 'POST',
        timeoutMs: 24000,
        signal,
      }),

    cancelSpeedtest: () =>
      requestJson('/api/network/speedtest/cancel', {
        method: 'POST',
        timeoutMs: 4000,
      }),

    openExternalUrl: (url) =>
      requestJson('/api/open-url', {
        method: 'POST',
        body: JSON.stringify({ url }),
        timeoutMs: 4000,
      }),

    getSettings: () => requestJson('/api/settings', { timeoutMs: 5000 }),

    updateSettings: (payload) =>
      requestJson('/api/settings', {
        method: 'PUT',
        body: JSON.stringify(payload),
      }),

    saveGeminiApiKey: (apiKey, allowUnverifiedOffline = false) =>
      requestJson('/api/settings/api-key', {
        method: 'POST',
        body: JSON.stringify({
          api_key: apiKey,
          allow_unverified_offline: Boolean(allowUnverifiedOffline),
        }),
        timeoutMs: 12000,
      }),

    deleteGeminiApiKey: () =>
      requestJson('/api/settings/api-key', {
        method: 'DELETE',
        timeoutMs: 6000,
      }),

    getAutoStart: () => requestJson('/api/system/autostart', { timeoutMs: 5000 }),

    setAutoStart: (enabled) =>
      requestJson('/api/system/autostart', {
        method: 'POST',
        body: JSON.stringify({ enabled: Boolean(enabled) }),
        timeoutMs: 6000,
      }),

    createShortcut: (location = 'desktop') =>
      requestJson('/api/system/shortcut', {
        method: 'POST',
        body: JSON.stringify({ location }),
        timeoutMs: 12000,
      }),

    openLogsFolder: () =>
      requestJson('/api/system/open-logs', {
        method: 'POST',
        timeoutMs: 5000,
      }),

    getChatHistory: (limit = 60) =>
      requestJson(`/api/chat/history?limit=${limit}`, { timeoutMs: 6000 }),

    clearChatHistory: () =>
      requestJson('/api/chat/history', {
        method: 'DELETE',
        timeoutMs: 6000,
      }),

    sendChatSync: (message, imageToken = null) =>
      requestJson('/api/chat', {
        method: 'POST',
        body: JSON.stringify({ message, image_token: imageToken || null }),
        timeoutMs: 90000,
      }),

    streamChat: async (message, handlers = {}, signal = undefined, imageToken = null) => {
      const res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, image_token: imageToken || null }),
        signal,
      })

      if (!res.ok || !res.body) {
        let detail = `HTTP ${res.status}`
        try {
          const body = await res.json()
          if (body?.detail) detail = body.detail
        } catch {
          // Ignore non-JSON error
        }
        throw new Error(detail)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      const dispatchBlock = (block) => {
        const lines = block.split(/\r?\n/)
        let eventName = 'message'
        const dataLines = []
        for (const line of lines) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim()
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trimStart())
          }
        }
        if (!dataLines.length) return
        let payload = {}
        try {
          payload = JSON.parse(dataLines.join('\n'))
        } catch {
          payload = { raw: dataLines.join('\n') }
        }

        if (eventName === 'status') handlers.onStatus?.(payload)
        else if (eventName === 'tool_start') handlers.onToolStart?.(payload)
        else if (eventName === 'tool_done') handlers.onToolDone?.(payload)
        else if (eventName === 'token') handlers.onToken?.(payload)
        else if (eventName === 'done') handlers.onDone?.(payload)
        else if (eventName === 'error') handlers.onError?.(payload)
      }

      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const parts = buffer.split(/\r?\n\r?\n/)
        buffer = parts.pop() || ''
        for (const block of parts) {
          if (block.trim()) dispatchBlock(block)
        }
      }

      buffer += decoder.decode()
      if (buffer.trim()) {
        dispatchBlock(buffer)
      }
    },

    // Phase 5: Command Palette, Smart Clipboard, Scratchpad Notes & Rainy Vision
    queryPalette: (q = '') =>
      requestJson(`/api/palette/query?q=${encodeURIComponent(q)}`, { timeoutMs: 4000 }),

    launchApp: (entryId) =>
      requestJson('/api/palette/launch', {
        method: 'POST',
        body: JSON.stringify({ entry_id: entryId }),
        timeoutMs: 6000,
      }),

    copyTextToClipboard: (text) =>
      requestJson('/api/palette/copy', {
        method: 'POST',
        body: JSON.stringify({ text: String(text ?? '') }),
        timeoutMs: 4000,
      }),

    getClipboard: ({ q = '', type = '', limit = 50 } = {}) => {
      const params = new URLSearchParams()
      if (q) params.set('q', q)
      if (type) params.set('type', type)
      params.set('limit', String(limit))
      return requestJson(`/api/clipboard?${params.toString()}`, { timeoutMs: 5000 })
    },

    toggleClipboard: (enabled) =>
      requestJson('/api/clipboard/toggle', {
        method: 'POST',
        body: JSON.stringify({ enabled: Boolean(enabled) }),
        timeoutMs: 5000,
      }),

    copyClipboardItem: (itemId) =>
      requestJson(`/api/clipboard/copy/${itemId}`, {
        method: 'POST',
        timeoutMs: 5000,
      }),

    pinClipboardItem: (itemId) =>
      requestJson(`/api/clipboard/${itemId}/pin`, {
        method: 'POST',
        timeoutMs: 5000,
      }),

    deleteClipboardItem: (itemId) =>
      requestJson(`/api/clipboard/${itemId}`, {
        method: 'DELETE',
        timeoutMs: 5000,
      }),

    clearUnpinnedClipboard: () =>
      requestJson('/api/clipboard/unpinned', {
        method: 'DELETE',
        timeoutMs: 5000,
      }),

    getNotes: (q = '') => {
      const qs = q ? `?q=${encodeURIComponent(q)}` : ''
      return requestJson(`/api/notes${qs}`, { timeoutMs: 5000 })
    },

    createNote: (payload) =>
      requestJson('/api/notes', {
        method: 'POST',
        body: JSON.stringify(payload),
        timeoutMs: 5000,
      }),

    updateNote: (noteId, payload) =>
      requestJson(`/api/notes/${noteId}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
        timeoutMs: 5000,
      }),

    deleteNote: (noteId) =>
      requestJson(`/api/notes/${noteId}`, {
        method: 'DELETE',
        timeoutMs: 5000,
      }),

    convertNoteToTodos: (noteId, priority = 'medium') =>
      requestJson(`/api/notes/${noteId}/to-todos`, {
        method: 'POST',
        body: JSON.stringify({ priority }),
        timeoutMs: 6000,
      }),

    captureVision: (mode = 'region') =>
      requestJson('/api/vision/capture', {
        method: 'POST',
        body: JSON.stringify({ mode }),
        timeoutMs: 95000,
      }),

    deleteVision: (token) =>
      requestJson(`/api/vision/${encodeURIComponent(token)}`, {
        method: 'DELETE',
        timeoutMs: 4000,
      }),

    getGeminiUsage: () =>
      requestJson('/api/gemini/usage', { timeoutMs: 5000 }),

    resetGeminiUsage: () =>
      requestJson('/api/gemini/usage', {
        method: 'DELETE',
        timeoutMs: 5000,
      }),

    setTestMascotState: (state) =>
      requestJson('/api/mascot/test-state', {
        method: 'POST',
        body: JSON.stringify({ state }),
      }),

    getWindowState: () => requestJson('/api/window/state', { timeoutMs: 4000 }),

    togglePanel: async (focusChat = false) => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.toggle_panel === 'function') {
        return bridge.toggle_panel(focusChat)
      }
      return requestJson('/api/window/toggle-panel', {
        method: 'POST',
        body: JSON.stringify({ focus_chat: focusChat }),
      })
    },

    hidePanel: async (force = false) => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.hide_panel === 'function') {
        return bridge.hide_panel(force)
      }
      return requestJson('/api/window/hide-panel', {
        method: 'POST',
        body: JSON.stringify({ force }),
      })
    },

    resetMascotPosition: async () => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.reset_mascot_position === 'function') {
        return bridge.reset_mascot_position()
      }
      return requestJson('/api/window/reset-mascot', {
        method: 'POST',
      })
    },

    setMascotVisibility: async (visible) => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.set_mascot_visibility === 'function') {
        return bridge.set_mascot_visibility(Boolean(visible))
      }
      return requestJson('/api/window/mascot-visibility', {
        method: 'POST',
        body: JSON.stringify({ visible: Boolean(visible) }),
      })
    },

    toggleMascotVisibility: async () => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.toggle_mascot_visibility === 'function') {
        return bridge.toggle_mascot_visibility()
      }
      return requestJson('/api/window/mascot-visibility', {
        method: 'POST',
        body: JSON.stringify({}),
      })
    },

    saveOpenaiApiKey: (apiKey) =>
      requestJson('/api/settings/openai-key', {
        method: 'POST',
        body: JSON.stringify({ api_key: apiKey }),
      }),

    deleteOpenaiApiKey: () =>
      requestJson('/api/settings/openai-key', { method: 'DELETE' }),

    testAiProvider: ({ provider, base_url, api_key = '' }) =>
      requestJson('/api/ai/provider/test', {
        method: 'POST',
        body: JSON.stringify({ provider, base_url, api_key }),
        timeoutMs: 9000,
      }),

    runMacroStep: (step) =>
      requestJson('/api/macros/run-step', {
        method: 'POST',
        body: JSON.stringify({ step }),
        timeoutMs: 6000,
      }),

    dockMascot: async (edge = '') => {
      const bridge = getPywebviewApi()
      if (bridge && typeof bridge.set_mascot_dock_edge === 'function') {
        return bridge.set_mascot_dock_edge(String(edge || ''))
      }
      return requestJson('/api/window/dock-mascot', {
        method: 'POST',
        body: JSON.stringify({ edge: String(edge || '') }),
      })
    },
  }
}
