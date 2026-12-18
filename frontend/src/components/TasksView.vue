<template>
  <div class="space-y-3">
    <!-- Phase 5B Sub-Navigation: Fokus & Tugas | Clipboard | Catatan -->
    <div class="flex items-center justify-between gap-2">
      <div class="r-segment text-[11.5px]" role="tablist" aria-label="Alat produktivitas">
        <button
          v-for="sub in subTabs"
          :key="sub.id"
          type="button"
          role="tab"
          :aria-selected="activeSubTab === sub.id"
          @click="activeSubTab = sub.id"
          class="r-segment-item px-2.5 py-1"
          :class="{ 'is-active': activeSubTab === sub.id }"
        >
          {{ sub.label }}
        </button>
      </div>
    </div>

    <!-- SUB-TAB 2: Smart Clipboard History -->
    <ClipboardPanel
      v-if="activeSubTab === 'clipboard'"
      @ask-rainy="$emit('ask-rainy', $event)"
    />

    <!-- SUB-TAB 3: Quick Scratchpad Notes -->
    <ScratchpadPanel
      v-else-if="activeSubTab === 'notes'"
      @todos-changed="onNotesCreatedTodos"
    />

    <!-- SUB-TAB 1: Pomodoro Focus Timer & To-Do List -->
    <template v-else>
    <!-- 1. Pomodoro Focus Timer (Focal Hero Anchor) -->
    <section
      class="p-3.5 transition-colors duration-200"
      :class="timer.isRunning.value ? 'r-surface-warm' : 'r-surface-sky'"
    >
      <div class="flex items-center justify-between gap-2">
        <div class="r-segment text-[11.5px]">
          <button
            v-for="m in modeList"
            :key="m.id"
            type="button"
            @click="timer.selectMode(m.id)"
            class="r-segment-item px-2.5 py-1"
            :class="{ 'is-active': timer.mode.value === m.id }"
          >
            {{ m.label }} {{ m.minutes }}m
          </button>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            @click="soundscape.toggle()"
            class="r-btn h-6.5 px-2 text-[11px]"
            :class="soundscape.isPlaying.value ? 'r-btn-active' : 'r-btn-secondary'"
            :aria-pressed="soundscape.isPlaying.value"
            :title="soundscape.isPlaying.value ? 'Matikan suara hujan fokus' : 'Putar suara hujan fokus (offline)'"
          >
            <CloudRain class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
            <span>Hujan</span>
          </button>
          <span
            class="metric-num inline-flex items-center gap-1 text-[11.5px] font-semibold text-[var(--r-muted)]"
            title="Sesi fokus selesai"
          >
            <Timer class="h-3.5 w-3.5 text-[var(--r-subtle)]" :stroke-width="1.8" aria-hidden="true" />
            {{ timer.completedFocusCount.value }}
          </span>
        </div>
      </div>

      <div class="mt-4 flex items-center justify-between gap-3">
        <div>
          <div class="metric-num text-[36px] font-semibold tracking-[-0.04em] text-[var(--r-ink)] leading-none">
            {{ timer.formattedTime.value }}
          </div>
          <p class="mt-1.5 text-[12px] font-medium text-[var(--r-muted)]">
            {{
              timer.justFinishedLabel.value ||
              (timer.isRunning.value ? 'Sesi fokus berjalan' : 'Siap dimulai')
            }}
          </p>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            @click="timer.toggle()"
            class="r-btn h-8 px-3.5 text-[12.5px]"
            :class="timer.isRunning.value ? 'r-btn-warn' : 'r-btn-primary'"
          >
            <Pause v-if="timer.isRunning.value" class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
            <Play v-else class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
            <span>{{ timer.isRunning.value ? 'Jeda' : 'Mulai' }}</span>
          </button>

          <button
            type="button"
            @click="timer.toggleMute()"
            class="r-btn r-btn-secondary h-8 w-8 !p-0"
            :aria-label="timer.soundMuted.value ? 'Aktifkan suara alarm timer' : 'Bisukan suara alarm timer'"
            :title="timer.soundMuted.value ? 'Suara alarm dibisukan (klik untuk nyalakan)' : 'Bisukan suara alarm'"
          >
            <VolumeX v-if="timer.soundMuted.value" class="h-3.5 w-3.5 text-[var(--r-subtle)]" :stroke-width="1.85" aria-hidden="true" />
            <Volume2 v-else class="h-3.5 w-3.5 text-[var(--r-muted)]" :stroke-width="1.85" aria-hidden="true" />
          </button>

          <button
            type="button"
            @click="timer.reset()"
            class="r-btn r-btn-secondary h-8 w-8 !p-0"
            aria-label="Reset timer Pomodoro"
            title="Reset timer"
          >
            <RotateCcw class="h-3.5 w-3.5 text-[var(--r-muted)]" :stroke-width="1.85" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div class="r-bar-track mt-3.5">
        <div
          class="r-bar-fill"
          :class="timer.isRunning.value ? 'bg-[var(--r-blush)]' : 'bg-[var(--r-accent)]'"
          :style="{ width: `${timer.progressPercent.value}%` }"
        />
      </div>
    </section>

    <!-- 2. Local SQLite To-Do List -->
    <section class="r-surface overflow-hidden">
      <!-- Header -->
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line)] px-3.5 py-2.5">
        <div class="flex items-center gap-2">
          <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)]">
            Daftar Tugas
          </h2>
          <span class="metric-num text-[11.5px] text-[var(--r-muted)]">
            {{ summary.active }} aktif
          </span>
        </div>

        <button
          v-if="summary.completed > 0"
          type="button"
          @click="clearCompleted"
          class="text-[11.5px] font-semibold text-[var(--r-bad)] hover:underline"
        >
          Hapus selesai ({{ summary.completed }})
        </button>
      </div>

      <!-- Error Notice -->
      <div
        v-if="todoError"
        role="alert"
        class="flex items-center justify-between gap-2 border-b border-[rgba(185,28,28,0.18)] bg-[var(--r-bad-bg)] px-3.5 py-1.5 text-[11.5px] text-[var(--r-bad)]"
      >
        <span class="truncate">{{ todoError }}</span>
        <button
          type="button"
          @click="loadTodos"
          class="shrink-0 font-semibold underline"
        >
          Muat ulang
        </button>
      </div>

      <!-- Quick-Add Composer -->
      <form
        class="border-b border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-3.5 py-2.5 space-y-2"
        @submit.prevent="submitTodo"
      >
        <div class="flex items-center gap-2">
          <input
            v-model="draftTitle"
            type="text"
            placeholder="Tambah tugas baru..."
            aria-label="Judul tugas baru"
            maxlength="160"
            class="r-input h-8 w-full px-2.5 text-[12.5px]"
          />
          <button
            type="submit"
            :disabled="!draftTitle.trim() || saving"
            class="r-btn r-btn-primary h-8 shrink-0 px-3 text-[12px]"
          >
            <Plus class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
            <span>Tambah</span>
          </button>
        </div>

        <div class="flex items-center justify-between gap-2">
          <!-- Quiet Priority Selector with Semantic Dots -->
          <div class="r-segment text-[11px]" role="group" aria-label="Prioritas tugas">
            <button
              v-for="p in priorityOptions"
              :key="p.value"
              type="button"
              @click="draftPriority = p.value"
              class="r-segment-item inline-flex items-center gap-1.5 px-2 py-0.5"
              :class="{ 'is-active': draftPriority === p.value }"
            >
              <span class="h-1.5 w-1.5 rounded-full" :class="p.dotClass" aria-hidden="true" />
              <span>{{ p.label }}</span>
            </button>
          </div>

          <!-- Optional Due Time -->
          <label class="r-input inline-flex h-7 items-center px-2">
            <input
              v-model="draftDue"
              type="time"
              aria-label="Target jam selesai (opsional)"
              class="metric-num bg-transparent text-[11px] font-medium text-[var(--r-ink-2)] focus:outline-none"
              title="Target jam selesai (opsional)"
            />
          </label>
        </div>
      </form>

      <!-- Clean Text Filter Bar -->
      <div class="flex items-center gap-4 border-b border-[var(--r-line)] px-3.5">
        <button
          v-for="f in filterTabs"
          :key="f.id"
          type="button"
          @click="filter = f.id"
          class="relative py-2 text-[12px] font-semibold transition-colors"
          :class="
            filter === f.id
              ? 'text-[var(--r-ink)]'
              : 'text-[var(--r-muted)] hover:text-[var(--r-ink)]'
          "
        >
          {{ f.label }}
          <span
            v-if="filter === f.id"
            class="absolute right-0 bottom-0 left-0 h-[2px] rounded-full bg-[var(--r-accent)]"
          />
        </button>
      </div>

      <!-- Task List (Hairline Rows) -->
      <div v-if="loading" class="py-6 text-center text-[12px] text-[var(--r-subtle)]">
        Memuat tugas...
      </div>

      <ul v-else-if="filteredItems.length" class="r-rows">
        <li
          v-for="item in filteredItems"
          :key="item.id"
          class="group px-3.5 py-2.5 transition-colors hover:bg-[var(--r-surface-subtle)]"
        >
          <!-- Inline Quick Edit Form -->
          <form
            v-if="editingId === item.id"
            class="space-y-2"
            @submit.prevent="saveEdit(item.id)"
            @keydown.esc.stop="cancelEdit"
          >
            <input
              v-model="editTitle"
              type="text"
              maxlength="160"
              aria-label="Edit judul tugas"
              class="r-input h-8 w-full px-2.5 text-[12.5px]"
              autofocus
            />
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-1.5">
                <div class="r-segment text-[10.5px]">
                  <button
                    v-for="p in priorityOptions"
                    :key="`ed-${p.value}`"
                    type="button"
                    @click="editPriority = p.value"
                    class="r-segment-item px-1.5 py-0.5"
                    :class="{ 'is-active': editPriority === p.value }"
                  >
                    {{ p.label }}
                  </button>
                </div>
                <label class="r-input inline-flex h-6.5 items-center px-1.5">
                  <input
                    v-model="editDue"
                    type="time"
                    aria-label="Edit jam target"
                    class="metric-num bg-transparent text-[10.5px] font-medium text-[var(--r-ink-2)] focus:outline-none"
                  />
                </label>
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <button
                  type="submit"
                  :disabled="!editTitle.trim() || savingEdit"
                  class="r-btn r-btn-primary h-6.5 px-2 text-[11px]"
                >
                  Simpan
                </button>
                <button
                  type="button"
                  @click="cancelEdit"
                  class="r-btn r-btn-quiet h-6.5 px-1.5 text-[11px]"
                >
                  Batal
                </button>
              </div>
            </div>
          </form>

          <!-- Standard Task Row -->
          <div v-else class="flex items-center justify-between gap-2">
            <button
              type="button"
              @click="toggleItem(item.id)"
              :aria-pressed="Boolean(item.is_done)"
              class="flex flex-1 items-start gap-2.5 text-left min-w-0"
            >
              <span
                class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-[5px] border transition-colors"
                :class="
                  item.is_done
                    ? 'border-[var(--r-accent)] bg-[var(--r-accent)] text-white'
                    : 'border-[var(--r-line-strong)] bg-white group-hover:border-[var(--r-accent)]'
                "
              >
                <Check v-if="item.is_done" class="h-2.5 w-2.5" :stroke-width="3" aria-hidden="true" />
              </span>

              <div class="min-w-0 flex-1">
                <div
                  class="text-[12.5px] font-medium leading-snug break-words"
                  :class="item.is_done ? 'line-through text-[var(--r-subtle)]' : 'text-[var(--r-ink)]'"
                >
                  {{ item.title }}
                </div>
                <div class="mt-0.5 flex items-center gap-2 text-[11px] text-[var(--r-muted)]">
                  <span class="inline-flex items-center gap-1">
                    <span class="h-1.5 w-1.5 rounded-full" :class="priorityDotClass(item.priority)" aria-hidden="true" />
                    <span>{{ priorityLabel(item.priority) }}</span>
                  </span>
                  <span
                    v-if="item.due_time"
                    class="metric-num inline-flex items-center gap-1 text-[var(--r-subtle)]"
                  >
                    <Clock class="h-2.5 w-2.5" :stroke-width="1.8" aria-hidden="true" />
                    {{ item.due_time }}
                  </span>
                </div>
              </div>
            </button>

            <div class="flex items-center gap-0.5 shrink-0">
              <button
                type="button"
                @click="startEdit(item)"
                class="r-icon-btn !h-6 !w-6 opacity-60 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100"
                :aria-label="`Edit tugas ${item.title}`"
                title="Edit cepat"
              >
                <Pencil class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
              </button>
              <button
                type="button"
                @click="removeItem(item.id)"
                class="r-icon-btn !h-6 !w-6 opacity-60 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100 hover:!text-[var(--r-bad)]"
                :aria-label="`Hapus tugas ${item.title}`"
                title="Hapus tugas"
              >
                <Trash2 class="h-3.5 w-3.5" :stroke-width="1.75" aria-hidden="true" />
              </button>
            </div>
          </div>
        </li>
      </ul>

      <div v-else class="px-4 py-7 text-center">
        <p class="text-[12.5px] font-medium text-[var(--r-ink-2)]">
          {{ filter === 'done' ? 'Belum ada tugas selesai' : 'Belum ada tugas' }}
        </p>
        <p class="mt-0.5 text-[11.5px] text-[var(--r-subtle)]">
          {{ filter === 'done' ? 'Centang tugas aktif untuk menandainya selesai.' : 'Tulis tugas di atas lalu tekan Enter.' }}
        </p>
      </div>
    </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { Check, Clock, CloudRain, Pause, Pencil, Play, Plus, RotateCcw, Timer, Trash2, Volume2, VolumeX } from 'lucide-vue-next'
import ClipboardPanel from './ClipboardPanel.vue'
import ScratchpadPanel from './ScratchpadPanel.vue'
import { FOCUS_MODES, useFocusTimer } from '../composables/useFocusTimer'
import { useRainyApi } from '../composables/useRainyApi'
import { useSoundscape } from '../composables/useSoundscape'

const props = defineProps({
  requestedSubTab: {
    type: String,
    default: 'todos',
  },
  subTabSignal: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits(['todos-changed', 'ask-rainy'])

const subTabs = [
  { id: 'todos', label: 'Fokus & Tugas' },
  { id: 'clipboard', label: 'Clipboard' },
  { id: 'notes', label: 'Catatan' },
]

const activeSubTab = ref('todos')

const api = useRainyApi()
const timer = useFocusTimer()
const soundscape = useSoundscape()

const modeList = computed(() => timer.focusModes.value)

const priorityOptions = [
  { value: 'high', label: 'Tinggi', dotClass: 'bg-[#b91c1c]' },
  { value: 'medium', label: 'Sedang', dotClass: 'bg-[#b45309]' },
  { value: 'low', label: 'Rendah', dotClass: 'bg-[var(--r-accent)]' },
]

const items = ref([])
const summary = ref({ total: 0, active: 0, completed: 0 })
const loading = ref(true)
const saving = ref(false)
const filter = ref('all')
const todoError = ref('')

const draftTitle = ref('')
const draftPriority = ref('medium')
const draftDue = ref('')

const editingId = ref(null)
const editTitle = ref('')
const editPriority = ref('medium')
const editDue = ref('')
const savingEdit = ref(false)

const filterTabs = computed(() => [
  { id: 'all', label: `Semua (${summary.value.total})` },
  { id: 'active', label: `Aktif (${summary.value.active})` },
  { id: 'done', label: `Selesai (${summary.value.completed})` },
])

const filteredItems = computed(() => {
  if (filter.value === 'active') return items.value.filter((t) => !t.is_done)
  if (filter.value === 'done') return items.value.filter((t) => t.is_done)
  return items.value
})

function applyTodoResponse(data) {
  if (!data) return
  if (Array.isArray(data.items)) items.value = data.items
  if (data.summary) {
    summary.value = data.summary
    emit('todos-changed', data.summary.active)
  }
}

async function loadTodos() {
  loading.value = true
  todoError.value = ''
  try {
    const data = await api.getTodos(true)
    applyTodoResponse(data)
  } catch {
    todoError.value = 'Gagal memuat daftar tugas dari database lokal.'
  } finally {
    loading.value = false
  }
}

async function submitTodo() {
  const title = draftTitle.value.trim()
  if (!title || saving.value) return
  saving.value = true
  todoError.value = ''
  try {
    const res = await api.createTodo({
      title,
      priority: draftPriority.value,
      due_time: draftDue.value || null,
    })
    applyTodoResponse(res)
    draftTitle.value = ''
    draftDue.value = ''
  } catch {
    todoError.value = 'Gagal menyimpan tugas baru. Coba lagi.'
  } finally {
    saving.value = false
  }
}

async function toggleItem(id) {
  todoError.value = ''
  try {
    const res = await api.toggleTodo(id)
    applyTodoResponse(res)
  } catch {
    todoError.value = 'Gagal memperbarui status tugas.'
  }
}

function startEdit(item) {
  editingId.value = item.id
  editTitle.value = item.title || ''
  editPriority.value = item.priority || 'medium'
  editDue.value = item.due_time || ''
}

function cancelEdit() {
  editingId.value = null
  editTitle.value = ''
  editDue.value = ''
}

async function saveEdit(id) {
  const cleanTitle = editTitle.value.trim()
  if (!cleanTitle || savingEdit.value) return
  savingEdit.value = true
  todoError.value = ''
  try {
    const res = await api.updateTodo(id, {
      title: cleanTitle,
      priority: editPriority.value,
      due_time: editDue.value || '',
    })
    applyTodoResponse(res)
    cancelEdit()
  } catch {
    todoError.value = 'Gagal memperbarui tugas.'
  } finally {
    savingEdit.value = false
  }
}

async function removeItem(id) {
  if (editingId.value === id) cancelEdit()
  todoError.value = ''
  try {
    const res = await api.deleteTodo(id)
    applyTodoResponse(res)
  } catch {
    todoError.value = 'Gagal menghapus tugas.'
  }
}

async function clearCompleted() {
  todoError.value = ''
  try {
    const res = await api.clearCompletedTodos()
    applyTodoResponse(res)
  } catch {
    todoError.value = 'Gagal menghapus tugas selesai.'
  }
}

function priorityLabel(p) {
  if (p === 'high') return 'Tinggi'
  if (p === 'low') return 'Rendah'
  return 'Sedang'
}

function priorityDotClass(p) {
  if (p === 'high') return 'bg-[#b91c1c]'
  if (p === 'low') return 'bg-[var(--r-accent)]'
  return 'bg-[#b45309]'
}

function onNotesCreatedTodos(activeCount) {
  emit('todos-changed', activeCount)
  loadTodos()
}

watch(
  () => props.subTabSignal,
  () => {
    if (props.requestedSubTab && ['todos', 'clipboard', 'notes'].includes(props.requestedSubTab)) {
      activeSubTab.value = props.requestedSubTab
    }
  },
)

onMounted(() => {
  if (props.requestedSubTab && ['todos', 'clipboard', 'notes'].includes(props.requestedSubTab)) {
    activeSubTab.value = props.requestedSubTab
  }
  loadTodos()
})
</script>
