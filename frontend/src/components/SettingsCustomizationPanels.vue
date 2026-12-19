<template>
  <!-- ====================================================================
       TAHAP A: TAMPILAN & TATA LETAK (Calm, 1-Screen Airy Layout)
       ==================================================================== -->
  <div v-if="section === 'appearance'" class="space-y-4">
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Tampilan</h3>
      <div class="r-surface r-rows overflow-hidden">
        <!-- Theme Mode -->
        <div class="flex items-center justify-between gap-3 px-4 py-3">
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Tema</span>
          <div class="r-segment shrink-0 text-[11px]" role="radiogroup" aria-label="Mode tema Rainy">
            <button
              v-for="opt in themeOptions"
              :key="opt.id"
              type="button"
              role="radio"
              :aria-checked="(settings.theme_mode || 'light') === opt.id"
              @click="$emit('update-setting', { theme_mode: opt.id })"
              class="r-segment-item inline-flex items-center gap-1 px-2.5 py-1"
              :class="{ 'is-active': (settings.theme_mode || 'light') === opt.id }"
            >
              <component :is="opt.icon" class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
              <span>{{ opt.label }}</span>
            </button>
          </div>
        </div>

        <!-- Accent Color Circular Dots (Single Clean Row) -->
        <div class="flex items-center justify-between gap-3 px-4 py-3">
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Aksen</span>
          <div class="flex items-center gap-2" role="radiogroup" aria-label="Pilih warna aksen">
            <button
              v-for="ac in resolvedAccents"
              :key="ac.id"
              type="button"
              role="radio"
              :aria-checked="(settings.accent_color || 'cerulean') === ac.id"
              :aria-label="ac.label"
              :title="ac.label"
              @click="$emit('update-setting', { accent_color: ac.id })"
              class="flex h-6 w-6 items-center justify-center rounded-full transition-transform hover:scale-110"
              :class="
                (settings.accent_color || 'cerulean') === ac.id
                  ? 'ring-2 ring-[var(--r-ink)] ring-offset-2 ring-offset-[var(--r-surface)]'
                  : 'opacity-85 hover:opacity-100'
              "
              :style="{ backgroundColor: ac.swatch }"
            >
              <Check
                v-if="(settings.accent_color || 'cerulean') === ac.id"
                class="h-3 w-3 text-white"
                :stroke-width="2.8"
                aria-hidden="true"
              />
            </button>
          </div>
        </div>

        <!-- Panel Size -->
        <div class="flex items-center justify-between gap-3 px-4 py-3">
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Ukuran Panel</span>
          <div class="r-segment shrink-0 text-[11px]" role="radiogroup" aria-label="Ukuran jendela panel">
            <button
              v-for="sz in panelSizeOptions"
              :key="sz.id"
              type="button"
              role="radio"
              :aria-checked="(settings.panel_size || 'default') === sz.id"
              :title="`${sz.label} (${sz.dim})`"
              @click="$emit('update-setting', { panel_size: sz.id })"
              class="r-segment-item px-2.5 py-1"
              :class="{ 'is-active': (settings.panel_size || 'default') === sz.id }"
            >
              {{ sz.label }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Tata Letak</h3>
      <div class="r-surface r-rows overflow-hidden">
        <!-- Visible Tabs on 1 Clean Row -->
        <div class="px-4 py-3 space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Tab Navigasi</span>
            <span class="text-[11px] text-[var(--r-subtle)]">Home selalu aktif</span>
          </div>
          <div class="grid grid-cols-4 gap-1.5">
            <button
              v-for="t in hideableTabOptions"
              :key="t.id"
              type="button"
              :aria-pressed="!isTabHidden(t.id)"
              @click="toggleTabVisibility(t.id)"
              class="r-btn h-7.5 px-2 text-[11.5px]"
              :class="!isTabHidden(t.id) ? 'r-btn-active' : 'r-btn-secondary opacity-65'"
            >
              {{ t.label }}
            </button>
          </div>
        </div>

        <!-- Home Widgets (Quiet 1-Line Switches) -->
        <label
          v-for="w in homeWidgetOptions"
          :key="w.id"
          class="flex items-center justify-between gap-3 px-4 py-2.5 cursor-pointer"
        >
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">{{ w.label }}</span>
          <button
            type="button"
            role="switch"
            :aria-label="`Tampilkan widget ${w.label}`"
            :aria-checked="isWidgetEnabled(w.id)"
            @click="toggleHomeWidget(w.id)"
            class="r-switch shrink-0"
            :class="{ 'is-on': isWidgetEnabled(w.id) }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>
      </div>
    </section>
  </div>

  <!-- ====================================================================
       TAHAP B: KONTEN & FOKUS (Progressive Disclosure Accordion)
       ==================================================================== -->
  <div v-else-if="section === 'content'" class="space-y-4">
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Konten & Produktivitas</h3>
      <div class="r-surface r-rows overflow-hidden">
        <!-- 1. Watchlist Row -->
        <div>
          <button
            type="button"
            @click="toggleContentAccordion('watchlist')"
            :aria-expanded="openContentKey === 'watchlist'"
            class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
          >
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Watchlist Saham & Crypto</span>
            <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
              <span class="metric-num">{{ watchlistSummary }}</span>
              <ChevronDown
                class="h-3.5 w-3.5 transition-transform duration-150"
                :class="{ 'rotate-180 text-[var(--r-ink)]': openContentKey === 'watchlist' }"
                :stroke-width="1.9"
                aria-hidden="true"
              />
            </span>
          </button>

          <div
            v-if="openContentKey === 'watchlist'"
            class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
          >
            <div class="flex flex-wrap items-center gap-1.5">
              <button type="button" @click="applyWatchlistPack('tech_global')" class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]">Tech Global</button>
              <button type="button" @click="applyWatchlistPack('idx_bluechip')" class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]">IDX Bluechip</button>
              <button type="button" @click="applyWatchlistPack('crypto')" class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]">Crypto</button>
              <button v-if="currentWatchlist.length" type="button" @click="resetWatchlist" class="r-btn r-btn-quiet h-6.5 px-2 text-[10.5px]">Reset</button>
            </div>

            <form class="flex items-center gap-1.5" @submit.prevent="addTicker">
              <input
                v-model="tickerSymbolDraft"
                type="text"
                maxlength="16"
                placeholder="BBCA.JK / BTC-USD"
                aria-label="Kode ticker saham atau crypto"
                class="r-input metric-num h-7.5 w-[138px] px-2 text-[11.5px] uppercase"
              />
              <input
                v-model="tickerNameDraft"
                type="text"
                maxlength="36"
                placeholder="Nama (opsional)"
                aria-label="Nama perusahaan atau aset opsional"
                class="r-input h-7.5 flex-1 min-w-0 px-2 text-[11.5px]"
              />
              <button type="submit" :disabled="!tickerSymbolDraft.trim()" class="r-btn r-btn-primary h-7.5 shrink-0 px-2.5 text-[11.5px]">
                Tambah
              </button>
            </form>

            <div v-if="currentWatchlist.length" class="flex flex-wrap gap-1.5">
              <span
                v-for="item in currentWatchlist"
                :key="item.symbol"
                class="inline-flex items-center gap-1 rounded-[6px] border border-[var(--r-line-sky)] bg-[var(--r-surface)] px-2 py-0.5 text-[11px]"
              >
                <span class="metric-num font-semibold text-[var(--r-ink)]">{{ item.symbol }}</span>
                <button type="button" @click="removeTicker(item.symbol)" class="text-[var(--r-muted)] hover:text-[var(--r-bad)]" :aria-label="`Hapus ${item.symbol}`">
                  <X class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
                </button>
              </span>
            </div>
            <p v-else class="text-[11px] text-[var(--r-muted)]">
              Default: NVDA, AAPL, MSFT, GOOGL, META, AMZN, TSLA, AMD.
            </p>
          </div>
        </div>

        <!-- 2. Custom RSS Row -->
        <div>
          <button
            type="button"
            @click="toggleContentAccordion('rss')"
            :aria-expanded="openContentKey === 'rss'"
            class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
          >
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Sumber Berita & RSS</span>
            <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
              <span class="metric-num">{{ rssSummary }}</span>
              <ChevronDown
                class="h-3.5 w-3.5 transition-transform duration-150"
                :class="{ 'rotate-180 text-[var(--r-ink)]': openContentKey === 'rss' }"
                :stroke-width="1.9"
                aria-hidden="true"
              />
            </span>
          </button>

          <div
            v-if="openContentKey === 'rss'"
            class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
          >
            <label class="flex items-center justify-between gap-3 cursor-pointer">
              <span class="text-[12px] font-medium text-[var(--r-ink)]">Sertakan 4 berita tech Indonesia bawaan</span>
              <button
                type="button"
                role="switch"
                aria-label="Sertakan berita tech Indonesia bawaan"
                :aria-checked="settings.include_default_rss !== false"
                @click="$emit('update-setting', { include_default_rss: settings.include_default_rss === false })"
                class="r-switch shrink-0"
                :class="{ 'is-on': settings.include_default_rss !== false }"
              >
                <span class="r-switch-thumb" />
              </button>
            </label>

            <form class="space-y-1.5" @submit.prevent="addRssFeed">
              <div class="flex items-center gap-1.5">
                <input
                  v-model="rssNameDraft"
                  type="text"
                  maxlength="32"
                  placeholder="Nama (mis. HN)"
                  aria-label="Nama sumber RSS"
                  class="r-input h-7.5 w-[112px] shrink-0 px-2 text-[11.5px]"
                />
                <input
                  v-model="rssUrlDraft"
                  type="url"
                  maxlength="360"
                  placeholder="https://.../rss"
                  aria-label="URL RSS feed publik"
                  class="r-input h-7.5 flex-1 min-w-0 px-2 text-[11.5px]"
                />
                <button type="submit" :disabled="!rssUrlDraft.trim()" class="r-btn r-btn-primary h-7.5 shrink-0 px-2.5 text-[11.5px]">
                  Tambah
                </button>
              </div>
              <p v-if="rssError" role="alert" class="text-[11px] text-[var(--r-bad)]">{{ rssError }}</p>
            </form>

            <div v-if="currentRssFeeds.length" class="space-y-1">
              <div
                v-for="(feed, idx) in currentRssFeeds"
                :key="feed.url"
                class="flex items-center justify-between gap-2 rounded-[7px] border border-[var(--r-line)] bg-[var(--r-surface)] px-2.5 py-1.5"
              >
                <div class="min-w-0 flex-1">
                  <div class="truncate text-[11.5px] font-semibold text-[var(--r-ink)]">{{ feed.name }}</div>
                  <div class="metric-num truncate text-[10px] text-[var(--r-muted)]">{{ feed.url }}</div>
                </div>
                <button type="button" @click="removeRssFeed(idx)" class="r-icon-btn !h-6 !w-6 shrink-0 hover:!text-[var(--r-bad)]" :aria-label="`Hapus RSS ${feed.name}`">
                  <Trash2 class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 3. Pomodoro Durations Row -->
        <div>
          <button
            type="button"
            @click="toggleContentAccordion('pomodoro')"
            :aria-expanded="openContentKey === 'pomodoro'"
            class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
          >
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Durasi Pomodoro</span>
            <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
              <span class="metric-num">{{ pomoFocus }} / {{ pomoShort }} / {{ pomoLong }}m</span>
              <ChevronDown
                class="h-3.5 w-3.5 transition-transform duration-150"
                :class="{ 'rotate-180 text-[var(--r-ink)]': openContentKey === 'pomodoro' }"
                :stroke-width="1.9"
                aria-hidden="true"
              />
            </span>
          </button>

          <div
            v-if="openContentKey === 'pomodoro'"
            class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
          >
            <div class="grid grid-cols-3 gap-2">
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">Fokus</span>
                <input v-model.number="pomoFocus" type="number" min="5" max="120" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">Istirahat</span>
                <input v-model.number="pomoShort" type="number" min="1" max="30" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">Panjang</span>
                <input v-model.number="pomoLong" type="number" min="5" max="60" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
            </div>
            <div class="flex items-center justify-between gap-2">
              <button type="button" @click="resetPomodoro" class="r-btn r-btn-quiet h-7 px-2 text-[11px]">Reset 25/5/15</button>
              <button type="button" @click="savePomodoro" class="r-btn r-btn-primary h-7 px-3 text-[11.5px]">Terapkan</button>
            </div>
            <p v-if="pomoFeedback" class="text-[11px] text-[var(--r-ok)]">{{ pomoFeedback }}</p>
          </div>
        </div>

        <!-- 4. Hardware Thresholds Row -->
        <div>
          <button
            type="button"
            @click="toggleContentAccordion('thresholds')"
            :aria-expanded="openContentKey === 'thresholds'"
            class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
          >
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Ambang Peringatan Hardware</span>
            <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
              <span class="metric-num">{{ thCpu }}° · {{ thGpu }}° · {{ thRam }}%</span>
              <ChevronDown
                class="h-3.5 w-3.5 transition-transform duration-150"
                :class="{ 'rotate-180 text-[var(--r-ink)]': openContentKey === 'thresholds' }"
                :stroke-width="1.9"
                aria-hidden="true"
              />
            </span>
          </button>

          <div
            v-if="openContentKey === 'thresholds'"
            class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
          >
            <div class="grid grid-cols-2 gap-2.5">
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">CPU Panas (°C)</span>
                <input v-model.number="thCpu" type="number" min="60" max="105" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">GPU Panas (°C)</span>
                <input v-model.number="thGpu" type="number" min="60" max="105" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">RAM Padat (%)</span>
                <input v-model.number="thRam" type="number" min="60" max="98" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
              <label class="space-y-1">
                <span class="block text-[11px] font-medium text-[var(--r-muted)]">Baterai Rendah (%)</span>
                <input v-model.number="thBatt" type="number" min="5" max="40" class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold" />
              </label>
            </div>
            <div class="flex items-center justify-between gap-2">
              <button type="button" @click="resetThresholds" class="r-btn r-btn-quiet h-7 px-2 text-[11px]">Reset</button>
              <button type="button" @click="saveThresholds" class="r-btn r-btn-primary h-7 px-3 text-[11.5px]">Simpan</button>
            </div>
            <p v-if="thFeedback" class="text-[11px] text-[var(--r-ok)]">{{ thFeedback }}</p>
          </div>
        </div>
      </div>
    </section>
  </div>

  <!-- ====================================================================
       TAHAP C (PART 1): AI PROVIDER SELECTOR
       ==================================================================== -->
  <section v-else-if="section === 'ai_provider'" class="space-y-1.5">
    <h3 class="r-section-label px-1">Provider AI</h3>
    <div class="r-surface p-3.5 space-y-3">
      <div class="r-segment w-full text-[11.5px]" role="radiogroup" aria-label="Pilih provider AI Rainy">
        <button
          v-for="p in providerOptions"
          :key="p.id"
          type="button"
          role="radio"
          :aria-checked="activeProvider === p.id"
          @click="$emit('update-setting', { ai_provider: p.id })"
          class="r-segment-item flex-1 py-1 text-center"
          :class="{ 'is-active': activeProvider === p.id }"
        >
          {{ p.label }}
        </button>
      </div>

      <!-- Ollama Local Configuration -->
      <div v-if="activeProvider === 'ollama'" class="space-y-2.5">
        <div class="grid grid-cols-1 gap-2">
          <input v-model="ollamaUrlDraft" type="url" placeholder="http://127.0.0.1:11434" aria-label="URL Server Ollama" class="r-input metric-num h-8 w-full px-2.5 text-[11.5px]" />
          <input v-model="ollamaModelDraft" type="text" placeholder="Model (mis. llama3.2, qwen2.5)" aria-label="Nama Model Ollama" class="r-input metric-num h-8 w-full px-2.5 text-[11.5px]" />
        </div>
        <div class="flex items-center gap-1.5">
          <button type="button" :disabled="testingProvider" @click="testProvider('ollama')" class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11.5px]">
            {{ testingProvider ? 'Mengecek...' : 'Tes & Deteksi Model' }}
          </button>
          <button type="button" @click="saveOllamaConfig" class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]">Simpan</button>
        </div>
        <div v-if="detectedModels.length" class="flex flex-wrap gap-1">
          <button
            v-for="m in detectedModels.slice(0, 12)"
            :key="m"
            type="button"
            @click="selectDetectedModel('ollama', m)"
            class="r-btn metric-num h-6 px-2 text-[10.5px]"
            :class="ollamaModelDraft === m ? 'r-btn-active' : 'r-btn-secondary'"
          >
            {{ m }}
          </button>
        </div>
        <p v-if="providerFeedback" class="text-[11px]" :class="providerFeedbackError ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'">
          {{ providerFeedback }}
        </p>
      </div>

      <!-- OpenAI-Compatible Configuration -->
      <div v-else-if="activeProvider === 'openai_compat'" class="space-y-2.5">
        <div class="flex flex-wrap gap-1">
          <button v-for="preset in openaiQuickPresets" :key="preset.label" type="button" @click="applyOpenaiPreset(preset)" class="r-btn r-btn-secondary h-6 px-2 text-[10.5px]">
            {{ preset.label }}
          </button>
        </div>
        <input v-model="openaiUrlDraft" type="url" placeholder="https://api.openai.com/v1" aria-label="Base URL OpenAI-compatible" class="r-input metric-num h-8 w-full px-2.5 text-[11.5px]" />
        <input v-model="openaiModelDraft" type="text" placeholder="Model ID (mis. gpt-4o-mini)" aria-label="Model ID OpenAI-compatible" class="r-input metric-num h-8 w-full px-2.5 text-[11.5px]" />
        <div class="flex items-center gap-1.5">
          <input
            v-model="openaiKeyDraft"
            type="password"
            autocomplete="off"
            :placeholder="hasOpenaiApiKey ? 'Key tersimpan (DPAPI) · ganti...' : 'API Key (opsional untuk lokal)'"
            aria-label="API Key OpenAI-compatible"
            class="r-input metric-num h-8 flex-1 px-2.5 text-[11.5px]"
          />
          <button type="button" :disabled="!openaiKeyDraft.trim()" @click="saveOpenaiKey" class="r-btn r-btn-secondary h-8 px-2.5 text-[11px]">Set</button>
          <button v-if="hasOpenaiApiKey" type="button" @click="clearOpenaiKey" class="r-btn r-btn-danger-soft h-8 px-2 text-[11px]">Hapus</button>
        </div>
        <div class="flex items-center gap-1.5">
          <button type="button" :disabled="testingProvider" @click="testProvider('openai_compat')" class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11.5px]">
            {{ testingProvider ? 'Mengecek...' : 'Tes Koneksi' }}
          </button>
          <button type="button" @click="saveOpenaiConfig" class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]">Simpan</button>
        </div>
        <p v-if="providerFeedback" class="text-[11px]" :class="providerFeedbackError ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'">
          {{ providerFeedback }}
        </p>
      </div>
    </div>
  </section>

  <!-- ====================================================================
       TAHAP C (PART 2): PERSONA, PER-TOOL & WORKFLOWS (Clean Accordion Card)
       ==================================================================== -->
  <section v-else-if="section === 'ai_extras'" class="space-y-1.5">
    <h3 class="r-section-label px-1">Kustomisasi AI & Workflow</h3>
    <div class="r-surface r-rows overflow-hidden">
      <!-- 1. Persona & Language -->
      <div>
        <button
          type="button"
          @click="toggleAiAccordion('persona')"
          :aria-expanded="openAiKey === 'persona'"
          class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
        >
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Persona & Bahasa</span>
          <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
            <span>{{ activePersonaLabel }} · {{ (settings.ai_language || 'id').toUpperCase() }}</span>
            <ChevronDown
              class="h-3.5 w-3.5 transition-transform duration-150"
              :class="{ 'rotate-180 text-[var(--r-ink)]': openAiKey === 'persona' }"
              :stroke-width="1.9"
              aria-hidden="true"
            />
          </span>
        </button>

        <div
          v-if="openAiKey === 'persona'"
          class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
        >
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="p in resolvedPersonas"
              :key="p.id"
              type="button"
              @click="$emit('update-setting', { ai_persona_preset: p.id })"
              class="r-btn h-7 px-2.5 text-[11px]"
              :class="(settings.ai_persona_preset || 'default') === p.id ? 'r-btn-active' : 'r-btn-secondary'"
            >
              {{ p.label }}
            </button>
          </div>

          <div class="flex items-center justify-between gap-2">
            <span class="text-[12px] font-medium text-[var(--r-ink)]">Bahasa</span>
            <div class="r-segment text-[11px]">
              <button
                v-for="lg in languageOptions"
                :key="lg.id"
                type="button"
                @click="$emit('update-setting', { ai_language: lg.id })"
                class="r-segment-item px-2.5 py-0.5"
                :class="{ 'is-active': (settings.ai_language || 'id') === lg.id }"
              >
                {{ lg.label }}
              </button>
            </div>
          </div>

          <textarea
            v-model="customPromptDraft"
            rows="3"
            maxlength="800"
            placeholder="Instruksi tambahan kustom (opsional, maks 800 karakter)..."
            aria-label="Instruksi tambahan persona AI"
            class="r-input rainy-scroll w-full resize-none px-2.5 py-2 text-[11.5px] leading-relaxed"
          />
          <div class="flex items-center justify-between gap-2">
            <span v-if="personaFeedback" class="text-[11px] text-[var(--r-ok)]">{{ personaFeedback }}</span>
            <span v-else class="metric-num text-[10.5px] text-[var(--r-subtle)]">{{ customPromptDraft.length }}/800</span>
            <button type="button" @click="savePersonaPrompt" class="r-btn r-btn-primary h-7 px-3 text-[11px]">Simpan</button>
          </div>
        </div>
      </div>

      <!-- 2. Per-Tool Permissions -->
      <div>
        <button
          type="button"
          @click="toggleAiAccordion('tools')"
          :aria-expanded="openAiKey === 'tools'"
          class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
        >
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Kontrol Alat (Tools)</span>
          <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
            <span class="metric-num">{{ enabledToolCount }}/{{ aiToolsCatalog.length }} aktif</span>
            <ChevronDown
              class="h-3.5 w-3.5 transition-transform duration-150"
              :class="{ 'rotate-180 text-[var(--r-ink)]': openAiKey === 'tools' }"
              :stroke-width="1.9"
              aria-hidden="true"
            />
          </span>
        </button>

        <div
          v-if="openAiKey === 'tools'"
          class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
        >
          <div class="flex items-center justify-between">
            <span class="text-[11px] text-[var(--r-muted)]">Klik alat untuk mematikan akses AI</span>
            <button
              v-if="disabledToolSet.size > 0"
              type="button"
              @click="$emit('update-setting', { ai_disabled_tools: [] })"
              class="text-[11px] font-semibold text-[var(--r-accent-ink)] hover:underline"
            >
              Aktifkan Semua
            </button>
          </div>
          <div v-for="group in groupedTools" :key="group.id" class="space-y-1.5">
            <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">{{ group.label }}</div>
            <div class="grid grid-cols-2 gap-1.5">
              <button
                v-for="tool in group.items"
                :key="tool.name"
                type="button"
                @click="toggleTool(tool.name)"
                :aria-pressed="!disabledToolSet.has(tool.name)"
                :title="tool.description"
                class="flex items-center justify-between gap-1.5 rounded-[7px] border px-2 py-1.5 text-left text-[11px] font-medium transition-colors"
                :class="
                  !disabledToolSet.has(tool.name)
                    ? 'border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)]'
                    : 'border-[var(--r-line)] bg-[var(--r-surface)] text-[var(--r-subtle)] line-through'
                "
              >
                <span class="truncate">{{ tool.label }}</span>
                <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="!disabledToolSet.has(tool.name) ? 'bg-[var(--r-ok)]' : 'bg-[var(--r-subtle)]'" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- 3. Custom Workflows (/macro) -->
      <div>
        <button
          type="button"
          @click="toggleAiAccordion('macros')"
          :aria-expanded="openAiKey === 'macros'"
          class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--r-surface-subtle)]"
        >
          <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Custom Workflows (/macro)</span>
          <span class="flex items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
            <span class="metric-num">{{ currentMacros.length }} aktif</span>
            <ChevronDown
              class="h-3.5 w-3.5 transition-transform duration-150"
              :class="{ 'rotate-180 text-[var(--r-ink)]': openAiKey === 'macros' }"
              :stroke-width="1.9"
              aria-hidden="true"
            />
          </span>
        </button>

        <div
          v-if="openAiKey === 'macros'"
          class="border-t border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-4 py-3 space-y-2.5"
        >
          <div class="flex flex-wrap items-center gap-1.5">
            <button type="button" @click="addStarterMacro('coding')" class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]">+ /coding</button>
            <button type="button" @click="addStarterMacro('pagi')" class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]">+ /pagi</button>
          </div>

          <div v-if="currentMacros.length" class="space-y-1.5">
            <div
              v-for="m in currentMacros"
              :key="m.id"
              class="flex items-center justify-between gap-2 rounded-[8px] border border-[var(--r-line)] bg-[var(--r-surface)] px-2.5 py-2"
            >
              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-1.5">
                  <span class="metric-num rounded-[4px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10.5px] font-semibold text-[var(--r-accent-ink)]">{{ m.command }}</span>
                  <span class="truncate text-[12px] font-semibold text-[var(--r-ink)]">{{ m.name }}</span>
                </div>
                <div class="mt-0.5 truncate text-[10.5px] text-[var(--r-muted)]">{{ describeMacro(m.steps) }}</div>
              </div>
              <button type="button" @click="deleteMacro(m.command)" class="r-icon-btn !h-6 !w-6 shrink-0 hover:!text-[var(--r-bad)]" :aria-label="`Hapus workflow ${m.command}`">
                <Trash2 class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div class="rounded-[9px] border border-[var(--r-line)] bg-[var(--r-surface)] p-2.5 space-y-2">
            <div class="flex items-center gap-1.5">
              <input v-model="macroCmdDraft" type="text" maxlength="24" placeholder="/kerja" aria-label="Perintah slash workflow" class="r-input metric-num h-7.5 w-[96px] shrink-0 px-2 text-[11.5px]" />
              <input v-model="macroNameDraft" type="text" maxlength="48" placeholder="Nama workflow" aria-label="Nama workflow" class="r-input h-7.5 flex-1 min-w-0 px-2 text-[11.5px]" />
            </div>

            <div v-if="macroDraftSteps.length" class="flex flex-wrap gap-1">
              <span
                v-for="(st, idx) in macroDraftSteps"
                :key="`draft-st-${idx}`"
                class="inline-flex items-center gap-1 rounded-[5px] border border-[var(--r-line-strong)] bg-[var(--r-surface-subtle)] px-2 py-0.5 text-[10.5px] text-[var(--r-ink)]"
              >
                <span>{{ idx + 1 }}. {{ describeOneStep(st) }}</span>
                <button type="button" @click="macroDraftSteps.splice(idx, 1)" class="text-[var(--r-muted)] hover:text-[var(--r-bad)]">
                  <X class="h-2.5 w-2.5" :stroke-width="2.2" aria-hidden="true" />
                </button>
              </span>
            </div>

            <div class="flex items-center gap-1.5">
              <select v-model="newStepType" aria-label="Pilih tipe langkah workflow" class="r-input r-select h-7 w-[112px] shrink-0 px-2 text-[11px]">
                <option value="pomodoro">Pomodoro</option>
                <option value="soundscape">Suara Fokus</option>
                <option value="open_tab">Buka Tab</option>
                <option value="launch_app">Buka App</option>
                <option value="open_url">Buka URL</option>
                <option value="ask_ai">Tanya AI</option>
                <option value="music">Musik</option>
              </select>

              <select v-if="newStepType === 'pomodoro'" v-model="newStepValue" class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]">
                <option value="focus">Mulai Fokus</option>
                <option value="short">Istirahat</option>
                <option value="long">Panjang</option>
              </select>
              <select v-else-if="newStepType === 'soundscape'" v-model="newStepValue" class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]">
                <option value="deep_focus">Deep Focus</option>
                <option value="hujan_malam">Hujan Malam</option>
                <option value="kedai_kopi">Kedai Kopi</option>
                <option value="santai">Santai</option>
                <option value="stop">Hentikan</option>
              </select>
              <select v-else-if="newStepType === 'open_tab'" v-model="newStepValue" class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]">
                <option value="home">Home</option>
                <option value="chat">Chat</option>
                <option value="music">Music</option>
                <option value="tasks">Tasks</option>
                <option value="news">News</option>
              </select>
              <select v-else-if="newStepType === 'music'" v-model="newStepValue" class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]">
                <option value="play_pause">Play / Pause</option>
                <option value="play">Putar</option>
                <option value="pause">Jeda</option>
                <option value="next">Berikutnya</option>
              </select>
              <input v-else v-model="newStepValue" type="text" :placeholder="stepPlaceholder" class="r-input h-7 flex-1 min-w-0 px-2 text-[11px]" />

              <button type="button" @click="appendDraftStep" class="r-btn r-btn-secondary h-7 shrink-0 px-2 text-[11px]">+ Aksi</button>
            </div>

            <div class="flex items-center justify-between gap-2">
              <span v-if="macroError" class="text-[11px] text-[var(--r-bad)]">{{ macroError }}</span>
              <span v-else class="text-[10.5px] text-[var(--r-muted)]">Panggil lewat Ctrl+K</span>
              <button type="button" :disabled="!macroCmdDraft.trim() || !macroDraftSteps.length" @click="saveNewMacro" class="r-btn r-btn-primary h-7 shrink-0 px-3 text-[11px]">
                Simpan
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Check, ChevronDown, Monitor, Moon, Sun, Trash2, X } from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

const props = defineProps({
  section: {
    type: String,
    required: true,
  },
  settings: {
    type: Object,
    default: () => ({}),
  },
  hasOpenaiApiKey: {
    type: Boolean,
    default: false,
  },
  accentColors: {
    type: Array,
    default: () => [],
  },
  watchlistPresets: {
    type: Object,
    default: () => ({}),
  },
  aiPersonas: {
    type: Array,
    default: () => [],
  },
  aiToolsCatalog: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['update-setting', 'settings-synced', 'openai-key-updated'])
const api = useRainyApi()

const openContentKey = ref('')
const openAiKey = ref('')

function toggleContentAccordion(key) {
  openContentKey.value = openContentKey.value === key ? '' : key
}

function toggleAiAccordion(key) {
  openAiKey.value = openAiKey.value === key ? '' : key
}

// --- Tahap A: Appearance ---
const themeOptions = [
  { id: 'light', label: 'Terang', icon: Sun },
  { id: 'dark', label: 'Gelap', icon: Moon },
  { id: 'system', label: 'Sistem', icon: Monitor },
]

const DEFAULT_ACCENTS = [
  { id: 'cerulean', label: 'Biru Langit', swatch: '#0369A1' },
  { id: 'indigo', label: 'Indigo', swatch: '#4338CA' },
  { id: 'emerald', label: 'Zamrud', swatch: '#047857' },
  { id: 'coral', label: 'Koral', swatch: '#B94A39' },
  { id: 'amber', label: 'Amber', swatch: '#B45309' },
  { id: 'violet', label: 'Violet', swatch: '#6D28D9' },
]

const resolvedAccents = computed(() =>
  props.accentColors?.length ? props.accentColors : DEFAULT_ACCENTS,
)

const panelSizeOptions = [
  { id: 'compact', label: 'Ringkas', dim: '400×560' },
  { id: 'default', label: 'Standar', dim: '440×620' },
  { id: 'large', label: 'Lebar', dim: '500×680' },
]

const hideableTabOptions = [
  { id: 'chat', label: 'Chat' },
  { id: 'music', label: 'Music' },
  { id: 'tasks', label: 'Tasks' },
  { id: 'news', label: 'News' },
]

const homeWidgetOptions = [
  { id: 'ambient', label: 'Cuaca & Jadwal Sholat' },
  { id: 'briefing', label: 'Ringkasan Hari Ini' },
  { id: 'hardware', label: 'Telemetri Hardware' },
]

function isTabHidden(tabId) {
  return Array.isArray(props.settings?.hidden_tabs) && props.settings.hidden_tabs.includes(tabId)
}

function toggleTabVisibility(tabId) {
  const prev = Array.isArray(props.settings?.hidden_tabs) ? [...props.settings.hidden_tabs] : []
  const next = prev.includes(tabId) ? prev.filter((id) => id !== tabId) : [...prev, tabId]
  emit('update-setting', { hidden_tabs: next })
}

function isWidgetEnabled(widgetId) {
  const hw = props.settings?.home_widgets
  if (!hw || typeof hw !== 'object') return true
  return hw[widgetId] !== false
}

function toggleHomeWidget(widgetId) {
  const cur =
    props.settings?.home_widgets && typeof props.settings.home_widgets === 'object'
      ? { ambient: true, briefing: true, hardware: true, ...props.settings.home_widgets }
      : { ambient: true, briefing: true, hardware: true }
  cur[widgetId] = !cur[widgetId]
  emit('update-setting', { home_widgets: cur })
}

// --- Tahap B: Watchlist, RSS, Pomodoro, Thresholds ---
const tickerSymbolDraft = ref('')
const tickerNameDraft = ref('')
const currentWatchlist = computed(() =>
  Array.isArray(props.settings?.stock_watchlist) ? props.settings.stock_watchlist : [],
)
const watchlistSummary = computed(() =>
  currentWatchlist.value.length ? `${currentWatchlist.value.length} aset` : 'Default (8)',
)

function applyWatchlistPack(packId) {
  const pack = props.watchlistPresets?.[packId]
  if (!Array.isArray(pack)) return
  emit('update-setting', { stock_watchlist: pack })
}

function resetWatchlist() {
  emit('update-setting', { stock_watchlist: [] })
}

function addTicker() {
  const sym = tickerSymbolDraft.value.trim().toUpperCase()
  if (!sym) return
  const name = tickerNameDraft.value.trim() || sym
  const base = currentWatchlist.value.length
    ? [...currentWatchlist.value]
    : [...(props.watchlistPresets?.tech_global || [])]
  if (!base.some((x) => x.symbol === sym)) {
    base.push({ symbol: sym, name })
  }
  emit('update-setting', { stock_watchlist: base.slice(0, 16) })
  tickerSymbolDraft.value = ''
  tickerNameDraft.value = ''
}

function removeTicker(sym) {
  const next = currentWatchlist.value.filter((x) => x.symbol !== sym)
  emit('update-setting', { stock_watchlist: next })
}

const rssNameDraft = ref('')
const rssUrlDraft = ref('')
const rssError = ref('')
const currentRssFeeds = computed(() =>
  Array.isArray(props.settings?.custom_rss_feeds) ? props.settings.custom_rss_feeds : [],
)
const rssSummary = computed(() => {
  const defCount = props.settings?.include_default_rss !== false ? 4 : 0
  const total = defCount + currentRssFeeds.value.length
  return `${total || 4} sumber`
})

async function addRssFeed() {
  rssError.value = ''
  const url = rssUrlDraft.value.trim()
  if (!url.startsWith('http://') && !url.startsWith('https://')) {
    rssError.value = 'URL harus diawali http:// atau https://'
    return
  }
  const name = rssNameDraft.value.trim() || url.replace(/^https?:\/\/(www\.)?/i, '').split('/')[0]
  const next = [...currentRssFeeds.value, { name, url, enabled: true }]
  try {
    const res = await api.updateSettings({ custom_rss_feeds: next })
    emit('settings-synced', res)
    rssNameDraft.value = ''
    rssUrlDraft.value = ''
  } catch (err) {
    rssError.value = err?.message || 'URL RSS ditolak atau tidak valid.'
  }
}

function removeRssFeed(idx) {
  const next = currentRssFeeds.value.filter((_, i) => i !== idx)
  emit('update-setting', { custom_rss_feeds: next })
}

const pomoFocus = ref(Number(props.settings?.pomodoro_focus_min) || 25)
const pomoShort = ref(Number(props.settings?.pomodoro_short_min) || 5)
const pomoLong = ref(Number(props.settings?.pomodoro_long_min) || 15)
const pomoFeedback = ref('')

watch(
  () => [props.settings?.pomodoro_focus_min, props.settings?.pomodoro_short_min, props.settings?.pomodoro_long_min],
  ([f, s, l]) => {
    if (f) pomoFocus.value = Number(f)
    if (s) pomoShort.value = Number(s)
    if (l) pomoLong.value = Number(l)
  },
)

function savePomodoro() {
  emit('update-setting', {
    pomodoro_focus_min: Math.max(5, Math.min(120, Math.round(Number(pomoFocus.value) || 25))),
    pomodoro_short_min: Math.max(1, Math.min(30, Math.round(Number(pomoShort.value) || 5))),
    pomodoro_long_min: Math.max(5, Math.min(60, Math.round(Number(pomoLong.value) || 15))),
  })
  pomoFeedback.value = 'Durasi Pomodoro disimpan.'
  window.setTimeout(() => { pomoFeedback.value = '' }, 2500)
}

function resetPomodoro() {
  pomoFocus.value = 25
  pomoShort.value = 5
  pomoLong.value = 15
  savePomodoro()
}

const thCpu = ref(Number(props.settings?.threshold_cpu_temp) || 85)
const thGpu = ref(Number(props.settings?.threshold_gpu_temp) || 80)
const thRam = ref(Number(props.settings?.threshold_ram_percent) || 92)
const thBatt = ref(Number(props.settings?.threshold_battery_low) || 20)
const thFeedback = ref('')

watch(
  () => [
    props.settings?.threshold_cpu_temp,
    props.settings?.threshold_gpu_temp,
    props.settings?.threshold_ram_percent,
    props.settings?.threshold_battery_low,
  ],
  ([c, g, r, b]) => {
    if (c) thCpu.value = Number(c)
    if (g) thGpu.value = Number(g)
    if (r) thRam.value = Number(r)
    if (b) thBatt.value = Number(b)
  },
)

function saveThresholds() {
  emit('update-setting', {
    threshold_cpu_temp: Math.max(60, Math.min(105, Math.round(Number(thCpu.value) || 85))),
    threshold_gpu_temp: Math.max(60, Math.min(105, Math.round(Number(thGpu.value) || 80))),
    threshold_ram_percent: Math.max(60, Math.min(98, Math.round(Number(thRam.value) || 92))),
    threshold_battery_low: Math.max(5, Math.min(40, Math.round(Number(thBatt.value) || 20))),
  })
  thFeedback.value = 'Ambang hardware disimpan.'
  window.setTimeout(() => { thFeedback.value = '' }, 2500)
}

function resetThresholds() {
  thCpu.value = 85
  thGpu.value = 80
  thRam.value = 92
  thBatt.value = 20
  saveThresholds()
}

// --- Tahap C: AI Provider, Persona, Per-Tool, Macros ---
const providerOptions = [
  { id: 'gemini', label: 'Gemini' },
  { id: 'ollama', label: 'Ollama' },
  { id: 'openai_compat', label: 'OpenAI' },
]

const openaiQuickPresets = [
  { label: 'OpenAI', url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  { label: 'OpenRouter', url: 'https://openrouter.ai/api/v1', model: 'openai/gpt-4o-mini' },
  { label: 'Groq', url: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile' },
  { label: 'DeepSeek', url: 'https://api.deepseek.com/v1', model: 'deepseek-chat' },
  { label: 'LM Studio', url: 'http://127.0.0.1:1234/v1', model: 'local-model' },
]

const activeProvider = computed(() => props.settings?.ai_provider || 'gemini')
const ollamaUrlDraft = ref(props.settings?.ollama_base_url || 'http://127.0.0.1:11434')
const ollamaModelDraft = ref(props.settings?.ollama_model || 'llama3.2')
const openaiUrlDraft = ref(props.settings?.openai_base_url || 'https://api.openai.com/v1')
const openaiModelDraft = ref(props.settings?.openai_model || 'gpt-4o-mini')
const openaiKeyDraft = ref('')
const testingProvider = ref(false)
const providerFeedback = ref('')
const providerFeedbackError = ref(false)
const detectedModels = ref([])

watch(
  () => [
    props.settings?.ollama_base_url,
    props.settings?.ollama_model,
    props.settings?.openai_base_url,
    props.settings?.openai_model,
  ],
  ([ou, om, xu, xm]) => {
    if (ou) ollamaUrlDraft.value = ou
    if (om) ollamaModelDraft.value = om
    if (xu) openaiUrlDraft.value = xu
    if (xm) openaiModelDraft.value = xm
  },
)

function applyOpenaiPreset(preset) {
  openaiUrlDraft.value = preset.url
  openaiModelDraft.value = preset.model
}

async function testProvider(prov) {
  testingProvider.value = true
  providerFeedback.value = ''
  providerFeedbackError.value = false
  detectedModels.value = []
  try {
    const baseUrl = prov === 'ollama' ? ollamaUrlDraft.value : openaiUrlDraft.value
    const res = await api.testAiProvider({
      provider: prov,
      base_url: baseUrl,
      api_key: prov === 'openai_compat' ? openaiKeyDraft.value : '',
    })
    providerFeedbackError.value = !res?.ok
    providerFeedback.value = res?.detail || (res?.ok ? 'Terhubung.' : 'Gagal terhubung.')
    if (Array.isArray(res?.models) && res.models.length) {
      detectedModels.value = res.models
      if (prov === 'ollama' && !res.models.includes(ollamaModelDraft.value)) {
        ollamaModelDraft.value = res.models[0]
      }
    }
  } catch (err) {
    providerFeedbackError.value = true
    providerFeedback.value = err?.message || 'Gagal menguji koneksi provider.'
  } finally {
    testingProvider.value = false
  }
}

function selectDetectedModel(prov, name) {
  if (prov === 'ollama') {
    ollamaModelDraft.value = name
    saveOllamaConfig()
  }
}

function saveOllamaConfig() {
  emit('update-setting', {
    ai_provider: 'ollama',
    ollama_base_url: ollamaUrlDraft.value.trim() || 'http://127.0.0.1:11434',
    ollama_model: ollamaModelDraft.value.trim() || 'llama3.2',
  })
  providerFeedbackError.value = false
  providerFeedback.value = `Ollama (${ollamaModelDraft.value.trim()}) disimpan.`
}

function saveOpenaiConfig() {
  emit('update-setting', {
    ai_provider: 'openai_compat',
    openai_base_url: openaiUrlDraft.value.trim() || 'https://api.openai.com/v1',
    openai_model: openaiModelDraft.value.trim() || 'gpt-4o-mini',
  })
  providerFeedbackError.value = false
  providerFeedback.value = `${openaiModelDraft.value.trim()} disimpan.`
}

async function saveOpenaiKey() {
  const key = openaiKeyDraft.value.trim()
  if (!key) return
  try {
    const res = await api.saveOpenaiApiKey(key)
    openaiKeyDraft.value = ''
    emit('openai-key-updated', res)
    providerFeedbackError.value = false
    providerFeedback.value = 'API Key disimpan terenkripsi (DPAPI).'
  } catch (err) {
    providerFeedbackError.value = true
    providerFeedback.value = err?.message || 'Gagal menyimpan API Key.'
  }
}

async function clearOpenaiKey() {
  try {
    const res = await api.deleteOpenaiApiKey()
    emit('openai-key-updated', res)
    providerFeedbackError.value = false
    providerFeedback.value = 'API Key dihapus.'
  } catch {
    // Ignore
  }
}

const DEFAULT_PERSONAS = [
  { id: 'default', label: 'Ringkas' },
  { id: 'coder', label: 'Engineer' },
  { id: 'friendly', label: 'Santai' },
  { id: 'concise', label: 'Singkat' },
  { id: 'custom', label: 'Kustom' },
]
const resolvedPersonas = computed(() =>
  props.aiPersonas?.length ? props.aiPersonas : DEFAULT_PERSONAS,
)
const activePersonaLabel = computed(() => {
  const cur = props.settings?.ai_persona_preset || 'default'
  return resolvedPersonas.value.find((p) => p.id === cur)?.label || 'Ringkas'
})
const languageOptions = [
  { id: 'id', label: 'Indonesia' },
  { id: 'en', label: 'English' },
  { id: 'auto', label: 'Auto' },
]
const customPromptDraft = ref(props.settings?.ai_custom_prompt || '')
const personaFeedback = ref('')

watch(
  () => props.settings?.ai_custom_prompt,
  (val) => {
    if (typeof val === 'string') customPromptDraft.value = val
  },
)

function savePersonaPrompt() {
  emit('update-setting', { ai_custom_prompt: customPromptDraft.value.trim() })
  personaFeedback.value = 'Prompt disimpan.'
  window.setTimeout(() => { personaFeedback.value = '' }, 2400)
}

const disabledToolSet = computed(
  () => new Set(Array.isArray(props.settings?.ai_disabled_tools) ? props.settings.ai_disabled_tools : []),
)
const enabledToolCount = computed(
  () => props.aiToolsCatalog.filter((t) => !disabledToolSet.value.has(t.name)).length,
)

const CATEGORY_LABELS = {
  sistem: 'Sistem & Jaringan',
  info: 'Cuaca, Sholat, Watchlist & Berita',
  tugas: 'Tugas & Catatan',
  musik: 'Musik & Clipboard',
  utilitas: 'Aplikasi & Kalkulator',
}

const groupedTools = computed(() => {
  const map = new Map()
  for (const t of props.aiToolsCatalog || []) {
    const cat = t.category || 'utilitas'
    if (!map.has(cat)) {
      map.set(cat, { id: cat, label: CATEGORY_LABELS[cat] || cat, items: [] })
    }
    map.get(cat).items.push(t)
  }
  return Array.from(map.values())
})

function toggleTool(toolName) {
  const next = new Set(disabledToolSet.value)
  if (next.has(toolName)) next.delete(toolName)
  else next.add(toolName)
  emit('update-setting', { ai_disabled_tools: Array.from(next) })
}

const currentMacros = computed(() =>
  Array.isArray(props.settings?.custom_macros) ? props.settings.custom_macros : [],
)
const macroCmdDraft = ref('')
const macroNameDraft = ref('')
const macroDraftSteps = ref([])
const newStepType = ref('pomodoro')
const newStepValue = ref('focus')
const macroError = ref('')

watch(newStepType, (t) => {
  if (t === 'pomodoro') newStepValue.value = 'focus'
  else if (t === 'soundscape') newStepValue.value = 'deep_focus'
  else if (t === 'open_tab') newStepValue.value = 'tasks'
  else if (t === 'music') newStepValue.value = 'play_pause'
  else newStepValue.value = ''
})

const stepPlaceholder = computed(() => {
  if (newStepType.value === 'launch_app') return 'Nama app (mis. VS Code)'
  if (newStepType.value === 'open_url') return 'https://github.com'
  if (newStepType.value === 'ask_ai') return 'Prompt AI...'
  return ''
})

function appendDraftStep() {
  macroError.value = ''
  if (macroDraftSteps.value.length >= 6) {
    macroError.value = 'Maksimal 6 langkah.'
    return
  }
  const t = newStepType.value
  const v = String(newStepValue.value || '').trim()
  if (t === 'pomodoro') {
    macroDraftSteps.value.push({ type: 'pomodoro', mode: v || 'focus', auto_start: true })
  } else if (t === 'soundscape') {
    macroDraftSteps.value.push(
      v === 'stop'
        ? { type: 'soundscape', action: 'stop', preset: '' }
        : { type: 'soundscape', action: 'preset', preset: v || 'deep_focus' },
    )
  } else if (t === 'open_tab') {
    macroDraftSteps.value.push({ type: 'open_tab', tab: v || 'home' })
  } else if (t === 'music') {
    macroDraftSteps.value.push({ type: 'music', action: v || 'play_pause' })
  } else if (t === 'launch_app') {
    if (!v) { macroError.value = 'Isi nama aplikasi.'; return }
    macroDraftSteps.value.push({ type: 'launch_app', app_name: v })
    newStepValue.value = ''
  } else if (t === 'open_url') {
    if (!v.startsWith('http://') && !v.startsWith('https://')) {
      macroError.value = 'URL harus http:// atau https://.'
      return
    }
    macroDraftSteps.value.push({ type: 'open_url', url: v })
    newStepValue.value = ''
  } else if (t === 'ask_ai') {
    if (!v) { macroError.value = 'Isi prompt AI.'; return }
    macroDraftSteps.value.push({ type: 'ask_ai', prompt: v })
    newStepValue.value = ''
  }
}

function saveNewMacro() {
  macroError.value = ''
  const rawSlug = macroCmdDraft.value.trim().toLowerCase().replace(/^\/+/, '').replace(/[^a-z0-9_-]/g, '')
  if (!rawSlug) {
    macroError.value = 'Isi perintah (mis. /coding).'
    return
  }
  if (!macroDraftSteps.value.length) {
    macroError.value = 'Tambahkan minimal 1 aksi.'
    return
  }
  const cmd = `/${rawSlug}`
  const name = macroNameDraft.value.trim() || rawSlug.replace(/[-_]+/g, ' ')
  const next = [
    ...currentMacros.value.filter((m) => m.command !== cmd),
    { command: cmd, name, steps: [...macroDraftSteps.value] },
  ]
  emit('update-setting', { custom_macros: next })
  macroCmdDraft.value = ''
  macroNameDraft.value = ''
  macroDraftSteps.value = []
}

function addStarterMacro(kind) {
  const templates = {
    coding: {
      command: '/coding',
      name: 'Mode Coding Fokus',
      steps: [
        { type: 'soundscape', action: 'preset', preset: 'deep_focus' },
        { type: 'pomodoro', mode: 'focus', auto_start: true },
        { type: 'open_tab', tab: 'tasks' },
      ],
    },
    pagi: {
      command: '/pagi',
      name: 'Cek Pagi Cepat',
      steps: [
        { type: 'open_tab', tab: 'chat' },
        { type: 'ask_ai', prompt: 'Berikan ringkasan hari ini: cuaca, sholat berikutnya, tugas prioritas, dan 2 berita tech.' },
      ],
    },
  }
  const tpl = templates[kind]
  if (!tpl) return
  const next = [...currentMacros.value.filter((m) => m.command !== tpl.command), tpl]
  emit('update-setting', { custom_macros: next })
}

function deleteMacro(command) {
  const next = currentMacros.value.filter((m) => m.command !== command)
  emit('update-setting', { custom_macros: next })
}

function describeOneStep(st) {
  if (!st) return ''
  if (st.type === 'pomodoro') return `Pomodoro (${st.mode || 'focus'})`
  if (st.type === 'soundscape') return st.action === 'stop' ? 'Stop Suara' : `Suara ${st.preset || 'fokus'}`
  if (st.type === 'open_tab') return `Tab ${st.tab || 'home'}`
  if (st.type === 'launch_app') return `App ${st.app_name}`
  if (st.type === 'open_url') return 'Buka URL'
  if (st.type === 'ask_ai') return 'Tanya AI'
  if (st.type === 'music') return `Musik ${st.action}`
  return st.type
}

function describeMacro(steps) {
  return (steps || []).map(describeOneStep).join(' -> ')
}
</script>
