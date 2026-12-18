<template>
  <div class="space-y-2.5">
    <!-- Note Switcher Strip + New Note -->
    <div class="flex items-center gap-1.5">
      <div class="rainy-scroll flex flex-1 items-center gap-1 overflow-x-auto pb-0.5">
        <button
          v-for="note in notes"
          :key="note.id"
          type="button"
          @click="selectNote(note)"
          class="r-btn h-7 shrink-0 max-w-[130px] px-2.5 text-[11.5px]"
          :class="activeNote?.id === note.id ? 'r-btn-active' : 'r-btn-secondary'"
        >
          <Pin
            v-if="note.is_pinned"
            class="h-2.5 w-2.5 shrink-0 text-[var(--r-blush)]"
            :stroke-width="2.2"
            aria-hidden="true"
          />
          <span class="truncate">{{ note.title }}</span>
        </button>
      </div>

      <button
        type="button"
        @click="createNewNote"
        :disabled="creating"
        class="r-btn r-btn-primary h-7 shrink-0 px-2.5 text-[11.5px]"
        aria-label="Buat catatan kilat baru"
      >
        <Plus class="h-3.5 w-3.5" :stroke-width="2.1" aria-hidden="true" />
        <span>Baru</span>
      </button>
    </div>

    <!-- Error Notice -->
    <div
      v-if="errorMsg"
      role="alert"
      class="flex items-center justify-between gap-2 rounded-[9px] border border-[rgba(185,28,28,0.2)] bg-[var(--r-bad-bg)] px-3 py-1.5 text-[11.5px] text-[var(--r-bad)]"
    >
      <span class="truncate">{{ errorMsg }}</span>
      <button type="button" @click="errorMsg = ''" class="shrink-0 font-semibold underline">
        Tutup
      </button>
    </div>

    <!-- Active Note Editor -->
    <section v-if="activeNote" class="r-surface overflow-hidden">
      <!-- Editor Header -->
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3 py-2">
        <input
          v-model="draftTitle"
          type="text"
          maxlength="120"
          placeholder="Judul catatan..."
          aria-label="Judul catatan kilat"
          class="min-w-0 flex-1 bg-transparent text-[13px] font-bold text-[var(--r-ink)] placeholder:text-[var(--r-subtle)] focus:outline-none"
          @input="scheduleSave"
        />

        <div class="flex items-center gap-1 shrink-0">
          <span class="text-[10.5px] font-medium text-[var(--r-muted)] mr-0.5">
            {{ saveStatusLabel }}
          </span>
          <button
            type="button"
            @click="togglePinActive"
            class="r-icon-btn !h-6 !w-6"
            :class="{ 'is-active': activeNote.is_pinned }"
            :aria-label="activeNote.is_pinned ? 'Lepas pin catatan' : 'Pin catatan'"
            title="Pin catatan"
          >
            <Pin class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
          </button>
          <button
            type="button"
            @click="removeActiveNote"
            class="r-icon-btn !h-6 !w-6 hover:!text-[var(--r-bad)]"
            aria-label="Hapus catatan ini"
            title="Hapus catatan"
          >
            <Trash2 class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
          </button>
        </div>
      </div>

      <!-- Auto-Saving Textarea -->
      <div class="p-3">
        <textarea
          v-model="draftContent"
          rows="10"
          placeholder="Tulis catatan cepat, ide rapat, atau daftar poin (- item)... Tersimpan otomatis ke database lokal."
          aria-label="Isi catatan kilat"
          class="rainy-scroll w-full resize-none bg-transparent text-[12.5px] leading-[1.6] text-[var(--r-ink)] placeholder:text-[var(--r-subtle)] focus:outline-none select-text"
          @input="scheduleSave"
        />
      </div>

      <!-- Editor Footer Actions -->
      <div class="flex items-center justify-between gap-2 border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-3 py-2">
        <span v-if="actionFeedback" class="truncate text-[11px] font-semibold text-[var(--r-ok)]">
          {{ actionFeedback }}
        </span>
        <span v-else class="metric-num text-[11px] text-[var(--r-subtle)]">
          {{ draftContent.length }} karakter
        </span>

        <div class="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            @click="copyActiveNote"
            :disabled="!draftContent.trim()"
            class="r-btn r-btn-secondary h-7 px-2.5 text-[11px]"
          >
            <Copy class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
            <span>Salin</span>
          </button>

          <button
            type="button"
            @click="convertToTodos"
            :disabled="!draftContent.trim() || converting"
            class="r-btn r-btn-active h-7 px-2.5 text-[11px]"
            title="Ubah setiap baris catatan menjadi item di Daftar Tugas"
          >
            <ListTodo class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
            <span>{{ converting ? 'Membuat...' : 'Jadi Tugas' }}</span>
          </button>
        </div>
      </div>
    </section>

    <!-- Loading / Empty State -->
    <section v-else class="r-surface px-5 py-8 text-center">
      <div v-if="loading" class="text-[12px] text-[var(--r-muted)]">
        Memuat catatan kilat...
      </div>
      <template v-else>
        <div class="mx-auto flex h-11 w-11 items-center justify-center rounded-[12px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] text-[var(--r-accent)]">
          <NotebookPen class="h-5 w-5" :stroke-width="1.8" aria-hidden="true" />
        </div>
        <h3 class="mt-3 text-[13.5px] font-bold text-[var(--r-ink)]">
          Catatan Kilat (Scratchpad)
        </h3>
        <p class="mx-auto mt-1 max-w-[290px] text-[12px] leading-relaxed text-[var(--r-muted)]">
          Simpan ide cepat, draft pesan, atau poin rapat tanpa membuka Notepad. Baris catatan bisa diubah langsung jadi Daftar Tugas.
        </p>
        <button
          type="button"
          @click="createNewNote"
          :disabled="creating"
          class="r-btn r-btn-primary mt-4 h-8 px-3.5 text-[12px]"
        >
          <Plus class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
          <span>Buat Catatan Pertama</span>
        </button>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Copy, ListTodo, NotebookPen, Pin, Plus, Trash2 } from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

const emit = defineEmits(['todos-changed'])

const api = useRainyApi()

const notes = ref([])
const activeNote = ref(null)
const draftTitle = ref('')
const draftContent = ref('')
const loading = ref(true)
const creating = ref(false)
const saving = ref(false)
const converting = ref(false)
const dirty = ref(false)
const errorMsg = ref('')
const actionFeedback = ref('')

let saveTimer = null

const saveStatusLabel = computed(() => {
  if (saving.value) return 'Menyimpan...'
  if (dirty.value) return 'Belum disimpan'
  return 'Tersimpan'
})

function setFeedback(msg) {
  actionFeedback.value = msg
  window.setTimeout(() => {
    if (actionFeedback.value === msg) actionFeedback.value = ''
  }, 2800)
}

function selectNote(note) {
  if (dirty.value && activeNote.value) {
    flushSave()
  }
  activeNote.value = note
  draftTitle.value = note?.title || ''
  draftContent.value = note?.content || ''
  dirty.value = false
}

async function loadNotes() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await api.getNotes()
    const list = Array.isArray(res?.items) ? res.items : []
    notes.value = list
    if (list.length) {
      const existing = activeNote.value
        ? list.find((n) => n.id === activeNote.value.id)
        : null
      selectNote(existing || list[0])
    } else {
      activeNote.value = null
      draftTitle.value = ''
      draftContent.value = ''
    }
  } catch {
    errorMsg.value = 'Gagal memuat catatan lokal.'
  } finally {
    loading.value = false
  }
}

async function createNewNote() {
  if (creating.value) return
  if (dirty.value) await flushSave()
  creating.value = true
  errorMsg.value = ''
  try {
    const idx = notes.value.length + 1
    const res = await api.createNote({
      title: idx === 1 ? 'Catatan Cepat' : `Catatan #${idx}`,
      content: '',
    })
    if (Array.isArray(res?.items)) {
      notes.value = res.items
    }
    if (res?.item) {
      selectNote(res.item)
    }
  } catch {
    errorMsg.value = 'Gagal membuat catatan baru.'
  } finally {
    creating.value = false
  }
}

function scheduleSave() {
  dirty.value = true
  if (saveTimer !== null) window.clearTimeout(saveTimer)
  saveTimer = window.setTimeout(flushSave, 450)
}

async function flushSave() {
  if (saveTimer !== null) {
    window.clearTimeout(saveTimer)
    saveTimer = null
  }
  if (!activeNote.value || !dirty.value) return
  const targetId = activeNote.value.id
  const payload = {
    title: draftTitle.value.trim() || 'Tanpa Judul',
    content: draftContent.value,
  }
  saving.value = true
  try {
    const res = await api.updateNote(targetId, payload)
    if (res?.item) {
      const idx = notes.value.findIndex((n) => n.id === targetId)
      if (idx >= 0) notes.value[idx] = res.item
      if (activeNote.value?.id === targetId) {
        activeNote.value = res.item
      }
    }
    dirty.value = false
  } catch {
    errorMsg.value = 'Gagal menyimpan perubahan catatan.'
  } finally {
    saving.value = false
  }
}

async function togglePinActive() {
  if (!activeNote.value) return
  await flushSave()
  try {
    const res = await api.updateNote(activeNote.value.id, {
      is_pinned: !activeNote.value.is_pinned,
    })
    if (res?.item) {
      await loadNotes()
    }
  } catch {
    errorMsg.value = 'Gagal mengubah pin catatan.'
  }
}

async function removeActiveNote() {
  if (!activeNote.value) return
  const targetId = activeNote.value.id
  dirty.value = false
  if (saveTimer !== null) {
    window.clearTimeout(saveTimer)
    saveTimer = null
  }
  try {
    const res = await api.deleteNote(targetId)
    const list = Array.isArray(res?.items) ? res.items : []
    notes.value = list
    if (list.length) {
      selectNote(list[0])
    } else {
      activeNote.value = null
      draftTitle.value = ''
      draftContent.value = ''
    }
  } catch {
    errorMsg.value = 'Gagal menghapus catatan.'
  }
}

async function copyActiveNote() {
  if (!draftContent.value.trim()) return
  try {
    await api.copyTextToClipboard(draftContent.value)
    setFeedback('Catatan tersalin ke clipboard.')
  } catch {
    errorMsg.value = 'Gagal menyalin catatan.'
  }
}

async function convertToTodos() {
  if (!activeNote.value || converting.value) return
  await flushSave()
  converting.value = true
  errorMsg.value = ''
  try {
    const res = await api.convertNoteToTodos(activeNote.value.id, 'medium')
    if (res?.ok) {
      setFeedback(`${res.created_count} baris ditambahkan ke Daftar Tugas.`)
      if (typeof res?.todos_summary?.active === 'number') {
        emit('todos-changed', res.todos_summary.active)
      }
    }
  } catch (err) {
    errorMsg.value = err?.message || 'Gagal mengonversi catatan menjadi tugas.'
  } finally {
    converting.value = false
  }
}

onMounted(() => {
  loadNotes()
})

onBeforeUnmount(() => {
  if (dirty.value) {
    flushSave()
  }
})
</script>
