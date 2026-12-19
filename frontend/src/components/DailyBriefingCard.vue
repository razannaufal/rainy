<template>
  <section class="r-surface overflow-hidden">
    <!-- Calm 1-Line Toggle Header -->
    <button
      type="button"
      @click="toggleExpand"
      :aria-expanded="expanded"
      class="flex w-full items-center justify-between gap-2.5 px-4 py-2.5 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
    >
      <div class="flex items-center gap-2 min-w-0">
        <Sunrise class="h-3.5 w-3.5 shrink-0 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
        <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Ringkasan Hari Ini</span>
        <span v-if="briefing" class="text-[11px] text-[var(--r-muted)] truncate">
          · {{ briefing.weather?.needs_umbrella ? 'Siapkan payung' : `${briefing.todos?.active_count || 0} tugas` }}
        </span>
      </div>
      <ChevronDown
        class="h-3.5 w-3.5 shrink-0 text-[var(--r-subtle)] transition-transform duration-150"
        :class="{ 'rotate-180 text-[var(--r-ink)]': expanded }"
        :stroke-width="1.9"
        aria-hidden="true"
      />
    </button>

    <!-- Expanded Zero-Token Local Briefing Body -->
    <div v-if="expanded" class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5">
      <div v-if="loading && !briefing" class="text-[11.5px] text-[var(--r-muted)]">
        Menyusun ringkasan lokal...
      </div>

      <template v-else-if="briefing">
        <div class="flex items-center justify-between gap-2">
          <div class="text-[12.5px] font-bold text-[var(--r-ink)] truncate">
            {{ briefing.greeting }} · <span class="font-medium text-[var(--r-muted)]">{{ briefing.date_label }}</span>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <button
              v-if="hasGeminiApiKey"
              type="button"
              @click="summarizeWithAi"
              :disabled="loading"
              class="r-btn r-btn-active h-6 px-2 text-[10.5px]"
              title="Minta Rainy AI merangkum kondisi hari ini dalam 3 kalimat"
            >
              <Sparkles class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
              <span>Ringkas AI</span>
            </button>
            <span class="rounded-[5px] bg-[var(--r-surface)] border border-[var(--r-line)] px-1.5 py-[2px] text-[10px] font-medium text-[var(--r-muted)]">
              0 Token
            </span>
          </div>
        </div>

        <!-- Weather & Umbrella + Next Prayer -->
        <div class="grid grid-cols-2 gap-2">
          <div class="rounded-[9px] border border-[var(--r-line-sky)] bg-[var(--r-surface)] px-3 py-2">
            <div class="flex items-center gap-1 text-[10.5px] font-semibold text-[var(--r-accent-ink)]">
              <Umbrella class="h-3 w-3 shrink-0" :stroke-width="1.9" aria-hidden="true" />
              <span>Cuaca {{ briefing.weather.city }}</span>
            </div>
            <p class="mt-1 text-[11px] leading-snug text-[var(--r-ink-2)]">
              {{ briefing.weather.umbrella_advice }}
            </p>
          </div>

          <div class="rounded-[9px] border border-[var(--r-line)] bg-[var(--r-surface)] px-3 py-2">
            <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">Sholat Terdekat</div>
            <div v-if="briefing.prayer?.available" class="mt-1 text-[11.5px] font-semibold text-[var(--r-ink)]">
              {{ briefing.prayer.name }} <span class="metric-num text-[var(--r-accent)]">{{ briefing.prayer.time }}</span>
              <div class="metric-num text-[10.5px] font-normal text-[var(--r-muted)]">
                {{ briefing.prayer.countdown_label }}
              </div>
            </div>
            <div v-else class="mt-1 text-[11px] text-[var(--r-subtle)]">Belum tersedia</div>
          </div>
        </div>

        <!-- Top Priority Tasks -->
        <div class="rounded-[9px] border border-[var(--r-line)] bg-[var(--r-surface)] px-3 py-2">
          <div class="flex items-center justify-between text-[10.5px] font-semibold text-[var(--r-muted)]">
            <span>Tugas Prioritas ({{ briefing.todos.active_count }} aktif)</span>
            <button
              type="button"
              @click="$emit('open-tasks')"
              class="text-[var(--r-accent-ink)] hover:underline"
            >
              Buka Tasks
            </button>
          </div>
          <ul v-if="briefing.todos.top_items?.length" class="mt-1.5 space-y-1">
            <li
              v-for="t in briefing.todos.top_items"
              :key="t.id"
              class="flex items-center justify-between gap-2 text-[11.5px]"
            >
              <span class="truncate text-[var(--r-ink)]">{{ t.title }}</span>
              <span v-if="t.due_time" class="metric-num shrink-0 text-[10.5px] text-[var(--r-subtle)]">
                {{ t.due_time }}
              </span>
            </li>
          </ul>
          <p v-else class="mt-1 text-[11px] text-[var(--r-subtle)]">
            Tidak ada tugas menumpuk. Siap fokus hari ini.
          </p>
        </div>

        <!-- Top 3 Tech News Headlines -->
        <div v-if="briefing.news?.length" class="rounded-[9px] border border-[var(--r-line)] bg-[var(--r-surface)] px-3 py-2">
          <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">Sorotan Tech Indonesia</div>
          <ul class="mt-1.5 space-y-1">
            <li v-for="(art, idx) in briefing.news" :key="idx">
              <button
                type="button"
                @click="openUrl(art.url)"
                class="flex w-full items-start justify-between gap-1.5 text-left text-[11px] leading-snug text-[var(--r-ink-2)] hover:text-[var(--r-accent)]"
              >
                <span class="line-clamp-1">{{ art.title }}</span>
                <span class="shrink-0 text-[10px] text-[var(--r-subtle)]">{{ art.source }}</span>
              </button>
            </li>
          </ul>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ChevronDown, Sparkles, Sunrise, Umbrella } from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

const props = defineProps({
  hasGeminiApiKey: {
    type: Boolean,
    default: false,
  },
  expandSignal: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits(['ask-ai-briefing', 'open-tasks'])

const api = useRainyApi()
const expanded = ref(false)
const loading = ref(false)
const briefing = ref(null)

async function loadBriefing() {
  loading.value = true
  try {
    const res = await api.getDailyBriefing()
    if (res && res.greeting) {
      briefing.value = res
    }
  } catch {
    // Keep resilient
  } finally {
    loading.value = false
  }
}

function toggleExpand() {
  expanded.value = !expanded.value
  if (expanded.value) {
    loadBriefing()
  }
}

async function summarizeWithAi() {
  if (!briefing.value) {
    await loadBriefing()
  }
  if (briefing.value?.ai_prompt) {
    emit('ask-ai-briefing', briefing.value.ai_prompt)
  }
}

async function openUrl(url) {
  if (!url) return
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

watch(
  () => props.expandSignal,
  () => {
    expanded.value = true
    loadBriefing()
  },
)
</script>
