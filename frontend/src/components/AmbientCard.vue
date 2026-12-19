<template>
  <section
    class="overflow-hidden transition-colors duration-200"
    :class="isWarmAlertState ? 'r-surface-warm' : 'r-surface-sky'"
  >
    <!-- Row 1: Mascot Status + Processes Inspector Toggle -->
    <div class="flex items-center justify-between gap-2.5 px-4 py-3">
      <div class="flex items-center gap-3 min-w-0">
        <RainyMascot :state="mascotState" :size="38" :interactive="false" :mini="true" />
        <div class="min-w-0">
          <div class="flex items-center gap-1.5">
            <h2 class="text-[13.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)] truncate">
              {{ stateTitle }}
            </h2>
            <span
              v-if="mascot?.is_override"
              class="rounded-[5px] bg-[var(--r-warn-bg)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-warn)]"
            >
              Preview
            </span>
          </div>
          <p class="text-[11.5px] text-[var(--r-muted)] truncate">
            {{ mascot?.reason || 'Kondisi sistem stabil' }}
          </p>
        </div>
      </div>

      <button
        type="button"
        @click="$emit('toggle-processes')"
        class="r-btn shrink-0 h-7 px-2.5 text-[11.5px]"
        :class="showProcesses ? 'r-btn-active' : 'r-btn-quiet'"
        :aria-pressed="showProcesses"
        title="Lihat 3 proses pemakan CPU dan RAM tertinggi"
      >
        <Activity class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
        <span>Proses</span>
      </button>
    </div>

    <!-- Row 2: Hairline Split: Weather | Next Prayer -->
    <div
      class="grid grid-cols-2 divide-x border-t bg-[var(--r-surface)]/80"
      :class="isWarmAlertState ? 'divide-[var(--r-blush-border)] border-[var(--r-blush-border)]' : 'divide-[var(--r-line-sky)] border-[var(--r-line-sky)]'"
    >
      <!-- Open-Meteo Weather -->
      <div class="flex flex-col justify-between px-4 py-3 min-w-0">
        <div class="flex items-center justify-between gap-1">
          <button
            type="button"
            @click="$emit('open-location-settings')"
            class="flex items-center gap-1.5 text-[11.5px] font-semibold text-[var(--r-muted)] min-w-0 transition-colors hover:text-[var(--r-accent-ink)]"
            title="Klik untuk mengubah kota cuaca dan jadwal sholat"
          >
            <component :is="weatherIconComponent" class="h-3.5 w-3.5 shrink-0 text-[var(--r-accent)]" :stroke-width="1.85" aria-hidden="true" />
            <span class="truncate">{{ weather?.city || city || 'Jakarta' }}</span>
          </button>
          <button
            type="button"
            @click="$emit('refresh-ambient')"
            :disabled="refreshingAmbient || refreshCooldown"
            class="r-icon-btn !h-6 !w-6 -mr-1 shrink-0 disabled:opacity-45"
            aria-label="Perbarui cuaca dan jadwal sholat"
            :title="refreshCooldown ? 'Tunggu beberapa detik sebelum memuat ulang' : 'Perbarui cuaca dan jadwal sholat'"
          >
            <RefreshCw class="h-3 w-3" :stroke-width="1.9" :class="{ 'animate-spin': refreshingAmbient }" aria-hidden="true" />
          </button>
        </div>

        <div class="mt-2 flex items-baseline gap-1.5 min-w-0">
          <span class="metric-num text-[22px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
            {{ weatherTempLabel }}
          </span>
          <span class="truncate text-[12px] font-medium text-[var(--r-ink-2)]" :title="weatherSubtitle">
            {{ weatherSubtitle }}
          </span>
        </div>

        <div
          class="metric-num mt-1.5 truncate text-[11px]"
          :class="weather?.stale ? 'font-medium text-[var(--r-warn)]' : 'text-[var(--r-subtle)]'"
          :title="weatherRangeLabel"
        >
          {{ weatherRangeLabel }}
        </div>
      </div>

      <!-- Kemenag RI Next Prayer (clickable to expand full 5 waktu) -->
      <button
        type="button"
        @click="showPrayerSchedule = !showPrayerSchedule"
        :aria-expanded="showPrayerSchedule"
        class="flex flex-col justify-between px-4 py-3 text-left min-w-0 transition-colors duration-150 hover:bg-[var(--r-surface)]"
        :class="nextPrayer?.is_near ? 'bg-[var(--r-blush-tint)]' : ''"
        title="Klik untuk membuka jadwal 5 waktu sholat hari ini"
      >
        <div class="flex items-center justify-between gap-1 w-full">
          <span class="flex items-center gap-1.5 text-[11.5px] font-semibold text-[var(--r-muted)] truncate">
            <MoonStar
              class="h-3.5 w-3.5 shrink-0"
              :class="nextPrayer?.is_near ? 'text-[var(--r-blush)]' : 'text-[var(--r-accent)]'"
              :stroke-width="1.85"
              aria-hidden="true"
            />
            <span class="truncate">Sholat berikutnya</span>
          </span>
          <ChevronDown
            class="h-3.5 w-3.5 shrink-0 text-[var(--r-subtle)] transition-transform duration-150"
            :class="{ 'rotate-180 text-[var(--r-ink)]': showPrayerSchedule }"
            :stroke-width="1.9"
            aria-hidden="true"
          />
        </div>

        <div class="mt-2 flex items-baseline justify-between gap-1.5 w-full">
          <span class="text-[14.5px] font-bold tracking-[-0.015em] text-[var(--r-ink)] truncate leading-none">
            {{ prayerNameLabel }}
          </span>
          <span
            class="metric-num text-[14.5px] font-semibold leading-none shrink-0"
            :class="nextPrayer?.is_near ? 'text-[var(--r-blush)]' : 'text-[var(--r-accent)]'"
          >
            {{ nextPrayer?.time || '--:--' }}
          </span>
        </div>

        <div
          class="metric-num mt-1.5 truncate text-[11px] w-full"
          :class="nextPrayer?.is_near ? 'font-semibold text-[var(--r-blush)]' : 'text-[var(--r-subtle)]'"
        >
          {{ prayerCountdownLabel }}
        </div>
      </button>
    </div>

    <!-- Row 3: Collapsible Full 5-Waktu Schedule -->
    <div
      v-if="showPrayerSchedule"
      class="border-t border-[var(--r-line-sky)] bg-[var(--r-surface)] px-4 py-3"
    >
      <template v-if="prayerSchedule.length">
        <div class="mb-2 flex items-center justify-between text-[11px] text-[var(--r-muted)]">
          <span class="font-semibold text-[var(--r-ink-2)]">
            Jadwal Sholat · {{ prayer?.city || city || 'Jakarta' }}
          </span>
          <span class="truncate text-[var(--r-subtle)]">
            {{ prayer?.hijri_date || prayer?.method || 'Kemenag RI' }}
          </span>
        </div>
        <div class="grid grid-cols-5 gap-1">
          <div
            v-for="slot in prayerSchedule"
            :key="slot.name"
            class="rounded-[7px] px-1 py-1.5 text-center transition-colors border"
            :class="
              slot.is_next || nextPrayer?.name === slot.name
                ? 'border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]'
                : slot.is_current
                  ? 'border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] text-[var(--r-ink)]'
                  : slot.passed
                    ? 'border-transparent text-[var(--r-subtle)]'
                    : 'border-transparent text-[var(--r-ink-2)]'
            "
            :title="
              slot.is_next || nextPrayer?.name === slot.name
                ? `${slot.name} · Waktu berikutnya`
                : slot.is_current
                  ? `${slot.name} · Waktu aktif saat ini`
                  : slot.name
            "
          >
            <div class="flex items-center justify-center gap-1 text-[10.5px] font-semibold leading-none">
              <span
                v-if="slot.is_current && !(slot.is_next || nextPrayer?.name === slot.name)"
                class="h-1.5 w-1.5 rounded-full bg-[#166534]"
                aria-hidden="true"
              />
              <span>{{ slot.name }}</span>
            </div>
            <div
              class="metric-num mt-1 text-[11.5px] leading-none"
              :class="slot.is_next || nextPrayer?.name === slot.name || slot.is_current ? 'font-semibold' : 'font-medium'"
            >
              {{ slot.time }}
            </div>
          </div>
        </div>
        <div
          v-if="prayer?.stale && prayer?.updated_at"
          class="metric-num mt-2 text-[10.5px] text-[var(--r-warn)]"
        >
          Data terakhir: {{ prayer.updated_at }} · Offline
        </div>
      </template>
      <div v-else class="flex items-center justify-between gap-2 text-[11.5px] text-[var(--r-muted)]">
        <span>Jadwal sholat belum tersedia. Periksa koneksi lalu perbarui.</span>
        <button
          type="button"
          @click="$emit('refresh-ambient')"
          :disabled="refreshingAmbient"
          class="r-btn r-btn-secondary h-6 shrink-0 px-2 text-[11px]"
        >
          Muat Ulang
        </button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import {
  Activity,
  ChevronDown,
  Cloud,
  CloudDrizzle,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSnow,
  CloudSun,
  MoonStar,
  RefreshCw,
  Sun,
} from 'lucide-vue-next'
import RainyMascot from './RainyMascot.vue'

const props = defineProps({
  mascot: {
    type: Object,
    default: () => ({ state: 'normal', reason: '', is_override: false }),
  },
  weather: {
    type: Object,
    default: null,
  },
  prayer: {
    type: Object,
    default: null,
  },
  city: {
    type: String,
    default: 'Jakarta',
  },
  showProcesses: {
    type: Boolean,
    default: false,
  },
  refreshingAmbient: {
    type: Boolean,
    default: false,
  },
  refreshCooldown: {
    type: Boolean,
    default: false,
  },
})

defineEmits(['toggle-processes', 'refresh-ambient', 'open-location-settings'])

const showPrayerSchedule = ref(false)

const STATE_LABELS = {
  normal: 'Normal',
  rain: 'Hujan',
  hot: 'Suhu Tinggi',
  'low-battery': 'Baterai Rendah',
  charging: 'Mengisi Daya',
  prayer: 'Waktu Sholat',
  thinking: 'Memproses',
}

const WEATHER_ICONS = {
  sun: Sun,
  'cloud-sun': CloudSun,
  cloud: Cloud,
  'cloud-fog': CloudFog,
  'cloud-drizzle': CloudDrizzle,
  'cloud-rain': CloudRain,
  'cloud-lightning': CloudLightning,
  'cloud-snow': CloudSnow,
}

const mascotState = computed(() => props.mascot?.state || 'normal')
const isWarmAlertState = computed(
  () => mascotState.value === 'hot' || mascotState.value === 'low-battery',
)
const stateTitle = computed(() => {
  if (props.mascot?.title) return props.mascot.title
  return STATE_LABELS[mascotState.value] || 'Normal'
})

const weatherIconComponent = computed(
  () => WEATHER_ICONS[props.weather?.icon] || CloudSun,
)

const weatherTempLabel = computed(() => {
  if (!props.weather?.available || props.weather.temp_c === null || props.weather.temp_c === undefined) {
    return '--°'
  }
  return `${Math.round(props.weather.temp_c)}°C`
})

const weatherSubtitle = computed(() => {
  if (!props.weather) return 'Memuat...'
  if (!props.weather.available) return 'Offline'
  return props.weather.condition || 'Berawan'
})

const weatherRangeLabel = computed(() => {
  const w = props.weather
  if (w?.stale && w?.updated_at) {
    return `Data terakhir: ${w.updated_at} · Offline`
  }
  if (w?.available && w.temp_min_c !== null && w.temp_max_c !== null) {
    const range = `${Math.round(w.temp_min_c)}°–${Math.round(w.temp_max_c)}°`
    if (w.precip_prob_max !== null && w.precip_prob_max !== undefined && w.precip_prob_max >= 30) {
      return `${range} · Peluang hujan ${w.precip_prob_max}%`
    }
    if (w.humidity_percent !== null && w.humidity_percent !== undefined) {
      return `${range} · RH ${w.humidity_percent}%`
    }
    return range
  }
  if (w && w.available === false) return 'Offline · Klik muat ulang'
  return 'Open-Meteo'
})

const nextPrayer = computed(() =>
  props.prayer?.available ? props.prayer.next_prayer : null,
)

const prayerNameLabel = computed(() => {
  if (nextPrayer.value?.name) return nextPrayer.value.name
  if (props.prayer && props.prayer.available === false) return 'Offline'
  return 'Memuat'
})

const prayerCountdownLabel = computed(() => {
  if (nextPrayer.value?.countdown_label) return nextPrayer.value.countdown_label
  if (props.prayer && props.prayer.available === false) return 'Klik untuk muat ulang'
  return 'Mengambil jadwal...'
})

const prayerSchedule = computed(() =>
  props.prayer?.available && Array.isArray(props.prayer.schedule)
    ? props.prayer.schedule
    : [],
)
</script>
