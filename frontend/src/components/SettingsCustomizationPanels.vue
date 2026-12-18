<template>
  <!-- ====================================================================
       TAHAP A: TAMPILAN & LAYOUT
       ==================================================================== -->
  <div v-if="section === 'appearance'" class="space-y-3.5">
    <!-- Theme Mode & Accent Color -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Tema & Warna Aksen</h3>
      <div class="r-surface r-rows overflow-hidden">
        <!-- Theme Mode -->
        <div class="flex items-center justify-between gap-2.5 px-3.5 py-2.5">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Mode Tema</div>
            <div class="text-[11px] text-[var(--r-muted)]">Terang, Gelap, atau ikuti Windows</div>
          </div>
          <div class="r-segment shrink-0 text-[11px]" role="radiogroup" aria-label="Mode tema Rainy">
            <button
              v-for="opt in themeOptions"
              :key="opt.id"
              type="button"
              role="radio"
              :aria-checked="(settings.theme_mode || 'light') === opt.id"
              @click="$emit('update-setting', { theme_mode: opt.id })"
              class="r-segment-item inline-flex items-center gap-1 px-2 py-1"
              :class="{ 'is-active': (settings.theme_mode || 'light') === opt.id }"
            >
              <component :is="opt.icon" class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
              <span>{{ opt.label }}</span>
            </button>
          </div>
        </div>

        <!-- Accent Swatches -->
        <div class="px-3.5 py-2.5 space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Warna Aksen</span>
            <span class="text-[11px] font-medium text-[var(--r-muted)]">{{ activeAccentLabel }}</span>
          </div>
          <div class="grid grid-cols-6 gap-1.5" role="radiogroup" aria-label="Pilih warna aksen">
            <button
              v-for="ac in resolvedAccents"
              :key="ac.id"
              type="button"
              role="radio"
              :aria-checked="(settings.accent_color || 'cerulean') === ac.id"
              :aria-label="ac.label"
              :title="ac.label"
              @click="$emit('update-setting', { accent_color: ac.id })"
              class="flex h-8 items-center justify-center rounded-[8px] border transition-all"
              :class="
                (settings.accent_color || 'cerulean') === ac.id
                  ? 'border-[var(--r-ink)] ring-1 ring-[var(--r-ink)]'
                  : 'border-[var(--r-line-strong)] hover:scale-[1.03]'
              "
              :style="{ backgroundColor: ac.swatch }"
            >
              <Check
                v-if="(settings.accent_color || 'cerulean') === ac.id"
                class="h-3.5 w-3.5 text-white"
                :stroke-width="2.6"
                aria-hidden="true"
              />
            </button>
          </div>
        </div>

        <!-- Panel Size -->
        <div class="px-3.5 py-2.5 space-y-2">
          <div class="flex items-center justify-between gap-2">
            <div>
              <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Ukuran Panel</div>
              <div class="text-[11px] text-[var(--r-muted)]">Ubah lebar & tinggi jendela panel Rainy</div>
            </div>
          </div>
          <div class="grid grid-cols-3 gap-1.5" role="radiogroup" aria-label="Ukuran jendela panel">
            <button
              v-for="sz in panelSizeOptions"
              :key="sz.id"
              type="button"
              role="radio"
              :aria-checked="(settings.panel_size || 'default') === sz.id"
              @click="$emit('update-setting', { panel_size: sz.id })"
              class="r-btn h-auto flex-col gap-0.5 py-1.5 text-center"
              :class="(settings.panel_size || 'default') === sz.id ? 'r-btn-active' : 'r-btn-secondary'"
            >
              <span class="text-[11.5px] font-semibold">{{ sz.label }}</span>
              <span class="metric-num text-[10px] opacity-75">{{ sz.dim }}</span>
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- Visible Tabs -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Tampil / Sembunyi Tab</h3>
      <div class="r-surface r-rows overflow-hidden">
        <div class="flex items-center justify-between px-3.5 py-2 text-[11px] text-[var(--r-muted)]">
          <span>Tab Home selalu aktif sebagai beranda utama.</span>
        </div>
        <label
          v-for="t in hideableTabOptions"
          :key="t.id"
          class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer"
        >
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">{{ t.label }}</div>
            <div class="text-[11px] text-[var(--r-muted)]">{{ t.desc }}</div>
          </div>
          <button
            type="button"
            role="switch"
            :aria-label="`Tampilkan tab ${t.label}`"
            :aria-checked="!isTabHidden(t.id)"
            @click="toggleTabVisibility(t.id)"
            class="r-switch shrink-0"
            :class="{ 'is-on': !isTabHidden(t.id) }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>
      </div>
    </section>

    <!-- Home Widgets -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Widget di Tab Home</h3>
      <div class="r-surface r-rows overflow-hidden">
        <label
          v-for="w in homeWidgetOptions"
          :key="w.id"
          class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer"
        >
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">{{ w.label }}</div>
            <div class="text-[11px] text-[var(--r-muted)]">{{ w.desc }}</div>
          </div>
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
       TAHAP B: KONTEN, PRODUKTIVITAS & AMBANG HARDWARE
       ==================================================================== -->
  <div v-else-if="section === 'content'" class="space-y-3.5">
    <!-- Custom Watchlist (US Tech / IDX / Crypto) -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Custom Watchlist (Saham, IDX & Crypto)</h3>
      <div class="r-surface p-3.5 space-y-2.5">
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            @click="applyWatchlistPack('tech_global')"
            class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]"
          >
            Tech Global
          </button>
          <button
            type="button"
            @click="applyWatchlistPack('idx_bluechip')"
            class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]"
          >
            IDX Bluechip (.JK)
          </button>
          <button
            type="button"
            @click="applyWatchlistPack('crypto')"
            class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]"
          >
            Crypto (-USD)
          </button>
          <button
            v-if="currentWatchlist.length"
            type="button"
            @click="resetWatchlist"
            class="r-btn r-btn-quiet h-6.5 px-2 text-[10.5px]"
          >
            Reset Default
          </button>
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
          <button
            type="submit"
            :disabled="!tickerSymbolDraft.trim()"
            class="r-btn r-btn-primary h-7.5 shrink-0 px-2.5 text-[11.5px]"
          >
            Tambah
          </button>
        </form>

        <div v-if="currentWatchlist.length" class="flex flex-wrap gap-1.5">
          <span
            v-for="item in currentWatchlist"
            :key="item.symbol"
            class="inline-flex items-center gap-1 rounded-[6px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-2 py-0.5 text-[11px]"
          >
            <span class="metric-num font-semibold text-[var(--r-ink)]">{{ item.symbol }}</span>
            <span v-if="item.name && item.name !== item.symbol" class="max-w-[90px] truncate text-[var(--r-muted)]">
              {{ item.name }}
            </span>
            <button
              type="button"
              @click="removeTicker(item.symbol)"
              class="ml-0.5 text-[var(--r-muted)] hover:text-[var(--r-bad)]"
              :aria-label="`Hapus ${item.symbol}`"
            >
              <X class="h-3 w-3" :stroke-width="2" aria-hidden="true" />
            </button>
          </span>
        </div>
        <p v-else class="text-[11px] text-[var(--r-muted)]">
          Sedang memakai daftar bawaan: NVDA, AAPL, MSFT, GOOGL, META, AMZN, TSLA, AMD.
        </p>
      </div>
    </section>

    <!-- Custom RSS Feeds -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Sumber Berita & Custom RSS</h3>
      <div class="r-surface r-rows overflow-hidden">
        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Sertakan Berita Tech Indonesia Bawaan</div>
            <div class="text-[11px] text-[var(--r-muted)]">CNBC Tech, CNN Teknologi, DetikINET, Antara Tekno</div>
          </div>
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

        <div class="px-3.5 py-2.5 space-y-2">
          <form class="space-y-1.5" @submit.prevent="addRssFeed">
            <div class="flex items-center gap-1.5">
              <input
                v-model="rssNameDraft"
                type="text"
                maxlength="32"
                placeholder="Nama (mis. HN)"
                aria-label="Nama sumber RSS"
                class="r-input h-7.5 w-[118px] shrink-0 px-2 text-[11.5px]"
              />
              <input
                v-model="rssUrlDraft"
                type="url"
                maxlength="360"
                placeholder="https://.../rss"
                aria-label="URL RSS feed publik"
                class="r-input h-7.5 flex-1 min-w-0 px-2 text-[11.5px]"
              />
              <button
                type="submit"
                :disabled="!rssUrlDraft.trim()"
                class="r-btn r-btn-primary h-7.5 shrink-0 px-2.5 text-[11.5px]"
              >
                Tambah
              </button>
            </div>
            <p v-if="rssError" role="alert" class="text-[11px] text-[var(--r-bad)]">{{ rssError }}</p>
          </form>

          <div v-if="currentRssFeeds.length" class="space-y-1">
            <div
              v-for="(feed, idx) in currentRssFeeds"
              :key="feed.url"
              class="flex items-center justify-between gap-2 rounded-[7px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2.5 py-1.5"
            >
              <div class="min-w-0 flex-1">
                <div class="truncate text-[11.5px] font-semibold text-[var(--r-ink)]">{{ feed.name }}</div>
                <div class="metric-num truncate text-[10px] text-[var(--r-muted)]">{{ feed.url }}</div>
              </div>
              <button
                type="button"
                @click="removeRssFeed(idx)"
                class="r-icon-btn !h-6 !w-6 shrink-0 hover:!text-[var(--r-bad)]"
                :aria-label="`Hapus RSS ${feed.name}`"
              >
                <Trash2 class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
              </button>
            </div>
          </div>
          <p v-else class="text-[11px] text-[var(--r-muted)]">
            Belum ada RSS kustom. Tambahkan URL RSS publik (https://...) untuk tampil di tab News.
          </p>
        </div>
      </div>
    </section>

    <!-- Custom Pomodoro Durations -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Durasi Timer Pomodoro (Menit)</h3>
      <div class="r-surface p-3.5 space-y-2.5">
        <div class="grid grid-cols-3 gap-2">
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Fokus (5-120)</span>
            <input
              v-model.number="pomoFocus"
              type="number"
              min="5"
              max="120"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Istirahat (1-30)</span>
            <input
              v-model.number="pomoShort"
              type="number"
              min="1"
              max="30"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Panjang (5-60)</span>
            <input
              v-model.number="pomoLong"
              type="number"
              min="5"
              max="60"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
        </div>
        <div class="flex items-center justify-between gap-2">
          <button type="button" @click="resetPomodoro" class="r-btn r-btn-quiet h-7 px-2 text-[11px]">
            Reset 25/5/15
          </button>
          <button type="button" @click="savePomodoro" class="r-btn r-btn-primary h-7 px-3 text-[11.5px]">
            Terapkan Durasi
          </button>
        </div>
        <p v-if="pomoFeedback" class="text-[11px] text-[var(--r-ok)]">{{ pomoFeedback }}</p>
      </div>
    </section>

    <!-- Custom Hardware Alert Thresholds -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Ambang Peringatan Hardware & Maskot</h3>
      <div class="r-surface p-3.5 space-y-2.5">
        <div class="grid grid-cols-2 gap-2.5">
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Suhu CPU Panas (°C)</span>
            <input
              v-model.number="thCpu"
              type="number"
              min="60"
              max="105"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Suhu GPU Panas (°C)</span>
            <input
              v-model.number="thGpu"
              type="number"
              min="60"
              max="105"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">RAM Padat (%)</span>
            <input
              v-model.number="thRam"
              type="number"
              min="60"
              max="98"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Baterai Rendah (%)</span>
            <input
              v-model.number="thBatt"
              type="number"
              min="5"
              max="40"
              class="r-input metric-num h-7.5 w-full px-2 text-[12px] font-semibold"
            />
          </label>
        </div>
        <div class="flex items-center justify-between gap-2">
          <button type="button" @click="resetThresholds" class="r-btn r-btn-quiet h-7 px-2 text-[11px]">
            Reset Default
          </button>
          <button type="button" @click="saveThresholds" class="r-btn r-btn-primary h-7 px-3 text-[11.5px]">
            Simpan Ambang
          </button>
        </div>
        <p v-if="thFeedback" class="text-[11px] text-[var(--r-ok)]">{{ thFeedback }}</p>
      </div>
    </section>
  </div>

  <!-- ====================================================================
       TAHAP C (PART 1): AI PROVIDER SELECTOR (GEMINI / OLLAMA / OPENAI-COMPAT)
       ==================================================================== -->
  <section v-else-if="section === 'ai_provider'" class="space-y-1.5">
    <h3 class="r-section-label px-1">Provider AI</h3>
    <div class="r-surface p-3.5 space-y-2.5">
      <div class="r-segment w-full text-[11px]" role="radiogroup" aria-label="Pilih provider AI Rainy">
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
      <div v-if="activeProvider === 'ollama'" class="space-y-2 pt-1">
        <div class="grid grid-cols-1 gap-2">
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">URL Server Ollama</span>
            <input
              v-model="ollamaUrlDraft"
              type="url"
              placeholder="http://127.0.0.1:11434"
              class="r-input metric-num h-7.5 w-full px-2.5 text-[11.5px]"
            />
          </label>
          <label class="space-y-1">
            <span class="block text-[11px] font-medium text-[var(--r-muted)]">Nama Model Ollama</span>
            <input
              v-model="ollamaModelDraft"
              type="text"
              placeholder="llama3.2, qwen2.5, mistral..."
              class="r-input metric-num h-7.5 w-full px-2.5 text-[11.5px]"
            />
          </label>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            :disabled="testingProvider"
            @click="testProvider('ollama')"
            class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11.5px]"
          >
            {{ testingProvider ? 'Mengecek...' : 'Tes & Deteksi Model' }}
          </button>
          <button
            type="button"
            @click="saveOllamaConfig"
            class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]"
          >
            Simpan
          </button>
        </div>

        <div v-if="detectedModels.length" class="flex flex-wrap gap-1 pt-0.5">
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

        <p
          v-if="providerFeedback"
          class="text-[11px] leading-snug"
          :class="providerFeedbackError ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'"
        >
          {{ providerFeedback }}
        </p>
      </div>

      <!-- OpenAI-Compatible Configuration -->
      <div v-else-if="activeProvider === 'openai_compat'" class="space-y-2 pt-1">
        <div class="flex flex-wrap gap-1">
          <button
            v-for="preset in openaiQuickPresets"
            :key="preset.label"
            type="button"
            @click="applyOpenaiPreset(preset)"
            class="r-btn r-btn-secondary h-6 px-2 text-[10.5px]"
          >
            {{ preset.label }}
          </button>
        </div>

        <label class="block space-y-1">
          <span class="block text-[11px] font-medium text-[var(--r-muted)]">Base URL (v1)</span>
          <input
            v-model="openaiUrlDraft"
            type="url"
            placeholder="https://api.openai.com/v1"
            class="r-input metric-num h-7.5 w-full px-2.5 text-[11.5px]"
          />
        </label>

        <label class="block space-y-1">
          <span class="block text-[11px] font-medium text-[var(--r-muted)]">Model ID</span>
          <input
            v-model="openaiModelDraft"
            type="text"
            placeholder="gpt-4o-mini, deepseek-chat, llama-3.3-70b-versatile..."
            class="r-input metric-num h-7.5 w-full px-2.5 text-[11.5px]"
          />
        </label>

        <div class="space-y-1">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-medium text-[var(--r-muted)]">API Key (Terenkripsi DPAPI)</span>
            <span
              class="rounded-[4px] px-1.5 py-[1px] text-[10px] font-semibold"
              :class="hasOpenaiApiKey ? 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]' : 'bg-[var(--r-surface-active)] text-[var(--r-muted)]'"
            >
              {{ hasOpenaiApiKey ? 'Tersimpan' : 'Opsional utk lokal' }}
            </span>
          </div>
          <div class="flex items-center gap-1.5">
            <input
              v-model="openaiKeyDraft"
              type="password"
              autocomplete="off"
              :placeholder="hasOpenaiApiKey ? 'Ganti API Key baru...' : 'sk-... (kosongkan jika LM Studio lokal)'"
              class="r-input metric-num h-7.5 flex-1 px-2 text-[11.5px]"
            />
            <button
              type="button"
              :disabled="!openaiKeyDraft.trim()"
              @click="saveOpenaiKey"
              class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11px]"
            >
              Set Key
            </button>
            <button
              v-if="hasOpenaiApiKey"
              type="button"
              @click="clearOpenaiKey"
              class="r-btn r-btn-danger-soft h-7.5 px-2 text-[11px]"
            >
              Hapus
            </button>
          </div>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            :disabled="testingProvider"
            @click="testProvider('openai_compat')"
            class="r-btn r-btn-secondary h-7.5 px-2.5 text-[11.5px]"
          >
            {{ testingProvider ? 'Mengecek...' : 'Tes Koneksi' }}
          </button>
          <button
            type="button"
            @click="saveOpenaiConfig"
            class="r-btn r-btn-primary h-7.5 px-3 text-[11.5px]"
          >
            Simpan
          </button>
        </div>

        <p
          v-if="providerFeedback"
          class="text-[11px] leading-snug"
          :class="providerFeedbackError ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'"
        >
          {{ providerFeedback }}
        </p>
      </div>
    </div>
  </section>

  <!-- ====================================================================
       TAHAP C (PART 2): PERSONA AI, PER-TOOL CONTROLS & CUSTOM WORKFLOWS (/macro)
       ==================================================================== -->
  <div v-else-if="section === 'ai_extras'" class="space-y-3.5">
    <!-- Custom AI Persona & Language -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Persona & Gaya Bahasa AI</h3>
      <div class="r-surface p-3.5 space-y-2.5">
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
          <span class="text-[12px] font-medium text-[var(--r-ink)]">Bahasa Jawaban</span>
          <div class="r-segment text-[11px]">
            <button
              v-for="lg in languageOptions"
              :key="lg.id"
              type="button"
              @click="$emit('update-setting', { ai_language: lg.id })"
              class="r-segment-item px-2 py-0.5"
              :class="{ 'is-active': (settings.ai_language || 'id') === lg.id }"
            >
              {{ lg.label }}
            </button>
          </div>
        </div>

        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-[11px] text-[var(--r-muted)]">
            <span>Instruksi Tambahan / Persona Kustom</span>
            <span class="metric-num">{{ customPromptDraft.length }}/800</span>
          </div>
          <textarea
            v-model="customPromptDraft"
            rows="3"
            maxlength="800"
            placeholder="Contoh: Jawab seperti mentor Rust & Python, berikan contoh ringkas dan hindari basa-basi."
            class="r-input rainy-scroll w-full resize-none px-2.5 py-2 text-[11.5px] leading-relaxed"
          />
          <div class="flex items-center justify-between gap-2">
            <span v-if="personaFeedback" class="text-[11px] text-[var(--r-ok)]">{{ personaFeedback }}</span>
            <span v-else class="text-[10.5px] text-[var(--r-subtle)]">Berlaku untuk Gemini, Ollama, dan OpenAI-compatible</span>
            <button
              type="button"
              @click="savePersonaPrompt"
              class="r-btn r-btn-primary h-7 shrink-0 px-3 text-[11px]"
            >
              Simpan Prompt
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- Per-Tool Permissions -->
    <section class="space-y-1.5">
      <div class="flex items-center justify-between px-1">
        <h3 class="r-section-label">Kontrol Per-Tool AI</h3>
        <div class="flex items-center gap-2">
          <span class="metric-num text-[10.5px] text-[var(--r-muted)]">
            {{ enabledToolCount }}/{{ aiToolsCatalog.length }} aktif
          </span>
          <button
            v-if="disabledToolSet.size > 0"
            type="button"
            @click="$emit('update-setting', { ai_disabled_tools: [] })"
            class="text-[10.5px] font-semibold text-[var(--r-accent-ink)] hover:underline"
          >
            Aktifkan Semua
          </button>
        </div>
      </div>

      <div class="r-surface overflow-hidden">
        <button
          type="button"
          @click="showToolMatrix = !showToolMatrix"
          class="flex w-full items-center justify-between gap-2 px-3.5 py-2.5 text-left hover:bg-[var(--r-surface-subtle)]"
        >
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Izin Akses Alat Lokal AI</div>
            <div class="text-[11px] text-[var(--r-muted)]">
              Matikan tool tertentu jika tidak ingin AI mengaksesnya (mis. Buka Aplikasi, Speedtest, Clipboard)
            </div>
          </div>
          <ChevronDown
            class="h-4 w-4 shrink-0 text-[var(--r-muted)] transition-transform"
            :class="{ 'rotate-180': showToolMatrix }"
            :stroke-width="1.9"
            aria-hidden="true"
          />
        </button>

        <div v-if="showToolMatrix" class="border-t border-[var(--r-line)] px-3.5 py-2.5 space-y-2.5">
          <div
            v-for="group in groupedTools"
            :key="group.id"
            class="space-y-1.5"
          >
            <div class="text-[10.5px] font-semibold uppercase tracking-[0.03em] text-[var(--r-muted)]">
              {{ group.label }}
            </div>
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
                    : 'border-[var(--r-line)] bg-[var(--r-surface-subtle)] text-[var(--r-subtle)] line-through'
                "
              >
                <span class="truncate">{{ tool.label }}</span>
                <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="!disabledToolSet.has(tool.name) ? 'bg-[var(--r-ok)]' : 'bg-[var(--r-subtle)]'" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Custom Workflows (/macro in Ctrl + K) -->
    <section class="space-y-1.5">
      <div class="flex items-center justify-between px-1">
        <h3 class="r-section-label">Custom Workflows (/macro di Ctrl+K)</h3>
        <span class="metric-num text-[10.5px] text-[var(--r-muted)]">{{ currentMacros.length }} aktif</span>
      </div>

      <div class="r-surface p-3.5 space-y-2.5">
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            @click="addStarterMacro('coding')"
            class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]"
          >
            + Template /coding
          </button>
          <button
            type="button"
            @click="addStarterMacro('pagi')"
            class="r-btn r-btn-secondary h-6.5 px-2 text-[10.5px]"
          >
            + Template /pagi
          </button>
        </div>

        <!-- Saved Macros List -->
        <div v-if="currentMacros.length" class="space-y-1.5">
          <div
            v-for="m in currentMacros"
            :key="m.id"
            class="flex items-center justify-between gap-2 rounded-[8px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2.5 py-2"
          >
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1.5">
                <span class="metric-num rounded-[4px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10.5px] font-semibold text-[var(--r-accent-ink)]">
                  {{ m.command }}
                </span>
                <span class="truncate text-[12px] font-semibold text-[var(--r-ink)]">{{ m.name }}</span>
              </div>
              <div class="mt-0.5 truncate text-[10.5px] text-[var(--r-muted)]">
                {{ describeMacro(m.steps) }}
              </div>
            </div>
            <button
              type="button"
              @click="deleteMacro(m.command)"
              class="r-icon-btn !h-6 !w-6 shrink-0 hover:!text-[var(--r-bad)]"
              :aria-label="`Hapus workflow ${m.command}`"
            >
              <Trash2 class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
            </button>
          </div>
        </div>

        <!-- New Macro Builder -->
        <div class="rounded-[9px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] p-2.5 space-y-2">
          <div class="text-[11.5px] font-semibold text-[var(--r-ink)]">Buat Workflow Baru</div>
          <div class="flex items-center gap-1.5">
            <input
              v-model="macroCmdDraft"
              type="text"
              maxlength="24"
              placeholder="/kerja"
              aria-label="Perintah slash workflow"
              class="r-input metric-num h-7.5 w-[105px] shrink-0 px-2 text-[11.5px]"
            />
            <input
              v-model="macroNameDraft"
              type="text"
              maxlength="48"
              placeholder="Nama workflow (mis. Mode Kerja)"
              aria-label="Nama workflow"
              class="r-input h-7.5 flex-1 min-w-0 px-2 text-[11.5px]"
            />
          </div>

          <!-- Draft Steps Preview -->
          <div v-if="macroDraftSteps.length" class="flex flex-wrap gap-1">
            <span
              v-for="(st, idx) in macroDraftSteps"
              :key="`draft-st-${idx}`"
              class="inline-flex items-center gap-1 rounded-[5px] border border-[var(--r-line-strong)] bg-[var(--r-surface)] px-2 py-0.5 text-[10.5px] text-[var(--r-ink)]"
            >
              <span>{{ idx + 1 }}. {{ describeOneStep(st) }}</span>
              <button type="button" @click="macroDraftSteps.splice(idx, 1)" class="text-[var(--r-muted)] hover:text-[var(--r-bad)]">
                <X class="h-2.5 w-2.5" :stroke-width="2.2" aria-hidden="true" />
              </button>
            </span>
          </div>

          <!-- Step Adder -->
          <div class="flex items-center gap-1.5">
            <select
              v-model="newStepType"
              aria-label="Pilih tipe langkah workflow"
              class="r-input r-select h-7 w-[122px] shrink-0 px-2 text-[11px]"
            >
              <option value="pomodoro">Pomodoro</option>
              <option value="soundscape">Suara Fokus</option>
              <option value="open_tab">Buka Tab</option>
              <option value="launch_app">Buka Aplikasi</option>
              <option value="open_url">Buka URL</option>
              <option value="ask_ai">Tanya AI</option>
              <option value="music">Kontrol Musik</option>
            </select>

            <select
              v-if="newStepType === 'pomodoro'"
              v-model="newStepValue"
              class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]"
            >
              <option value="focus">Mulai Fokus</option>
              <option value="short">Istirahat Singkat</option>
              <option value="long">Istirahat Panjang</option>
            </select>
            <select
              v-else-if="newStepType === 'soundscape'"
              v-model="newStepValue"
              class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]"
            >
              <option value="deep_focus">Preset Deep Focus</option>
              <option value="hujan_malam">Preset Hujan Malam</option>
              <option value="kedai_kopi">Preset Kedai Kopi</option>
              <option value="santai">Preset Santai</option>
              <option value="stop">Hentikan Suara</option>
            </select>
            <select
              v-else-if="newStepType === 'open_tab'"
              v-model="newStepValue"
              class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]"
            >
              <option value="home">Tab Home</option>
              <option value="chat">Tab Chat</option>
              <option value="music">Tab Music</option>
              <option value="tasks">Tab Tasks</option>
              <option value="news">Tab News</option>
            </select>
            <select
              v-else-if="newStepType === 'music'"
              v-model="newStepValue"
              class="r-input r-select h-7 flex-1 min-w-0 px-2 text-[11px]"
            >
              <option value="play_pause">Play / Pause</option>
              <option value="play">Putar</option>
              <option value="pause">Jeda</option>
              <option value="next">Lagu Berikutnya</option>
            </select>
            <input
              v-else
              v-model="newStepValue"
              type="text"
              :placeholder="stepPlaceholder"
              class="r-input h-7 flex-1 min-w-0 px-2 text-[11px]"
            />

            <button
              type="button"
              @click="appendDraftStep"
              class="r-btn r-btn-secondary h-7 shrink-0 px-2 text-[11px]"
            >
              + Aksi
            </button>
          </div>

          <div class="flex items-center justify-between gap-2 pt-0.5">
            <span v-if="macroError" class="text-[11px] text-[var(--r-bad)]">{{ macroError }}</span>
            <span v-else class="text-[10.5px] text-[var(--r-muted)]">Ketik /perintah atau /macro di Ctrl+K</span>
            <button
              type="button"
              :disabled="!macroCmdDraft.trim() || !macroDraftSteps.length"
              @click="saveNewMacro"
              class="r-btn r-btn-primary h-7 shrink-0 px-3 text-[11px]"
            >
              Simpan Workflow
            </button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Check, ChevronDown, Monitor, Moon, Sun, Trash2, X } from 'lucide-vue-next'
import { useRainyApi } from '../composables/useRainyApi'

const props = defineProps({
  section: {
    type: String,
    required: true, // 'appearance' | 'content' | 'ai_provider' | 'ai_extras'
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

const activeAccentLabel = computed(() => {
  const cur = props.settings?.accent_color || 'cerulean'
  return resolvedAccents.value.find((a) => a.id === cur)?.label || 'Biru Langit'
})

const panelSizeOptions = [
  { id: 'compact', label: 'Ringkas', dim: '400×560' },
  { id: 'default', label: 'Standar', dim: '440×620' },
  { id: 'large', label: 'Lebar', dim: '500×680' },
]

const hideableTabOptions = [
  { id: 'chat', label: 'Tab Chat', desc: 'Asisten AI & Rainy Vision' },
  { id: 'music', label: 'Tab Music', desc: 'Kontrol media, lirik, & suara fokus' },
  { id: 'tasks', label: 'Tab Tasks', desc: 'Pomodoro, daftar tugas, clipboard, & catatan' },
  { id: 'news', label: 'Tab News', desc: 'Watchlist saham/crypto & berita RSS' },
]

const homeWidgetOptions = [
  { id: 'ambient', label: 'Cuaca & Jadwal Sholat', desc: 'Kartu status maskot, cuaca lokal, & sholat' },
  { id: 'briefing', label: 'Ringkasan Hari Ini', desc: 'Briefing terpadu 0 token di tab Home' },
  { id: 'hardware', label: 'Telemetri Hardware', desc: 'CPU, RAM, GPU, baterai, jaringan, & partisi' },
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
  const cur = props.settings?.home_widgets && typeof props.settings.home_widgets === 'object'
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
  pomoFeedback.value = 'Durasi Pomodoro diperbarui.'
  window.setTimeout(() => { pomoFeedback.value = '' }, 2800)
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
  thFeedback.value = 'Ambang peringatan hardware disimpan.'
  window.setTimeout(() => { thFeedback.value = '' }, 2800)
}

function resetThresholds() {
  thCpu.value = 85
  thGpu.value = 80
  thRam.value = 92
  thBatt.value = 20
  saveThresholds()
}

// --- Tahap C: AI Provider, Persona, Per-Tool Controls, Macros ---
const providerOptions = [
  { id: 'gemini', label: 'Gemini' },
  { id: 'ollama', label: 'Ollama Lokal' },
  { id: 'openai_compat', label: 'OpenAI-Compat' },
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
  providerFeedback.value = `Konfigurasi Ollama (${ollamaModelDraft.value.trim()}) disimpan.`
}

function saveOpenaiConfig() {
  emit('update-setting', {
    ai_provider: 'openai_compat',
    openai_base_url: openaiUrlDraft.value.trim() || 'https://api.openai.com/v1',
    openai_model: openaiModelDraft.value.trim() || 'gpt-4o-mini',
  })
  providerFeedbackError.value = false
  providerFeedback.value = `Konfigurasi ${openaiModelDraft.value.trim()} disimpan.`
}

async function saveOpenaiKey() {
  const key = openaiKeyDraft.value.trim()
  if (!key) return
  try {
    const res = await api.saveOpenaiApiKey(key)
    openaiKeyDraft.value = ''
    emit('openai-key-updated', res)
    providerFeedbackError.value = false
    providerFeedback.value = 'API Key OpenAI-compatible disimpan terenkripsi (DPAPI).'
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
    providerFeedback.value = 'API Key OpenAI-compatible dihapus.'
  } catch {
    // Ignore
  }
}

// Persona & Language
const DEFAULT_PERSONAS = [
  { id: 'default', label: 'Asisten Ringkas' },
  { id: 'coder', label: 'Senior Engineer' },
  { id: 'friendly', label: 'Teman Santai' },
  { id: 'concise', label: 'Ultra Singkat' },
  { id: 'custom', label: 'Prompt Kustom' },
]
const resolvedPersonas = computed(() =>
  props.aiPersonas?.length ? props.aiPersonas : DEFAULT_PERSONAS,
)
const languageOptions = [
  { id: 'id', label: 'Indonesia' },
  { id: 'en', label: 'English' },
  { id: 'auto', label: 'Otomatis' },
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
  personaFeedback.value = 'Prompt persona disimpan.'
  window.setTimeout(() => { personaFeedback.value = '' }, 2600)
}

// Per-Tool Controls
const showToolMatrix = ref(false)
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
  if (next.has(toolName)) {
    next.delete(toolName)
  } else {
    next.add(toolName)
  }
  emit('update-setting', { ai_disabled_tools: Array.from(next) })
}

// Custom Workflows (/macro)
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
  if (newStepType.value === 'launch_app') return 'Nama app (mis. Visual Studio Code)'
  if (newStepType.value === 'open_url') return 'https://github.com'
  if (newStepType.value === 'ask_ai') return 'Prompt AI (mis. Ringkas tugas hari ini)'
  return ''
})

function appendDraftStep() {
  macroError.value = ''
  if (macroDraftSteps.value.length >= 6) {
    macroError.value = 'Maksimal 6 langkah per workflow.'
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
    if (!v) { macroError.value = 'Masukkan nama aplikasi.'; return }
    macroDraftSteps.value.push({ type: 'launch_app', app_name: v })
    newStepValue.value = ''
  } else if (t === 'open_url') {
    if (!v.startsWith('http://') && !v.startsWith('https://')) {
      macroError.value = 'URL harus diawali http:// atau https://.'
      return
    }
    macroDraftSteps.value.push({ type: 'open_url', url: v })
    newStepValue.value = ''
  } else if (t === 'ask_ai') {
    if (!v) { macroError.value = 'Masukkan prompt AI.'; return }
    macroDraftSteps.value.push({ type: 'ask_ai', prompt: v })
    newStepValue.value = ''
  }
}

function saveNewMacro() {
  macroError.value = ''
  const rawSlug = macroCmdDraft.value.trim().toLowerCase().replace(/^\/+/, '').replace(/[^a-z0-9_-]/g, '')
  if (!rawSlug) {
    macroError.value = 'Perintah harus huruf/angka (contoh: /coding).'
    return
  }
  if (!macroDraftSteps.value.length) {
    macroError.value = 'Tambahkan minimal 1 langkah.'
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
