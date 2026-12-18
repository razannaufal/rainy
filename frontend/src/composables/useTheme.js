/**
 * Tahap A: Rainy Theme (Light / Dark / System) & Accent Palette Manager.
 * Applies `data-theme` and `data-accent` directly to `<html>` with instant
 * localStorage boot cache so there is zero white flash on Dark Mode startup.
 */

import { ref } from 'vue'

const STORAGE_KEY = 'rainy:appearance:v1'
const VALID_MODES = new Set(['light', 'dark', 'system'])
const VALID_ACCENTS = new Set(['cerulean', 'indigo', 'emerald', 'coral', 'amber', 'violet'])

function loadCached() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return { themeMode: 'light', accentColor: 'cerulean' }
    const parsed = JSON.parse(raw)
    return {
      themeMode: VALID_MODES.has(parsed?.themeMode) ? parsed.themeMode : 'light',
      accentColor: VALID_ACCENTS.has(parsed?.accentColor) ? parsed.accentColor : 'cerulean',
    }
  } catch {
    return { themeMode: 'light', accentColor: 'cerulean' }
  }
}

const cached = loadCached()
const themeMode = ref(cached.themeMode)
const accentColor = ref(cached.accentColor)
const resolvedTheme = ref('light')

let mediaQuery = null
let mediaListenerAttached = false

function resolveEffectiveTheme(mode) {
  if (mode === 'dark') return 'dark'
  if (mode === 'light') return 'light'
  try {
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light'
  } catch {
    return 'light'
  }
}

function applyDomAttributes() {
  if (typeof document === 'undefined') return
  const effective = resolveEffectiveTheme(themeMode.value)
  resolvedTheme.value = effective
  const root = document.documentElement
  root.dataset.theme = effective
  root.dataset.accent = accentColor.value
}

function onSystemThemeChange() {
  if (themeMode.value === 'system') {
    applyDomAttributes()
  }
}

function ensureSystemListener() {
  if (mediaListenerAttached || typeof window === 'undefined' || !window.matchMedia) return
  try {
    mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    if (typeof mediaQuery.addEventListener === 'function') {
      mediaQuery.addEventListener('change', onSystemThemeChange)
    } else if (typeof mediaQuery.addListener === 'function') {
      mediaQuery.addListener(onSystemThemeChange)
    }
    mediaListenerAttached = true
  } catch {
    // Optional
  }
}

function setAppearance(nextMode, nextAccent) {
  let changed = false
  if (nextMode !== undefined && VALID_MODES.has(String(nextMode))) {
    if (themeMode.value !== String(nextMode)) {
      themeMode.value = String(nextMode)
      changed = true
    }
  }
  if (nextAccent !== undefined && VALID_ACCENTS.has(String(nextAccent))) {
    if (accentColor.value !== String(nextAccent)) {
      accentColor.value = String(nextAccent)
      changed = true
    }
  }
  applyDomAttributes()
  ensureSystemListener()
  if (changed) {
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          themeMode: themeMode.value,
          accentColor: accentColor.value,
        }),
      )
    } catch {
      // Ignore storage errors
    }
  }
}

// Apply cached theme immediately on module load
applyDomAttributes()
ensureSystemListener()

export function useTheme() {
  return {
    themeMode,
    accentColor,
    resolvedTheme,
    setAppearance,
  }
}
