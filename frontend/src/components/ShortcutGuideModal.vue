<template>
  <div
    class="fixed inset-0 z-50 flex flex-col bg-[rgba(15,23,42,0.28)] px-3 pt-8 pb-5 backdrop-blur-[2px]"
    role="dialog"
    aria-modal="true"
    aria-label="Panduan Shortcut Rainy"
    @click.self="$emit('close')"
  >
    <div
      class="r-surface r-view-enter flex max-h-full w-full flex-col overflow-hidden shadow-[0_14px_34px_rgba(15,23,42,0.18)]"
    >
      <!-- Sky-Wash Dialog Header -->
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-3.5 py-2.5">
        <div class="flex items-center gap-2 min-w-0">
          <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[8px] border border-[var(--r-line-sky)] bg-white text-[var(--r-accent)]">
            <Keyboard class="h-4 w-4" :stroke-width="1.9" aria-hidden="true" />
          </div>
          <div class="min-w-0">
            <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)] leading-tight">
              Panduan Shortcut Rainy
            </h2>
            <p class="text-[11px] text-[var(--r-muted)] truncate">
              Pintasan keyboard & gestur cepat untuk kerja lebih gesit
            </p>
          </div>
        </div>
        <button
          type="button"
          @click="$emit('close')"
          class="r-icon-btn !h-7 !w-7 shrink-0"
          aria-label="Tutup panduan shortcut"
          title="Tutup (Esc)"
        >
          <X class="h-4 w-4" :stroke-width="1.9" aria-hidden="true" />
        </button>
      </div>

      <!-- Grouped Shortcut List -->
      <div class="rainy-scroll flex-1 overflow-y-auto px-3.5 py-3 space-y-3">
        <section v-for="group in shortcutGroups" :key="group.title" class="space-y-1.5">
          <h3 class="r-section-label px-0.5">{{ group.title }}</h3>
          <div class="r-surface r-rows overflow-hidden">
            <div
              v-for="row in group.items"
              :key="row.label"
              class="flex items-center justify-between gap-3 px-3 py-2"
            >
              <div class="min-w-0 flex-1">
                <div class="text-[12px] font-semibold text-[var(--r-ink)] leading-snug">
                  {{ row.label }}
                </div>
                <div v-if="row.detail" class="text-[11px] text-[var(--r-muted)] leading-snug">
                  {{ row.detail }}
                </div>
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <kbd
                  v-for="(k, idx) in row.keys"
                  :key="`${row.label}-${idx}`"
                  class="r-kbd !h-[20px] !px-1.5 text-[10.5px] text-[var(--r-ink-2)]"
                >
                  {{ k }}
                </kbd>
              </div>
            </div>
          </div>
        </section>

        <!-- Quick Slash Commands Reference -->
        <section class="space-y-1.5">
          <h3 class="r-section-label px-0.5">Perintah Cepat di Ctrl+K</h3>
          <div class="r-surface px-3 py-2.5">
            <p class="text-[11.5px] text-[var(--r-muted)] leading-relaxed">
              Buka Command Palette (<kbd class="r-kbd">Ctrl+K</kbd>) lalu ketik rumus matematika (<code class="metric-num text-[var(--r-ink)]">450000 + 11%</code>), kurs (<code class="metric-num text-[var(--r-ink)]">150 usd to idr</code>), nama aplikasi Windows, atau perintah:
            </p>
            <div class="mt-2 flex flex-wrap gap-1.5">
              <span
                v-for="cmd in slashHints"
                :key="cmd"
                class="metric-num rounded-[5px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-1.5 py-[2px] text-[11px] font-medium text-[var(--r-accent-ink)]"
              >
                {{ cmd }}
              </span>
            </div>
          </div>
        </section>
      </div>

      <!-- Action Footer -->
      <div class="flex items-center justify-between gap-2 border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-3.5 py-2">
        <span class="text-[11px] text-[var(--r-muted)]">
          Tekan <kbd class="r-kbd">?</kbd> kapan saja untuk buka panduan ini
        </span>
        <button
          type="button"
          @click="$emit('open-palette')"
          class="r-btn r-btn-primary h-7 shrink-0 px-2.5 text-[11.5px]"
        >
          <Search class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
          <span>Coba Ctrl+K</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Keyboard, Search, X } from 'lucide-vue-next'

const props = defineProps({
  mainHotkeyKeys: {
    type: Array,
    default: () => ['Alt', 'Space'],
  },
})

defineEmits(['close', 'open-palette'])

const shortcutGroups = computed(() => [
  {
    title: 'Global Windows (Dari Aplikasi Mana Saja)',
    items: [
      {
        label: 'Buka / Tutup Panel & Fokus Chat',
        detail: 'Langsung siap mengetik ke asisten AI Rainy (bisa diubah di Pengaturan)',
        keys: props.mainHotkeyKeys?.length ? props.mainHotkeyKeys : ['Alt', 'Space'],
      },
      {
        label: 'Rainy Vision (Tanya Layar)',
        detail: 'Pilih area layar lalu kirim gambar ke Chat',
        keys: ['Alt', 'Shift', 'S'],
      },
      {
        label: 'Dock / Intip Maskot di Tepi',
        detail: 'Seret awan ke tepi kiri atau kanan layar',
        keys: ['Seret Tepi'],
      },
      {
        label: 'Menu Cepat Maskot',
        detail: 'Sembunyikan, pin, atau reset posisi awan',
        keys: ['Klik Kanan'],
      },
    ],
  },
  {
    title: 'Navigasi di Dalam Panel',
    items: [
      {
        label: 'Command Palette & Launcher',
        detail: 'Kalkulator, konversi kurs/satuan, buka aplikasi',
        keys: ['Ctrl', 'K'],
      },
      {
        label: 'Pindah Tab Cepat',
        detail: '1 Home, 2 Chat, 3 Music, 4 Tasks, 5 News',
        keys: ['Alt', '1-5'],
      },
      {
        label: 'Buka / Tutup Pengaturan',
        detail: 'Kelola kota, model AI, dan pemakaian Gemini',
        keys: ['Ctrl', ','],
      },
      {
        label: 'Tutup Dialog atau Panel',
        detail: 'Menutup overlay aktif terlebih dahulu',
        keys: ['Esc'],
      },
    ],
  },
  {
    title: 'Di Kolom Chat & Command Palette',
    items: [
      {
        label: 'Kirim Pesan / Baris Baru',
        detail: 'Enter untuk kirim, Shift+Enter untuk baris baru',
        keys: ['Enter', 'Shift+Enter'],
      },
      {
        label: 'Tempel Gambar ke Rainy Vision',
        detail: 'Paste screenshot langsung di kolom Chat',
        keys: ['Ctrl', 'V'],
      },
      {
        label: 'Pilih & Salin Hasil Palette',
        detail: 'Navigasi daftar lalu tekan Enter',
        keys: ['↑↓', 'Enter'],
      },
    ],
  },
])

const slashHints = ['/snip', '/window', '/pomodoro', '/hujan', '/briefing', '/clipboard', '/catatan', '/speedtest', '/music']
</script>
