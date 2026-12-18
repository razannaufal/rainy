<template>
  <div class="rainy-scroll flex-1 min-h-0 overflow-y-auto space-y-2.5 pr-0.5">
    <!-- 1. Hero Soundscape Controller Card -->
    <section
      class="overflow-hidden transition-colors duration-200"
      :class="sound.isPlaying.value ? 'r-surface-sky' : 'r-surface'"
    >
      <div class="flex items-center justify-between gap-3 px-3.5 py-3">
        <div class="flex items-center gap-2.5 min-w-0">
          <div
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[10px] border transition-colors"
            :class="
              sound.isPlaying.value
                ? 'border-[var(--r-accent-border)] bg-white text-[var(--r-accent)]'
                : 'border-[var(--r-line)] bg-[var(--r-surface-subtle)] text-[var(--r-muted)]'
            "
          >
            <CloudRain class="h-5 w-5" :stroke-width="1.8" aria-hidden="true" />
          </div>
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)] truncate">
                Suara Fokus Rainy
              </h2>
              <span
                v-if="sound.isPlaying.value"
                class="rounded-[5px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-accent-ink)]"
              >
                Aktif
              </span>
            </div>
            <p class="text-[11.5px] text-[var(--r-muted)] truncate">
              {{ sound.activePresetLabel.value }} · 100% offline, 0 MB audio
            </p>
          </div>
        </div>

        <button
          type="button"
          @click="sound.toggle()"
          class="r-btn h-8 shrink-0 px-3 text-[12px]"
          :class="sound.isPlaying.value ? 'r-btn-warn' : 'r-btn-primary'"
          :aria-label="sound.isPlaying.value ? 'Hentikan suara fokus' : 'Putar suara fokus'"
        >
          <Pause v-if="sound.isPlaying.value" class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
          <Play v-else class="h-3.5 w-3.5 fill-current" aria-hidden="true" />
          <span>{{ sound.isPlaying.value ? 'Jeda' : 'Putar' }}</span>
        </button>
      </div>

      <!-- Master Volume + Sleep Timer -->
      <div class="border-t border-[var(--r-line-sky)] bg-white/75 px-3.5 py-2.5 space-y-2.5">
        <div class="flex items-center gap-2.5">
          <Volume2 class="h-3.5 w-3.5 shrink-0 text-[var(--r-muted)]" :stroke-width="1.85" aria-hidden="true" />
          <span class="w-12 shrink-0 text-[11.5px] font-medium text-[var(--r-muted)]">Master</span>
          <input
            type="range"
            min="0"
            max="100"
            step="1"
            :value="sound.masterVolume.value"
            @input="sound.setMasterVolume($event.target.value)"
            class="r-range flex-1"
            :style="{ '--r-range-pct': `${sound.masterVolume.value}%` }"
            aria-label="Volume master suara fokus"
          />
          <span class="metric-num w-8 shrink-0 text-right text-[11px] font-semibold text-[var(--r-ink-2)]">
            {{ sound.masterVolume.value }}%
          </span>
        </div>

        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
            <Moon class="h-3.5 w-3.5 shrink-0 text-[var(--r-accent)]" :stroke-width="1.8" aria-hidden="true" />
            <span>Sleep Timer</span>
            <span
              v-if="sound.formattedSleepRemaining.value"
              class="metric-num rounded-[4px] bg-[var(--r-accent-tint)] px-1.5 py-[0.5px] text-[10.5px] font-semibold text-[var(--r-accent-ink)]"
            >
              {{ sound.formattedSleepRemaining.value }}
            </span>
          </div>
          <div class="r-segment text-[10.5px]">
            <button
              v-for="opt in SLEEP_OPTIONS"
              :key="opt.minutes"
              type="button"
              @click="sound.setSleepTimer(opt.minutes)"
              class="r-segment-item metric-num px-2 py-0.5"
              :class="{ 'is-active': sound.sleepMinutes.value === opt.minutes }"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 2. 1-Click Presets (Built-in + User Custom) -->
    <div class="space-y-1.5">
      <div class="grid grid-cols-4 gap-1.5">
        <button
          v-for="preset in SOUND_PRESETS"
          :key="preset.id"
          type="button"
          @click="sound.applyPreset(preset.id, true)"
          class="r-btn h-7.5 px-1.5 text-[11px]"
          :class="sound.activePresetId.value === preset.id ? 'r-btn-active' : 'r-btn-secondary'"
        >
          {{ preset.label }}
        </button>
      </div>

      <!-- Saved Custom Mixes -->
      <div
        v-if="sound.customPresets.value.length"
        class="flex flex-wrap items-center gap-1.5"
      >
        <div
          v-for="cp in sound.customPresets.value"
          :key="cp.id"
          class="inline-flex items-center rounded-[7px] border transition-colors"
          :class="
            sound.activePresetId.value === cp.id
              ? 'border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]'
              : 'border-[var(--r-line-strong)] bg-[var(--r-surface)] text-[var(--r-ink)]'
          "
        >
          <button
            type="button"
            @click="sound.applyPreset(cp.id, true)"
            class="h-6.5 px-2 text-[11px] font-semibold"
          >
            {{ cp.label }}
          </button>
          <button
            type="button"
            @click="removeCustomMix(cp.id)"
            class="flex h-6.5 w-5 items-center justify-center pr-1 text-[var(--r-muted)] hover:text-[var(--r-bad)]"
            :aria-label="`Hapus preset ${cp.label}`"
            title="Hapus preset kustom"
          >
            <X class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
          </button>
        </div>
      </div>

      <!-- Save Current Mix as Custom Preset -->
      <div class="flex items-center gap-1.5">
        <template v-if="showSaveForm">
          <input
            v-model="presetNameDraft"
            type="text"
            maxlength="28"
            placeholder="Nama preset (mis. Coding Subuh)..."
            aria-label="Nama preset suara kustom"
            class="r-input h-7 flex-1 px-2 text-[11.5px]"
            @keydown.enter.prevent="commitCustomMix"
            @keydown.escape.prevent="showSaveForm = false"
          />
          <button
            type="button"
            :disabled="!presetNameDraft.trim()"
            @click="commitCustomMix"
            class="r-btn r-btn-primary h-7 px-2.5 text-[11px]"
          >
            Simpan
          </button>
          <button
            type="button"
            @click="showSaveForm = false"
            class="r-btn r-btn-quiet h-7 px-2 text-[11px]"
          >
            Batal
          </button>
        </template>
        <button
          v-else
          type="button"
          @click="showSaveForm = true"
          class="r-btn r-btn-secondary h-7 px-2.5 text-[11px]"
        >
          <BookmarkPlus class="h-3.5 w-3.5 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
          <span>Simpan Mix Kustom</span>
        </button>
      </div>
    </div>

    <!-- 3. 5-Channel Independent Mixer -->
    <section class="r-surface overflow-hidden">
      <div class="flex items-center justify-between border-b border-[var(--r-line)] px-3.5 py-2">
        <span class="text-[12px] font-semibold text-[var(--r-ink)]">Mixer 5 Lapisan</span>
        <span class="metric-num text-[11px] text-[var(--r-muted)]">
          {{ sound.activeChannelCount.value }}/5 aktif
        </span>
      </div>

      <div class="r-rows">
        <div
          v-for="ch in SOUND_CHANNELS"
          :key="ch.id"
          class="px-3.5 py-2.5"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <component
                :is="iconFor(ch.icon)"
                class="h-3.5 w-3.5 shrink-0 transition-colors"
                :class="sound.levels.value[ch.id] > 0 ? 'text-[var(--r-accent)]' : 'text-[var(--r-subtle)]'"
                :stroke-width="1.85"
                aria-hidden="true"
              />
              <span class="truncate text-[12px] font-semibold text-[var(--r-ink)]">
                {{ ch.label }}
              </span>
            </div>
            <span
              class="metric-num shrink-0 text-[11px] font-medium"
              :class="sound.levels.value[ch.id] > 0 ? 'text-[var(--r-accent-ink)]' : 'text-[var(--r-subtle)]'"
            >
              {{ sound.levels.value[ch.id] }}%
            </span>
          </div>
          <div class="mt-1.5 flex items-center gap-2.5">
            <input
              type="range"
              min="0"
              max="100"
              step="1"
              :value="sound.levels.value[ch.id]"
              @input="sound.setChannelLevel(ch.id, $event.target.value)"
              class="r-range flex-1"
              :style="{ '--r-range-pct': `${sound.levels.value[ch.id]}%` }"
              :aria-label="`Volume ${ch.label}`"
            />
          </div>
          <p class="mt-0.5 text-[10.5px] text-[var(--r-muted)]">{{ ch.subtitle }}</p>
        </div>
      </div>
    </section>

    <!-- 4. Pomodoro Sync Toggle -->
    <section class="r-surface overflow-hidden">
      <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
        <div class="min-w-0">
          <div class="text-[12.5px] font-semibold text-[var(--r-ink)]">Sinkron dengan Pomodoro</div>
          <div class="text-[11px] text-[var(--r-muted)]">
            Otomatis putar suara saat sesi Fokus dimulai, fade-out saat jeda
          </div>
        </div>
        <button
          type="button"
          role="switch"
          aria-label="Sinkron suara fokus dengan Pomodoro"
          :aria-checked="sound.syncWithPomodoro.value"
          @click="sound.setSyncWithPomodoro(!sound.syncWithPomodoro.value)"
          class="r-switch shrink-0"
          :class="{ 'is-on': sound.syncWithPomodoro.value }"
        >
          <span class="r-switch-thumb" />
        </button>
      </label>
    </section>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import {
  BookmarkPlus,
  CloudDrizzle,
  CloudRain,
  Coffee,
  Flame,
  Moon,
  Pause,
  Play,
  Volume2,
  Wind,
  X,
} from 'lucide-vue-next'
import {
  SLEEP_OPTIONS,
  SOUND_CHANNELS,
  SOUND_PRESETS,
  useSoundscape,
} from '../composables/useSoundscape'
import { useRainyApi } from '../composables/useRainyApi'

const sound = useSoundscape()
const api = useRainyApi()

const showSaveForm = ref(false)
const presetNameDraft = ref('')

function syncPresetsToBackend() {
  api.updateSettings({ custom_sound_presets: sound.customPresets.value }).catch(() => {})
}

function commitCustomMix() {
  const saved = sound.saveCustomPreset(presetNameDraft.value)
  if (!saved) return
  presetNameDraft.value = ''
  showSaveForm.value = false
  syncPresetsToBackend()
}

function removeCustomMix(id) {
  sound.deleteCustomPreset(id)
  syncPresetsToBackend()
}

const ICON_MAP = {
  'cloud-drizzle': CloudDrizzle,
  'cloud-rain': CloudRain,
  wind: Wind,
  flame: Flame,
  coffee: Coffee,
}

function iconFor(name) {
  return ICON_MAP[name] || CloudRain
}
</script>
