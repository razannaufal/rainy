<template>
  <section class="space-y-2.5">
    <!-- Precision 2×3 Architectural Hairline Telemetry Matrix -->
    <div class="r-matrix grid grid-cols-2 gap-px">
      <!-- 1. CPU -->
      <article class="r-matrix-cell px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-1">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)]">
            <Cpu class="h-3.5 w-3.5 shrink-0" :stroke-width="1.75" />
            CPU
          </span>
          <span
            v-if="cpu.temp_c !== null && cpu.temp_c !== undefined"
            class="metric-num rounded-[5px] px-1.5 py-[1px] text-[11px] font-medium"
            :class="tempChipClass(cpu.temp_c, 75, 85)"
          >
            {{ Math.round(cpu.temp_c) }}°C
          </span>
          <span v-else class="metric-num text-[11px] text-[var(--r-subtle)]">
            {{ cpuFreqLabel }}
          </span>
        </div>

        <div class="mt-2 flex items-baseline justify-between gap-1">
          <span class="metric-num text-[21px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
            {{ formatPercent(cpu.percent) }}
          </span>
          <span class="metric-num text-[11px] text-[var(--r-subtle)]">
            {{ cpu.cores_physical || '-' }}C/{{ cpu.cores_logical || '-' }}T
          </span>
        </div>

        <div class="r-bar-track mt-2.5">
          <div
            class="r-bar-fill"
            :class="barClass(cpu.percent, 65, 85)"
            :style="{ width: `${clampPct(cpu.percent)}%` }"
          />
        </div>
      </article>

      <!-- 2. RAM -->
      <article class="r-matrix-cell px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-1">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)]">
            <MemoryStick class="h-3.5 w-3.5 shrink-0" :stroke-width="1.75" />
            RAM
          </span>
          <span class="metric-num text-[11px] font-medium" :class="usageTextClass(ram.percent, 75, 90)">
            {{ formatPercent(ram.percent) }}
          </span>
        </div>

        <div class="mt-2 flex items-baseline gap-1">
          <span class="metric-num text-[21px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
            {{ formatGb(ram.used_gb) }}
          </span>
          <span class="metric-num text-[11.5px] text-[var(--r-subtle)]">
            / {{ formatGb(ram.total_gb) }} GB
          </span>
        </div>

        <div class="r-bar-track mt-2.5">
          <div
            class="r-bar-fill"
            :class="barClass(ram.percent, 75, 90)"
            :style="{ width: `${clampPct(ram.percent)}%` }"
          />
        </div>
      </article>

      <!-- 3. GPU -->
      <article class="r-matrix-cell px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-1">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)]">
            <Monitor class="h-3.5 w-3.5 shrink-0" :stroke-width="1.75" />
            GPU
          </span>
          <span
            v-if="hasGpuMetrics && gpu.temp_c !== null && gpu.temp_c !== undefined"
            class="metric-num rounded-[5px] px-1.5 py-[1px] text-[11px] font-medium"
            :class="tempChipClass(gpu.temp_c, 72, 80)"
          >
            {{ Math.round(gpu.temp_c) }}°C
          </span>
          <span v-else class="metric-num text-[11px] text-[var(--r-subtle)]">N/A</span>
        </div>

        <template v-if="hasGpuMetrics">
          <div class="mt-2 flex items-baseline justify-between gap-1">
            <span class="metric-num text-[21px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
              {{ formatPercentOrNa(gpu.utilization_percent) }}
            </span>
            <span class="metric-num text-[11px] text-[var(--r-subtle)] truncate">
              {{ gpuVramLabel }}
            </span>
          </div>
          <p class="mt-1.5 truncate text-[11px] text-[var(--r-muted)]" :title="gpu.name || 'GPU'">
            {{ shortGpuName }}
          </p>
          <div class="r-bar-track mt-1.5">
            <div
              class="r-bar-fill"
              :class="barClass(gpu.utilization_percent, 70, 88)"
              :style="{ width: `${clampPct(gpu.utilization_percent)}%` }"
            />
          </div>
        </template>
        <template v-else>
          <div
            class="mt-2 truncate text-[12.5px] font-semibold text-[var(--r-ink-2)]"
            :title="gpu.name || 'GPU Terintegrasi'"
          >
            {{ shortGpuName }}
          </div>
          <p class="metric-num mt-1 text-[11px] text-[var(--r-subtle)]">
            Suhu N/A · VRAM N/A
          </p>
        </template>
      </article>

      <!-- 4. Battery -->
      <article class="r-matrix-cell px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-1">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)]">
            <BatteryCharging
              v-if="battery.available && battery.is_charging"
              class="h-3.5 w-3.5 shrink-0 text-[var(--r-ok)]"
              :stroke-width="1.8"
            />
            <Battery v-else class="h-3.5 w-3.5 shrink-0" :stroke-width="1.75" />
            Baterai
          </span>
          <span
            v-if="battery.available"
            class="text-[11px] font-medium"
            :class="batteryStatusClass"
          >
            {{ battery.is_charging ? 'Charging' : 'Baterai' }}
          </span>
          <span v-else class="text-[11px] text-[var(--r-subtle)]">AC</span>
        </div>

        <template v-if="battery.available">
          <div class="mt-2 flex items-baseline justify-between gap-1">
            <span class="metric-num text-[21px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
              {{ formatPercent(battery.percent) }}
            </span>
            <span class="metric-num text-[11px] text-[var(--r-subtle)] truncate">
              {{ battery.status_label }}
            </span>
          </div>
          <div class="r-bar-track mt-2.5">
            <div
              class="r-bar-fill"
              :class="batteryBarClass"
              :style="{ width: `${clampPct(battery.percent)}%` }"
            />
          </div>
        </template>
        <template v-else>
          <div class="mt-2 text-[13px] font-medium text-[var(--r-ink-2)]">AC / Desktop</div>
          <p class="mt-1 text-[11px] text-[var(--r-subtle)]">Tanpa baterai</p>
        </template>
      </article>

      <!-- 5. SSD / Storage -->
      <article class="r-matrix-cell px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-1">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)]">
            <HardDrive class="h-3.5 w-3.5 shrink-0" :stroke-width="1.75" />
            SSD {{ activeDisk?.label || 'C:' }}
          </span>
          <span v-if="activeDisk" class="metric-num text-[11px] text-[var(--r-subtle)]">
            {{ formatPercent(activeDisk.percent) }}
          </span>
        </div>

        <template v-if="activeDisk">
          <div class="mt-2 flex items-baseline gap-1">
            <span class="metric-num text-[21px] font-semibold tracking-[-0.03em] text-[var(--r-ink)] leading-none">
              {{ Math.round(activeDisk.free_gb) }}
            </span>
            <span class="metric-num text-[11.5px] text-[var(--r-subtle)]">
              / {{ Math.round(activeDisk.total_gb) }} GB
            </span>
          </div>
          <div class="r-bar-track mt-2.5">
            <div
              class="r-bar-fill"
              :class="barClass(activeDisk.percent, 80, 92)"
              :style="{ width: `${clampPct(activeDisk.percent)}%` }"
            />
          </div>
        </template>
        <template v-else>
          <div class="mt-2 text-[12px] text-[var(--r-subtle)]">Memuat drive...</div>
        </template>
      </article>

      <!-- 6. Live Network -->
      <article class="r-matrix-cell px-3.5 py-2.5" :title="networkTooltip">
        <div class="flex items-center justify-between gap-1.5">
          <span class="flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--r-muted)] min-w-0">
            <component
              :is="networkIcon"
              class="h-3.5 w-3.5 shrink-0"
              :class="networkIconClass"
              :stroke-width="1.75"
            />
            <span class="truncate">{{ networkLabel }}</span>
          </span>
          <span class="flex shrink-0 items-center gap-1.5">
            <span
              v-if="networkBadgeText"
              class="metric-num text-[10.5px] font-medium"
              :class="networkBadgeClass"
            >
              {{ networkBadgeText }}
            </span>
            <span
              class="h-1.5 w-1.5 shrink-0 rounded-full"
              :class="networkDotClass"
            />
          </span>
        </div>

        <div class="mt-2 space-y-0.5 text-[12px]">
          <div class="flex items-center justify-between">
            <span class="text-[var(--r-subtle)]">↓ Down</span>
            <span class="metric-num font-medium text-[var(--r-ink)]">
              {{ network.download_display || '0 B/s' }}
            </span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-[var(--r-subtle)]">↑ Up</span>
            <span class="metric-num text-[var(--r-ink-2)]">
              {{ network.upload_display || '0 B/s' }}
            </span>
          </div>
        </div>

        <div class="mt-2 flex items-center justify-between gap-1 pt-0.5 text-[11px]">
          <span
            class="metric-num text-[var(--r-subtle)] truncate"
            :title="network.local_ip || networkFooterText"
          >
            {{ networkFooterText }}
          </span>
          <button
            type="button"
            @click="$emit('run-speedtest')"
            :disabled="speedtestRunning || !network.is_online"
            class="inline-flex shrink-0 items-center gap-1 font-semibold text-[var(--r-accent)] transition-opacity hover:underline disabled:opacity-45"
            :title="network.is_online ? 'Jalankan Cloudflare Speedtest' : 'Butuh koneksi internet untuk speedtest'"
          >
            <Gauge class="h-3 w-3" :class="{ 'animate-spin': speedtestRunning }" :stroke-width="1.9" aria-hidden="true" />
            <span>{{ speedtestRunning ? 'Mengukur...' : 'Tes Speed' }}</span>
          </button>
        </div>
      </article>
    </div>

    <!-- Multi-Drive Strip (dynamic horizontal scroll for 2+ partitions) -->
    <div
      v-if="disks.length > 1"
      class="r-surface flex items-center justify-between gap-2 px-3 py-1.5"
    >
      <span class="shrink-0 text-[11.5px] font-medium text-[var(--r-muted)]">Partisi</span>
      <div class="rainy-scroll min-w-0 overflow-x-auto">
        <div class="r-segment inline-flex w-max text-[11px]">
          <button
            v-for="(disk, idx) in disks"
            :key="disk.mountpoint"
            type="button"
            @click="activeDiskIndex = idx"
            class="r-segment-item metric-num shrink-0 whitespace-nowrap px-2 py-0.5"
            :class="{ 'is-active': idx === activeDiskIndex }"
          >
            {{ disk.label }} {{ Math.round(disk.free_gb) }}G bebas
          </button>
        </div>
      </div>
    </div>

    <!-- On-Demand Cloudflare Speedtest Result (Flat Hairline Strip, Zero Nested Cards) -->
    <div
      v-if="speedtestRunning || speedtestResult || speedtestError"
      class="r-surface overflow-hidden"
    >
      <div class="flex items-center justify-between gap-2 border-b border-[var(--r-line)] px-3.5 py-2">
        <div class="flex items-center gap-1.5 text-[12px] font-medium text-[var(--r-ink)]">
          <Gauge
            class="h-3.5 w-3.5 text-[var(--r-accent)]"
            :class="{ 'animate-spin': speedtestRunning }"
            :stroke-width="1.8"
          />
          <span>Cloudflare Speedtest</span>
          <span
            v-if="speedtestResult?.tested_at && !speedtestRunning"
            class="metric-num text-[11px] font-normal text-[var(--r-subtle)]"
          >
            · {{ speedtestResult.tested_at }}
          </span>
        </div>
        <div v-if="speedtestRunning" class="flex items-center gap-1">
          <button
            type="button"
            @click="$emit('cancel-speedtest')"
            class="r-btn r-btn-danger-soft h-6 px-2 text-[11px]"
          >
            Batal
          </button>
        </div>
        <div v-else class="flex items-center gap-1">
          <button
            type="button"
            @click="$emit('run-speedtest')"
            class="r-btn r-btn-quiet h-6 px-2 text-[11.5px]"
          >
            Ulangi
          </button>
          <button
            type="button"
            @click="$emit('dismiss-speedtest')"
            class="r-icon-btn !h-6 !w-6"
            aria-label="Tutup hasil speedtest"
            title="Tutup hasil"
          >
            <X class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div v-if="speedtestRunning" class="px-3.5 py-3 text-[12px] text-[var(--r-muted)]">
        Mengukur ping, download (10 MB), dan upload (2 MB) via Cloudflare...
      </div>
      <div v-else-if="speedtestError" class="px-3.5 py-3 text-[12px] text-[var(--r-bad)]">
        {{ speedtestError }}
      </div>
      <div v-else-if="speedtestResult" class="grid grid-cols-3 divide-x divide-[var(--r-line)]">
        <div class="px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--r-muted)]">Ping</div>
          <div class="metric-num mt-0.5 text-[15px] font-semibold text-[var(--r-ink)]">
            {{ speedtestResult.ping_ms }}<span class="ml-0.5 text-[11px] font-normal text-[var(--r-muted)]">ms</span>
          </div>
          <div class="metric-num text-[10.5px] text-[var(--r-subtle)]">±{{ speedtestResult.jitter_ms }} ms</div>
        </div>
        <div class="px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--r-muted)]">Download</div>
          <div class="metric-num mt-0.5 text-[15px] font-semibold text-[var(--r-ok)]">
            {{ speedtestResult.download_mbps }}<span class="ml-0.5 text-[11px] font-normal text-[var(--r-muted)]">Mbps</span>
          </div>
          <div class="text-[10.5px] text-[var(--r-subtle)]">10 MB</div>
        </div>
        <div class="px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--r-muted)]">Upload</div>
          <div class="metric-num mt-0.5 text-[15px] font-semibold text-[var(--r-accent)]">
            {{ speedtestResult.upload_mbps }}<span class="ml-0.5 text-[11px] font-normal text-[var(--r-muted)]">Mbps</span>
          </div>
          <div class="text-[10.5px] text-[var(--r-subtle)]">2 MB</div>
        </div>
      </div>
    </div>

    <!-- Collapsible Top Processes Inspector -->
    <div v-if="showProcesses" class="r-surface overflow-hidden">
      <div class="flex items-center justify-between border-b border-[var(--r-line)] px-3.5 py-2">
        <h3 class="text-[12px] font-medium text-[var(--r-ink)]">Proses Tertinggi</h3>
        <span class="text-[11px] text-[var(--r-subtle)]">Top 3</span>
      </div>

      <div
        v-if="topProcesses && (topProcesses.by_cpu?.length || topProcesses.by_ram?.length)"
        class="grid grid-cols-2 divide-x divide-[var(--r-line)] text-[12px]"
      >
        <div class="px-3.5 py-2.5">
          <div class="text-[10.5px] font-medium uppercase tracking-[0.04em] text-[var(--r-subtle)]">
            CPU
          </div>
          <ul class="mt-1.5 space-y-1">
            <li
              v-for="p in topProcesses.by_cpu"
              :key="`cpu-${p.pid}`"
              class="flex items-center justify-between gap-2"
            >
              <span class="truncate text-[var(--r-ink-2)]" :title="p.name">{{ p.name }}</span>
              <span class="metric-num shrink-0 font-medium text-[var(--r-ink)]">
                {{ p.cpu_percent }}%
              </span>
            </li>
          </ul>
        </div>
        <div class="px-3.5 py-2.5">
          <div class="text-[10.5px] font-medium uppercase tracking-[0.04em] text-[var(--r-subtle)]">
            RAM
          </div>
          <ul class="mt-1.5 space-y-1">
            <li
              v-for="p in topProcesses.by_ram"
              :key="`ram-${p.pid}`"
              class="flex items-center justify-between gap-2"
            >
              <span class="truncate text-[var(--r-ink-2)]" :title="p.name">{{ p.name }}</span>
              <span class="metric-num shrink-0 font-medium text-[var(--r-ink)]">
                {{ Math.round(p.ram_mb) }}M
              </span>
            </li>
          </ul>
        </div>
      </div>
      <div v-else-if="topProcesses" class="px-3.5 py-3 text-[12px] text-[var(--r-subtle)]">
        Daftar proses sistem terbatas oleh izin OS saat ini.
      </div>
      <div v-else class="px-3.5 py-3 text-[12px] text-[var(--r-subtle)]">
        Mengambil daftar proses...
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import {
  Battery,
  BatteryCharging,
  Cpu,
  EthernetPort,
  Gauge,
  Globe,
  HardDrive,
  MemoryStick,
  Monitor,
  Wifi,
  WifiOff,
  X,
} from 'lucide-vue-next'

const props = defineProps({
  telemetry: {
    type: Object,
    default: () => ({}),
  },
  showProcesses: {
    type: Boolean,
    default: false,
  },
  speedtestRunning: {
    type: Boolean,
    default: false,
  },
  speedtestResult: {
    type: Object,
    default: null,
  },
  speedtestError: {
    type: String,
    default: '',
  },
})

defineEmits(['run-speedtest', 'cancel-speedtest', 'dismiss-speedtest'])

const activeDiskIndex = ref(0)

const cpu = computed(() => props.telemetry?.cpu || {})
const ram = computed(() => props.telemetry?.ram || {})
const gpu = computed(() => props.telemetry?.gpu || {})
const battery = computed(() => props.telemetry?.battery || {})
const disks = computed(() => props.telemetry?.disks || [])
const network = computed(() => props.telemetry?.network || {})
const topProcesses = computed(() => props.telemetry?.top_processes || null)

watch(disks, (list) => {
  if (activeDiskIndex.value >= list.length) {
    activeDiskIndex.value = 0
  }
})

const activeDisk = computed(() => disks.value[activeDiskIndex.value] || props.telemetry?.primary_disk || null)

const cpuFreqLabel = computed(() => {
  if (!cpu.value?.freq_mhz) return 'N/A'
  return `${(cpu.value.freq_mhz / 1000).toFixed(2)} GHz`
})

const hasGpuMetrics = computed(() => {
  const g = gpu.value
  if (!g?.available) return false
  if (g.metrics_available === false) return false
  return (
    (g.utilization_percent !== null && g.utilization_percent !== undefined) ||
    (g.temp_c !== null && g.temp_c !== undefined) ||
    (g.memory_total_gb !== null && g.memory_total_gb !== undefined)
  )
})

const gpuVramLabel = computed(() => {
  const g = gpu.value
  if (
    g?.memory_used_gb === null ||
    g?.memory_used_gb === undefined ||
    g?.memory_total_gb === null ||
    g?.memory_total_gb === undefined
  ) {
    return 'VRAM N/A'
  }
  return `${formatGb(g.memory_used_gb)}/${formatGb(g.memory_total_gb)}G`
})

const shortGpuName = computed(() => {
  const raw = (gpu.value?.name || '').trim()
  if (!raw) return 'GPU Terintegrasi'
  return raw
    .replace(/^NVIDIA\s+GeForce\s+/i, '')
    .replace(/^NVIDIA\s+/i, '')
    .replace(/\(R\)|\(TM\)/gi, '')
    .replace(/\s+/g, ' ')
    .trim()
})

const networkStatus = computed(() => {
  if (network.value?.status) return network.value.status
  return network.value?.is_online ? 'online' : 'offline'
})

const isEthernet = computed(() => network.value?.connection_type === 'Ethernet')

const networkIcon = computed(() => {
  if (networkStatus.value === 'offline') return WifiOff
  if (isEthernet.value) return EthernetPort
  if (network.value?.connection_type === 'Wi-Fi') return Wifi
  return Globe
})

const networkIconClass = computed(() => {
  if (networkStatus.value === 'offline') return 'text-[var(--r-bad)]'
  if (networkStatus.value === 'local') return 'text-[var(--r-warn)]'
  return ''
})

const networkLabel = computed(() => {
  if (networkStatus.value === 'offline') return 'Offline'
  if (isEthernet.value) return 'Ethernet'
  if (network.value?.connection_type === 'VPN' && network.value?.ethernet_connected) {
    return 'VPN · LAN'
  }
  return network.value?.ssid || network.value?.connection_type || 'Online'
})

const networkBadgeText = computed(() => {
  if (networkStatus.value === 'local') return 'Lokal'
  if (isEthernet.value && network.value?.link_speed_display) {
    return network.value.link_speed_display
  }
  if (networkStatus.value === 'online' && network.value?.ethernet_connected && !isEthernet.value) {
    return 'LAN'
  }
  return ''
})

const networkBadgeClass = computed(() =>
  networkStatus.value === 'local' ? 'text-[var(--r-warn)]' : 'text-[var(--r-subtle)]',
)

const networkDotClass = computed(() => {
  if (networkStatus.value === 'online') return 'bg-[#166534]'
  if (networkStatus.value === 'local') return 'bg-[#b45309]'
  return 'bg-[#b91c1c]'
})

const networkFooterText = computed(() => {
  if (network.value?.local_ip) return network.value.local_ip
  if (networkStatus.value === 'local') {
    return network.value?.link_speed_display || 'LAN Lokal'
  }
  if (networkStatus.value === 'online') {
    return network.value?.connection_type || 'Online'
  }
  return 'Offline'
})

const networkTooltip = computed(() => {
  if (networkStatus.value === 'offline') return 'Tidak ada koneksi jaringan'
  const parts = []
  const conn = network.value?.connection_type || 'Online'
  if (conn === 'Wi-Fi' && network.value?.ssid) {
    parts.push(`Wi-Fi (${network.value.ssid})`)
  } else if (network.value?.interface_name && network.value.interface_name !== conn) {
    parts.push(`${conn} (${network.value.interface_name})`)
  } else {
    parts.push(conn)
  }
  parts.push(networkStatus.value === 'online' ? 'Online' : 'Terhubung Lokal (Tanpa Internet)')
  if (network.value?.link_speed_display) parts.push(network.value.link_speed_display)
  if (network.value?.ip_version) parts.push(network.value.ip_version)
  if (network.value?.local_ip) parts.push(network.value.local_ip)
  return parts.join(' · ')
})

const batteryStatusClass = computed(() => {
  if (battery.value?.is_charging) return 'text-[var(--r-ok)]'
  if ((battery.value?.percent ?? 100) <= 20) return 'text-[var(--r-bad)]'
  return 'text-[var(--r-subtle)]'
})

const batteryBarClass = computed(() => {
  if (battery.value?.is_charging) return 'bg-[#166534]'
  const pct = battery.value?.percent ?? 100
  if (pct <= 20) return 'bg-[#b91c1c]'
  if (pct <= 35) return 'bg-[#b45309]'
  return 'bg-[var(--r-ink)]'
})

function clampPct(val) {
  const n = Number(val)
  if (!Number.isFinite(n)) return 0
  return Math.max(0, Math.min(100, n))
}

function formatPercent(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '--%'
  return `${Math.round(Number(val))}%`
}

function formatPercentOrNa(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'N/A'
  return `${Math.round(Number(val))}%`
}

function formatGb(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '--'
  return Number(val).toFixed(1)
}

function barClass(val, warnAt, critAt) {
  const n = Number(val) || 0
  if (n >= critAt) return 'bg-[#b91c1c]'
  if (n >= warnAt) return 'bg-[#b45309]'
  return 'bg-[var(--r-accent)]'
}

function usageTextClass(val, warnAt, critAt) {
  const n = Number(val) || 0
  if (n >= critAt) return 'text-[var(--r-bad)]'
  if (n >= warnAt) return 'text-[var(--r-warn)]'
  return 'text-[var(--r-subtle)]'
}

function tempChipClass(val, warnAt, critAt) {
  const n = Number(val) || 0
  if (n >= critAt) return 'bg-[var(--r-bad-bg)] text-[var(--r-bad)]'
  if (n >= warnAt) return 'bg-[var(--r-warn-bg)] text-[var(--r-warn)]'
  return 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
}
</script>
