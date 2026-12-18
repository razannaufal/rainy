<template>
  <main
    class="relative flex h-screen w-screen flex-col items-center justify-end bg-transparent pb-1 overflow-hidden select-none"
    @mouseenter="onMouseEnter"
    @mouseleave="onMouseLeave"
    @contextmenu.prevent="onContextMenu"
  >
    <!-- Hover Quick-Peek Capsule -->
    <Transition name="peek">
      <div
        v-if="showPeek && !isDragging"
        class="pointer-events-none absolute top-0.5 left-1/2 z-20 -translate-x-1/2 max-w-[128px] rounded-[7px] border border-[rgba(15,23,42,0.12)] bg-white/95 px-2 py-0.5 shadow-[0_2px_8px_rgba(15,23,42,0.12)]"
      >
        <div class="metric-num flex items-center gap-1 whitespace-nowrap text-[9.5px] font-medium text-[#111318]">
          <span
            class="h-1.5 w-1.5 shrink-0 rounded-full"
            :class="statusDotClass"
          />
          <span class="truncate">{{ quickPeekText }}</span>
        </div>
      </div>
    </Transition>

    <!-- Draggable / Clickable / Edge-Dockable Rainy Mascot -->
    <div
      class="mascot-dock-wrap flex items-center justify-center pt-3"
      :class="dockWrapClasses"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerCancel"
    >
      <RainyMascot :state="mascotState" :size="108" :interactive="true" />
    </div>
  </main>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import RainyMascot from '../components/RainyMascot.vue'
import { getPywebviewApi, useRainyApi } from '../composables/useRainyApi'

const DRAG_THRESHOLD_PX = 5
// Smart Polling Lifecycle (Epic 5):
// - 30s standby when panel is hidden (saves CPU/RAM on 8 GB laptops)
// - 8s when panel is open
// - Completely paused when mascot is hidden
const AMBIENT_POLL_STANDBY_MS = 30000
const AMBIENT_POLL_ACTIVE_MS = 8000
const HOVER_REFRESH_MIN_GAP_MS = 3500
const TUCK_LEAVE_DELAY_MS = 360
const REGION_TRIM_DELAY_MS = 290

const api = useRainyApi()

const mascotState = ref('normal')
const quickPeek = ref({
  cpu_percent: null,
  ram_percent: null,
  gpu_temp_c: null,
  battery_available: false,
  battery_percent: null,
  is_charging: false,
  weather_temp_c: null,
  next_prayer_label: null,
})

const dockEdge = ref('') // '' | 'left' | 'right'
const isPeeking = ref(false)
const isHovering = ref(false)
const isPointerDown = ref(false)
const isDragging = ref(false)

let startScreenX = 0
let startScreenY = 0
let dragRafId = null
let dragStepInFlight = false
let dragStepPending = false
let pollTimer = null
let panelOpen = false
let mascotVisible = true
let lastFetchTs = 0
let tuckDelayTimer = null
let regionShrinkTimer = null

const isTucked = computed(
  () =>
    (dockEdge.value === 'left' || dockEdge.value === 'right') &&
    !isPeeking.value &&
    !isDragging.value,
)

const dockWrapClasses = computed(() => ({
  'is-tucked-right': dockEdge.value === 'right' && isTucked.value,
  'is-tucked-left': dockEdge.value === 'left' && isTucked.value,
  'is-dragging': isDragging.value,
}))

const showPeek = computed(
  () => isHovering.value && !isPointerDown.value && !isTucked.value,
)

const statusDotClass = computed(() => {
  switch (mascotState.value) {
    case 'hot':
    case 'low-battery':
      return 'bg-rose-500'
    case 'charging':
      return 'bg-emerald-500'
    case 'thinking':
      return 'bg-sky-600'
    default:
      return 'bg-sky-400'
  }
})

const quickPeekText = computed(() => {
  const q = quickPeek.value
  const parts = []

  // Phase 2+ Weather & Prayer take precedence when available
  if (q.weather_temp_c !== null && q.weather_temp_c !== undefined) {
    parts.push(`${Math.round(q.weather_temp_c)}°C`)
  } else if (q.gpu_temp_c !== null && q.gpu_temp_c !== undefined) {
    parts.push(`${Math.round(q.gpu_temp_c)}°C`)
  } else if (q.cpu_percent !== null && q.cpu_percent !== undefined) {
    parts.push(`CPU ${Math.round(q.cpu_percent)}%`)
  }

  if (q.battery_available && q.battery_percent !== null) {
    const bolt = q.is_charging ? '⚡' : ''
    parts.push(`${bolt}${Math.round(q.battery_percent)}%`)
  } else if (q.ram_percent !== null && q.ram_percent !== undefined) {
    parts.push(`RAM ${Math.round(q.ram_percent)}%`)
  }

  if (q.next_prayer_label) {
    parts.push(q.next_prayer_label)
  }

  return parts.length ? parts.join(' · ') : 'Rainy'
})

function clearDockTimers() {
  if (tuckDelayTimer !== null) {
    window.clearTimeout(tuckDelayTimer)
    tuckDelayTimer = null
  }
  if (regionShrinkTimer !== null) {
    window.clearTimeout(regionShrinkTimer)
    regionShrinkTimer = null
  }
}

function requestNativePeeking(peeking) {
  const bridge = getPywebviewApi()
  if (bridge && typeof bridge.set_mascot_peeking === 'function') {
    bridge.set_mascot_peeking(Boolean(peeking))
  }
}

function scheduleTuck(immediate = false) {
  clearDockTimers()
  if (dockEdge.value !== 'left' && dockEdge.value !== 'right') {
    isPeeking.value = false
    requestNativePeeking(true)
    return
  }

  const doTuck = () => {
    tuckDelayTimer = null
    if (isDragging.value || isPointerDown.value) return
    isPeeking.value = false
    regionShrinkTimer = window.setTimeout(() => {
      regionShrinkTimer = null
      if (!isPeeking.value && !isDragging.value && dockEdge.value) {
        requestNativePeeking(false)
      }
    }, REGION_TRIM_DELAY_MS)
  }

  if (immediate) {
    doTuck()
  } else {
    tuckDelayTimer = window.setTimeout(doTuck, TUCK_LEAVE_DELAY_MS)
  }
}

function stopAmbientPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function syncAmbientPolling() {
  stopAmbientPolling()
  if (!mascotVisible) {
    return
  }
  const intervalMs = panelOpen ? AMBIENT_POLL_ACTIVE_MS : AMBIENT_POLL_STANDBY_MS
  pollTimer = window.setInterval(fetchAmbient, intervalMs)
}

async function fetchAmbient() {
  lastFetchTs = Date.now()
  try {
    const data = await api.getAmbient()
    if (data?.mascot?.state) {
      mascotState.value = data.mascot.state
    }
    if (data?.quick_peek) {
      quickPeek.value = data.quick_peek
    }
    if (typeof data?.window?.dock_edge === 'string') {
      const nextEdge = data.window.dock_edge
      if (nextEdge !== dockEdge.value) {
        dockEdge.value = nextEdge
        if (!nextEdge) {
          clearDockTimers()
          isPeeking.value = false
        }
      }
    }
  } catch {
    // Keep last known state gracefully if backend is restarting
  }
}

function onMouseEnter() {
  isHovering.value = true
  clearDockTimers()
  if (dockEdge.value === 'left' || dockEdge.value === 'right') {
    isPeeking.value = true
    requestNativePeeking(true)
  }
  if (mascotVisible && Date.now() - lastFetchTs >= HOVER_REFRESH_MIN_GAP_MS) {
    fetchAmbient()
  }
}

function onMouseLeave() {
  isHovering.value = false
  if (
    (dockEdge.value === 'left' || dockEdge.value === 'right') &&
    !isDragging.value &&
    !isPointerDown.value
  ) {
    scheduleTuck(false)
  }
}

function onContextMenu() {
  clearDockTimers()
  if (dockEdge.value === 'left' || dockEdge.value === 'right') {
    isPeeking.value = true
  }
  const bridge = getPywebviewApi()
  if (bridge && typeof bridge.show_mascot_context_menu === 'function') {
    bridge.show_mascot_context_menu()
  }
}

function onPointerDown(e) {
  if (e.button !== 0) return
  clearDockTimers()
  isPointerDown.value = true
  isDragging.value = false
  startScreenX = e.screenX
  startScreenY = e.screenY

  if (dockEdge.value === 'left' || dockEdge.value === 'right') {
    isPeeking.value = true
  }

  try {
    e.currentTarget.setPointerCapture(e.pointerId)
  } catch {
    // Ignore if pointer capture is unsupported
  }

  const bridge = getPywebviewApi()
  if (bridge && typeof bridge.prepare_mascot_drag === 'function') {
    bridge.prepare_mascot_drag()
  }
}

function onPointerMove(e) {
  if (!isPointerDown.value) return
  const dist = Math.hypot(e.screenX - startScreenX, e.screenY - startScreenY)

  if (!isDragging.value && dist > DRAG_THRESHOLD_PX) {
    isDragging.value = true
  }

  if (isDragging.value) {
    scheduleDragStep()
  }
}

function scheduleDragStep() {
  if (dragRafId !== null) return
  dragRafId = window.requestAnimationFrame(async () => {
    dragRafId = null
    if (!isDragging.value) return
    if (dragStepInFlight) {
      dragStepPending = true
      return
    }
    const bridge = getPywebviewApi()
    if (bridge && typeof bridge.step_mascot_drag === 'function') {
      dragStepInFlight = true
      try {
        await bridge.step_mascot_drag()
      } catch {
        // Ignore transient bridge errors while dragging
      } finally {
        dragStepInFlight = false
        if (dragStepPending && isDragging.value) {
          dragStepPending = false
          scheduleDragStep()
        } else {
          dragStepPending = false
        }
      }
    }
  })
}

async function onPointerUp(e) {
  if (!isPointerDown.value) return
  const wasDragging = isDragging.value

  isPointerDown.value = false
  isDragging.value = false
  dragStepPending = false

  if (dragRafId !== null) {
    window.cancelAnimationFrame(dragRafId)
    dragRafId = null
  }

  try {
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
  } catch {
    // Ignore release errors
  }

  const bridge = getPywebviewApi()
  if (wasDragging) {
    if (bridge && typeof bridge.end_mascot_drag === 'function') {
      const res = await bridge.end_mascot_drag()
      const nextEdge = res?.dock_edge || ''
      dockEdge.value = nextEdge
      if (nextEdge === 'left' || nextEdge === 'right') {
        scheduleTuck(true)
      } else {
        clearDockTimers()
        isPeeking.value = false
      }
    }
  } else {
    // Click <= 5px threshold -> toggle floating PanelWindow
    await api.togglePanel(false)
    if (
      (dockEdge.value === 'left' || dockEdge.value === 'right') &&
      !isHovering.value
    ) {
      scheduleTuck(false)
    }
  }
}

function onPointerCancel() {
  const wasDragging = isDragging.value
  isPointerDown.value = false
  isDragging.value = false
  dragStepPending = false
  if (dragRafId !== null) {
    window.cancelAnimationFrame(dragRafId)
    dragRafId = null
  }
  if (wasDragging) {
    const bridge = getPywebviewApi()
    if (bridge && typeof bridge.end_mascot_drag === 'function') {
      bridge.end_mascot_drag()
    }
  }
}

onMounted(() => {
  // Hook called by Python main.py to immediately reflect state tests
  window.__rainySyncState = (nextState) => {
    if (typeof nextState === 'string' && nextState) {
      mascotState.value = nextState
    } else {
      fetchAmbient()
    }
  }

  // Hook called by Python main.py whenever Edge Dock changes
  window.__rainySyncDock = (payload) => {
    const edge = typeof payload === 'string' ? payload : payload?.edge || ''
    const tuckNow = Boolean(typeof payload === 'object' && payload?.tuckNow)
    dockEdge.value = edge
    clearDockTimers()
    if (edge === 'left' || edge === 'right') {
      if (tuckNow || !isHovering.value) {
        isPeeking.value = false
      } else {
        isPeeking.value = true
      }
    } else {
      isPeeking.value = false
    }
  }

  // Smart Polling hooks from Python main.py (Epic 5)
  window.__rainySetPanelOpen = (isOpen) => {
    panelOpen = Boolean(isOpen)
    syncAmbientPolling()
  }

  window.__rainySetMascotVisible = (visible) => {
    mascotVisible = Boolean(visible)
    if (mascotVisible) {
      fetchAmbient()
    }
    syncAmbientPolling()
  }

  fetchAmbient()
  syncAmbientPolling()
})

onBeforeUnmount(() => {
  clearDockTimers()
  stopAmbientPolling()
  if (dragRafId !== null) window.cancelAnimationFrame(dragRafId)
  delete window.__rainySyncState
  delete window.__rainySyncDock
  delete window.__rainySetPanelOpen
  delete window.__rainySetMascotVisible
})
</script>

<style scoped>
.mascot-dock-wrap {
  transform: translateX(0);
  transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
  will-change: transform;
}

.mascot-dock-wrap.is-dragging {
  transition: none;
}

/* Tuck smoothly into the screen edge so only Rainy's fluffy cheek peeks shyly out */
.mascot-dock-wrap.is-tucked-right {
  transform: translateX(68px);
}

.mascot-dock-wrap.is-tucked-left {
  transform: translateX(-68px);
}

.peek-enter-active,
.peek-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}

.peek-enter-from,
.peek-leave-to {
  opacity: 0;
  transform: translate(-50%, 3px);
}
</style>
