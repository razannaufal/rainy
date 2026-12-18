<template>
  <div class="space-y-3.5">
    <!-- Settings Category Switcher (4 Compact Groups) -->
    <div class="r-segment w-full text-[11px]" role="tablist" aria-label="Kategori Pengaturan">
      <button
        v-for="cat in settingsTabs"
        :key="cat.id"
        type="button"
        role="tab"
        :aria-selected="activeSettingsTab === cat.id"
        @click="activeSettingsTab = cat.id"
        class="r-segment-item flex-1 py-1 text-center"
        :class="{ 'is-active': activeSettingsTab === cat.id }"
      >
        {{ cat.label }}
      </button>
    </div>

    <!-- TAB: TAMPILAN (Tahap A) -->
    <SettingsCustomizationPanels
      v-if="activeSettingsTab === 'appearance'"
      section="appearance"
      :settings="settings"
      :accent-colors="accentColors"
      @update-setting="$emit('update-setting', $event)"
      @settings-synced="$emit('settings-synced', $event)"
    />

    <!-- TAB: KONTEN & FOKUS (Tahap B) -->
    <SettingsCustomizationPanels
      v-else-if="activeSettingsTab === 'content'"
      section="content"
      :settings="settings"
      :watchlist-presets="watchlistPresets"
      @update-setting="$emit('update-setting', $event)"
      @settings-synced="$emit('settings-synced', $event)"
    />

    <!-- TAB: AI & MACRO (Tahap C + Gemini) -->
    <template v-else-if="activeSettingsTab === 'ai'">
      <SettingsCustomizationPanels
        section="ai_provider"
        :settings="settings"
        :has-openai-api-key="hasOpenaiApiKey"
        @update-setting="$emit('update-setting', $event)"
        @settings-synced="$emit('settings-synced', $event)"
        @openai-key-updated="$emit('openai-key-updated', $event)"
      />

      <!-- 2. AI & Gemini (Phase 3 + Epic 1 Security) -->
      <section
        v-show="(settings.ai_provider || 'gemini') === 'gemini'"
        id="settings-ai-section"
        ref="aiSectionRef"
        class="space-y-1.5"
      >
        <h3 class="r-section-label px-1">AI & Gemini</h3>
      <div class="r-surface r-rows overflow-hidden">
        <!-- API Key Row -->
        <div class="px-3.5 py-2.5 space-y-2">
          <div class="flex items-start justify-between gap-2.5">
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="text-[12.5px] font-semibold text-[var(--r-ink)]">Gemini API Key</span>
                <span
                  class="inline-flex items-center gap-1 rounded-[5px] px-1.5 py-[1px] text-[10.5px] font-semibold"
                  :class="keyStatusBadgeClass"
                >
                  {{ keyStatusBadgeLabel }}
                </span>
              </div>
              <div class="mt-0.5 text-[11.5px] text-[var(--r-muted)]">
                {{ keyStorageHint }}
              </div>
            </div>

            <div v-if="hasGeminiApiKey" class="flex shrink-0 items-center gap-1">
              <template v-if="confirmDeleteKey">
                <button
                  type="button"
                  @click="removeApiKey"
                  :disabled="savingKey"
                  class="r-btn r-btn-danger-soft h-7 px-2 text-[11px] font-semibold"
                >
                  Ya, Hapus
                </button>
                <button
                  type="button"
                  @click="confirmDeleteKey = false"
                  :disabled="savingKey"
                  class="r-btn r-btn-quiet h-7 px-2 text-[11px]"
                >
                  Batal
                </button>
              </template>
              <button
                v-else
                type="button"
                @click="confirmDeleteKey = true"
                :disabled="savingKey"
                class="r-btn r-btn-danger-soft h-7 px-2.5 text-[11.5px]"
              >
                Hapus
              </button>
            </div>
          </div>

          <form class="flex items-center gap-2" @submit.prevent="submitApiKey(false)">
            <input
              ref="apiKeyInputRef"
              v-model="apiKeyDraft"
              type="password"
              autocomplete="off"
              aria-label="Gemini API Key"
              :placeholder="hasGeminiApiKey ? 'Ganti API Key baru...' : 'Tempel Gemini API Key (AIza...)'"
              class="r-input h-8 w-full px-2.5 text-[12px] metric-num"
            />
            <button
              type="submit"
              :disabled="!apiKeyDraft.trim() || savingKey"
              class="r-btn r-btn-secondary h-8 shrink-0 px-3 text-[12px]"
            >
              {{ savingKey ? 'Cek...' : 'Simpan' }}
            </button>
          </form>

          <div v-if="keyFeedback" class="flex items-center justify-between gap-2 text-[11px]">
            <p class="leading-snug" :class="keyFeedbackClass">
              {{ keyFeedback }}
            </p>
            <button
              v-if="canSaveOffline && apiKeyDraft.trim()"
              type="button"
              @click="submitApiKey(true)"
              :disabled="savingKey"
              class="r-btn r-btn-secondary h-6 shrink-0 px-2 text-[10.5px]"
            >
              Simpan Offline
            </button>
          </div>
        </div>

        <!-- Primary Model -->
        <div class="flex items-center justify-between gap-2.5 px-3.5 py-2.5">
          <div class="min-w-0 flex-1">
            <div class="text-[12.5px] font-semibold text-[var(--r-ink)]">Model Utama</div>
            <div class="text-[11px] leading-snug text-[var(--r-muted)]">Dipakai pertama saat chat</div>
          </div>
          <select
            :value="settings.primary_model || 'gemini-3.5-flash-lite'"
            @change="$emit('update-setting', { primary_model: $event.target.value })"
            aria-label="Model Gemini utama"
            class="r-input r-select metric-num h-7.5 w-[184px] shrink-0 px-2 text-[11px]"
          >
            <option
              v-for="m in modelOptions"
              :key="`p-${m.id}`"
              :value="m.id"
            >
              {{ m.id }}
            </option>
          </select>
        </div>

        <!-- Fallback Model -->
        <div class="flex items-center justify-between gap-2.5 px-3.5 py-2.5">
          <div class="min-w-0 flex-1">
            <div class="text-[12.5px] font-semibold text-[var(--r-ink)]">Model Cadangan</div>
            <div class="text-[11px] leading-snug text-[var(--r-muted)]">Otomatis saat utama gagal</div>
          </div>
          <select
            :value="settings.fallback_model || 'gemini-3.1-flash-lite'"
            @change="$emit('update-setting', { fallback_model: $event.target.value })"
            aria-label="Model Gemini cadangan"
            class="r-input r-select metric-num h-7.5 w-[184px] shrink-0 px-2 text-[11px]"
          >
            <option
              v-for="m in modelOptions"
              :key="`f-${m.id}`"
              :value="m.id"
            >
              {{ m.id }}
            </option>
          </select>
        </div>

        <!-- Gemini Usage Dashboard (Live Local Token & Request Tracker) -->
        <div class="px-3.5 py-3 space-y-2.5">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5 min-w-0">
              <BarChart3 class="h-3.5 w-3.5 shrink-0 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
              <span class="text-[12.5px] font-semibold text-[var(--r-ink)]">Pemakaian Gemini</span>
            </div>
            <div class="flex items-center gap-1 shrink-0">
              <button
                type="button"
                @click="openAiStudioUsage"
                class="r-btn r-btn-secondary h-6.5 px-2 text-[11px]"
                title="Buka halaman kuota & billing resmi Google AI Studio"
              >
                <span>AI Studio</span>
                <ArrowUpRight class="h-3 w-3 text-[var(--r-muted)]" :stroke-width="1.9" aria-hidden="true" />
              </button>
              <button
                v-if="usage && usage.all_time?.requests > 0"
                type="button"
                @click="onResetUsage"
                :disabled="resettingUsage"
                class="r-btn r-btn-quiet h-6.5 px-2 text-[11px] hover:!text-[var(--r-bad)]"
                title="Reset statistik pemakaian lokal"
              >
                Reset
              </button>
            </div>
          </div>

          <div v-if="loadingUsage && !usage" class="text-[11.5px] text-[var(--r-muted)]">
            Memuat statistik pemakaian...
          </div>

          <template v-else-if="usage">
            <!-- 3-Column Hairline Usage Summary -->
            <div class="grid grid-cols-3 divide-x divide-[var(--r-line-sky)] overflow-hidden rounded-[10px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)]">
              <div class="px-2.5 py-2">
                <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">Hari Ini</div>
                <div class="metric-num mt-0.5 text-[14px] font-bold text-[var(--r-ink)] leading-tight">
                  {{ formatCompactNum(usage.today.total_tokens) }}
                </div>
                <div class="metric-num mt-0.5 text-[10px] text-[var(--r-muted)] truncate">
                  {{ usage.today.requests }} req<template v-if="usage.today.vision_requests"> · {{ usage.today.vision_requests }} img</template>
                </div>
              </div>
              <div class="px-2.5 py-2">
                <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">Input / Out</div>
                <div class="metric-num mt-0.5 text-[12.5px] font-bold text-[var(--r-ink)] leading-tight">
                  {{ formatCompactNum(usage.today.prompt_tokens) }} / {{ formatCompactNum(usage.today.output_tokens) }}
                </div>
                <div class="text-[10px] text-[var(--r-muted)] truncate">
                  Token hari ini
                </div>
              </div>
              <div class="px-2.5 py-2">
                <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">7 Hari</div>
                <div class="metric-num mt-0.5 text-[14px] font-bold text-[var(--r-accent-ink)] leading-tight">
                  {{ formatCompactNum(usage.last_7d.total_tokens) }}
                </div>
                <div class="metric-num mt-0.5 text-[10px] text-[var(--r-muted)] truncate">
                  {{ usage.last_7d.requests }} req · total {{ usage.all_time.requests }}
                </div>
              </div>
            </div>

            <!-- 7-Day Mini Trend Bars -->
            <div class="space-y-1">
              <div class="flex items-center justify-between text-[10.5px] text-[var(--r-muted)]">
                <span>Aktivitas 7 hari terakhir</span>
                <span class="metric-num">Total {{ formatCompactNum(usage.all_time.total_tokens) }} tok</span>
              </div>
              <div class="grid grid-cols-7 gap-1.5 rounded-[9px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2.5 pt-2.5 pb-1.5">
                <div
                  v-for="day in usage.daily"
                  :key="day.date"
                  class="flex flex-col items-center gap-1"
                  :title="`${day.date}: ${day.requests} req, ${day.total_tokens.toLocaleString('id-ID')} token`"
                >
                  <div class="flex h-8 w-full items-end justify-center">
                    <div
                      class="w-3 rounded-t-[3px] transition-all duration-200"
                      :class="day.is_today ? 'bg-[var(--r-accent)]' : day.total_tokens > 0 ? 'bg-[#7db4d8]' : 'bg-[var(--r-line-strong)]'"
                      :style="{ height: `${usageBarHeight(day.total_tokens)}px` }"
                    />
                  </div>
                  <span
                    class="text-[9.5px] leading-none"
                    :class="day.is_today ? 'font-bold text-[var(--r-accent-ink)]' : 'font-medium text-[var(--r-subtle)]'"
                  >
                    {{ day.label }}
                  </span>
                </div>
              </div>
            </div>

            <!-- Per-Model Breakdown (7d) -->
            <div v-if="usage.by_model?.length" class="space-y-1.5 pt-0.5">
              <div class="text-[10.5px] font-semibold text-[var(--r-muted)]">Rincian per Model (7 hari)</div>
              <div
                v-for="row in usage.by_model"
                :key="row.model"
                class="space-y-1"
              >
                <div class="flex items-center justify-between gap-2 text-[11px]">
                  <span class="metric-num truncate font-medium text-[var(--r-ink-2)]">{{ row.model }}</span>
                  <span class="metric-num shrink-0 text-[var(--r-muted)]">
                    {{ row.requests }} req · {{ formatCompactNum(row.total_tokens) }} tok
                  </span>
                </div>
                <div class="r-bar-track">
                  <div
                    class="r-bar-fill bg-[var(--r-accent)]"
                    :style="{ width: `${modelSharePct(row.total_tokens)}%` }"
                  />
                </div>
              </div>
            </div>
            <p v-else class="text-[11px] text-[var(--r-muted)]">
              Belum ada request Gemini tercatat. Kirim pesan di tab Chat untuk melacak pemakaian token otomatis.
            </p>
          </template>
        </div>
      </div>
    </section>

      <SettingsCustomizationPanels
        section="ai_extras"
        :settings="settings"
        :ai-personas="aiPersonas"
        :ai-tools-catalog="aiToolsCatalog"
        @update-setting="$emit('update-setting', $event)"
        @settings-synced="$emit('settings-synced', $event)"
      />
    </template>

    <!-- TAB: UMUM (Default: Maskot, Jendela, Shortcut, Care, Lokasi, Startup, Info) -->
    <template v-else>
    <!-- 1. Tampilan & State Maskot -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Tampilan Maskot</h3>
      <div class="r-surface r-rows overflow-hidden">
        <div class="flex items-center justify-between gap-3 px-3.5 py-2.5">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Pratinjau State</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Uji 7 warna dan efek maskot langsung di desktop
            </div>
          </div>
          <RainyMascot :state="currentState" :size="40" :interactive="false" />
        </div>

        <div class="grid grid-cols-4 gap-1.5 px-3.5 py-3">
          <button
            v-for="item in stateOptions"
            :key="item.value || 'auto'"
            type="button"
            @click="$emit('select-state', item.value)"
            class="r-btn h-7 px-2 text-[11.5px]"
            :class="activeOverride === item.value ? 'r-btn-active' : 'r-btn-secondary'"
          >
            {{ item.label }}
          </button>
        </div>
      </div>
    </section>

    <!-- 3. Jendela & Maskot (macOS Grouped Inset Rows) -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Jendela & Maskot</h3>
      <div class="r-surface r-rows overflow-hidden">
        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Tampilkan Maskot</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Matikan untuk menyembunyikan awan (Alt+Space dan Tray tetap aktif)
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Tampilkan Maskot"
            :aria-checked="Boolean(windowState.mascot_visible)"
            @click="$emit('toggle-mascot-visible', !windowState.mascot_visible)"
            class="r-switch shrink-0"
            :class="{ 'is-on': windowState.mascot_visible }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Always on Top</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Maskot tetap berada di atas jendela aplikasi lain
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Always on Top"
            :aria-checked="Boolean(settings.always_on_top)"
            @click="$emit('update-setting', { always_on_top: !settings.always_on_top })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.always_on_top }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Pin Panel</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Panel tetap terbuka saat klik di luar jendela
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Pin Panel"
            :aria-checked="Boolean(settings.panel_pinned)"
            @click="$emit('update-setting', { panel_pinned: !settings.panel_pinned })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.panel_pinned }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Mulai saat Windows Login</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Jalankan otomatis di System Tray tanpa jendela terminal
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Mulai saat Windows Login"
            :aria-checked="Boolean(settings.auto_start)"
            @click="$emit('update-setting', { auto_start: !settings.auto_start })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.auto_start }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <div class="flex items-center justify-between gap-2 px-3.5 py-2.5">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Dock Pinggir Layar</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Bisa juga dengan menyeret maskot ke tepi kiri/kanan
            </div>
          </div>
          <div class="r-segment shrink-0 text-[11px]">
            <button
              v-for="opt in dockOptions"
              :key="opt.value || 'free'"
              type="button"
              @click="$emit('dock-mascot', opt.value)"
              class="r-segment-item px-2 py-0.5"
              :class="{ 'is-active': activeDockEdge === opt.value }"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <div class="flex items-center justify-between gap-2 px-3.5 py-2.5">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Posisi Maskot</div>
            <div class="metric-num text-[11px] text-[var(--r-muted)] truncate">
              {{ mascotPositionLabel }}
            </div>
          </div>
          <button
            type="button"
            @click="$emit('reset-mascot')"
            class="r-btn r-btn-secondary h-7 shrink-0 px-2.5 text-[11.5px]"
          >
            <RotateCcw class="h-3 w-3 text-[var(--r-muted)]" :stroke-width="1.8" />
            <span>Reset</span>
          </button>
        </div>

        <!-- Global Hotkey Selector & Custom Recorder -->
        <div class="px-3.5 py-2.5 space-y-2.5">
          <div class="flex items-start justify-between gap-2.5">
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="text-[12.5px] font-medium text-[var(--r-ink)]">Shortcut Global</span>
                <span
                  v-if="hotkeyStatus?.main?.conflict"
                  class="rounded-[5px] bg-[var(--r-warn-bg)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-warn)]"
                >
                  Bentrok
                </span>
                <span
                  v-else-if="hotkeyStatus?.main?.active"
                  class="rounded-[5px] bg-[var(--r-ok-bg)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-ok)]"
                >
                  Aktif
                </span>
                <span
                  v-if="isCustomHotkeyActive"
                  class="rounded-[5px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10px] font-semibold text-[var(--r-accent-ink)]"
                >
                  Custom
                </span>
              </div>
              <div class="text-[11px] leading-snug text-[var(--r-muted)]">
                Buka/tutup panel Rainy dari aplikasi mana saja
              </div>
            </div>

            <!-- Active Keycaps Display -->
            <div
              class="flex shrink-0 items-center gap-0.5 pt-0.5"
              :aria-label="`Shortcut aktif: ${activeHotkeyLabel}`"
            >
              <template v-for="(k, idx) in activeHotkeyKeys" :key="`${k}-${idx}`">
                <span v-if="idx > 0" class="px-0.5 text-[10px] text-[var(--r-subtle)]">+</span>
                <kbd
                  class="metric-num rounded-[5px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] px-1.5 py-0.5 text-[10.5px] font-semibold text-[var(--r-ink)] shadow-[0_1px_0_rgba(12,74,110,0.08)]"
                >
                  {{ k }}
                </kbd>
              </template>
            </div>
          </div>

          <!-- Preset Chips + Custom Recorder Toggle -->
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              v-for="hk in resolvedHotkeyPresets"
              :key="hk.id"
              type="button"
              :disabled="savingHotkey"
              @click="applyHotkeySelection(hk.id)"
              :aria-pressed="!recordingHotkey && activeHotkeyId === hk.id"
              class="r-btn metric-num h-7 px-2 text-[11px]"
              :class="!recordingHotkey && activeHotkeyId === hk.id ? 'r-btn-active' : 'r-btn-secondary'"
            >
              {{ hk.label }}
            </button>

            <button
              type="button"
              :disabled="savingHotkey"
              @click="recordingHotkey ? stopRecordingHotkey() : startRecordingHotkey()"
              :aria-pressed="recordingHotkey"
              class="r-btn h-7 px-2.5 text-[11px]"
              :class="recordingHotkey ? 'r-btn-primary' : 'r-btn-secondary'"
            >
              <Keyboard class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
              <span>{{ recordingHotkey ? 'Batal Rekam' : isCustomHotkeyActive ? 'Ubah Custom' : 'Rekam Custom' }}</span>
            </button>
          </div>

          <!-- Live Shortcut Recorder Box -->
          <div
            v-if="recordingHotkey"
            role="status"
            aria-live="polite"
            class="flex items-center justify-between gap-2 rounded-[8px] border border-[var(--r-accent)] bg-[var(--r-accent-tint)] px-2.5 py-2"
          >
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-1 text-[11.5px] font-semibold text-[var(--r-accent-ink)]">
                <template v-if="recordingPreviewKeys.length">
                  <template v-for="(k, idx) in recordingPreviewKeys" :key="`rec-${k}-${idx}`">
                    <span v-if="idx > 0" class="text-[10px] text-[var(--r-muted)]">+</span>
                    <kbd class="metric-num rounded-[4px] border border-[var(--r-accent-border)] bg-white px-1.5 py-0.5 text-[10.5px] font-semibold text-[var(--r-ink)]">
                      {{ k }}
                    </kbd>
                  </template>
                  <span class="text-[11px] font-medium text-[var(--r-muted)]">+ tombol utama...</span>
                </template>
                <span v-else>Tekan kombinasi shortcut sekarang...</span>
              </div>
              <div class="mt-0.5 text-[10.5px] text-[var(--r-muted)]">
                Wajib pakai Ctrl, Alt, atau Win + 1 tombol (mis. Ctrl + Alt + R). Tekan Esc untuk batal.
              </div>
            </div>
          </div>

          <!-- Inline Validation / Save Feedback -->
          <p
            v-if="hotkeyFeedback"
            :role="hotkeyFeedbackKind === 'error' ? 'alert' : 'status'"
            class="rounded-[7px] px-2.5 py-1.5 text-[11px] leading-snug"
            :class="
              hotkeyFeedbackKind === 'error'
                ? 'border border-[rgba(185,74,57,0.28)] bg-[var(--r-bad-bg)] text-[var(--r-bad)]'
                : 'border border-[rgba(22,101,52,0.22)] bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
            "
          >
            {{ hotkeyFeedback }}
          </p>

          <p
            v-if="hotkeyStatus?.main?.conflict && hotkeyStatus?.main?.error"
            role="status"
            class="rounded-[7px] border border-[rgba(180,83,9,0.25)] bg-[var(--r-warn-bg)] px-2.5 py-1.5 text-[11px] leading-snug text-[var(--r-warn)]"
          >
            {{ hotkeyStatus.main.error }}
          </p>
        </div>
      </div>
    </section>

    <!-- 3B. Pendamping, Micro-Care & Lirik Melayang (Phase 6B & 6C) -->
    <section class="space-y-1.5">
      <h3 class="r-section-label px-1">Pendamping & Micro-Care</h3>
      <div class="r-surface r-rows overflow-hidden">
        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Lirik Melayang (Mini-Lyrics)</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Tampilkan 1 baris lirik karaoke di samping maskot saat panel ditutup
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Lirik Melayang Mini-Lyrics"
            :aria-checked="Boolean(settings.floating_lyrics_enabled)"
            @click="$emit('update-setting', { floating_lyrics_enabled: !settings.floating_lyrics_enabled })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.floating_lyrics_enabled }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Pengingat Sholat Halus</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Bubble singkat 10 menit sebelum dan saat waktu sholat tiba
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Pengingat Sholat Halus"
            :aria-checked="settings.care_prayer_enabled !== false"
            @click="$emit('update-setting', { care_prayer_enabled: settings.care_prayer_enabled === false })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.care_prayer_enabled !== false }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Peringatan Hardware Cerdas</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Ingatkan jika baterai &lt;= 15% atau RAM &gt;= 92% selama &gt; 1 menit
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Peringatan Hardware Cerdas"
            :aria-checked="settings.care_hardware_enabled !== false"
            @click="$emit('update-setting', { care_hardware_enabled: settings.care_hardware_enabled === false })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.care_hardware_enabled !== false }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <label class="flex items-center justify-between gap-3 px-3.5 py-2.5 cursor-pointer">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Auto-Diam saat Game / Fullscreen</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Tunda bubble pengingat dan lirik saat aplikasi layar penuh aktif
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-label="Auto-Diam saat Game atau Fullscreen"
            :aria-checked="settings.care_fullscreen_quiet !== false"
            @click="$emit('update-setting', { care_fullscreen_quiet: settings.care_fullscreen_quiet === false })"
            class="r-switch shrink-0"
            :class="{ 'is-on': settings.care_fullscreen_quiet !== false }"
          >
            <span class="r-switch-thumb" />
          </button>
        </label>

        <div class="flex items-center justify-between gap-2 px-3.5 py-2.5">
          <div class="min-w-0">
            <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Istirahat Mata 20-20-20</div>
            <div class="text-[11.5px] text-[var(--r-muted)]">
              Pengingat istirahat mata dan minum air (opsional)
            </div>
          </div>
          <div class="r-segment shrink-0 text-[11px]">
            <button
              v-for="opt in eyeBreakOptions"
              :key="opt.value"
              type="button"
              @click="$emit('update-setting', { care_eye_break_minutes: opt.value })"
              class="r-segment-item metric-num px-2 py-0.5"
              :class="{ 'is-active': Number(settings.care_eye_break_minutes || 0) === opt.value }"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 4. Lokasi & Umum -->
    <section id="settings-location-section" ref="locationSectionRef" class="space-y-1.5">
      <h3 class="r-section-label px-1">Lokasi & Umum</h3>
      <div class="r-surface r-rows overflow-hidden">
        <div class="px-3.5 py-2.5 space-y-2">
          <div class="flex items-center justify-between gap-2">
            <div>
              <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Kota Cuaca & Jadwal Sholat</div>
              <div class="text-[11px] text-[var(--r-muted)]">Ketik manual atau deteksi otomatis lewat jaringan</div>
            </div>
            <button
              type="button"
              @click="autoDetectCity"
              :disabled="detectingCity"
              class="r-btn r-btn-secondary h-7 shrink-0 px-2.5 text-[11px]"
              title="Deteksi nama kota otomatis berdasarkan koneksi internet"
            >
              <LocateFixed class="h-3 w-3 text-[var(--r-accent)]" :stroke-width="1.9" aria-hidden="true" />
              <span>{{ detectingCity ? 'Mencari...' : 'Deteksi' }}</span>
            </button>
          </div>

          <form class="flex items-center gap-2" @submit.prevent="saveCity">
            <input
              ref="cityInputRef"
              v-model="cityDraft"
              type="text"
              placeholder="Nama kota (contoh: Jakarta, Bandung)"
              aria-label="Nama kota untuk cuaca dan jadwal sholat"
              class="r-input h-8 w-full px-2.5 text-[12.5px]"
            />
            <button
              type="submit"
              :disabled="!cityDraft.trim()"
              class="r-btn r-btn-primary h-8 shrink-0 px-3.5 text-[12px]"
            >
              Simpan
            </button>
          </form>
          <p
            v-if="cityFeedback"
            class="text-[11px]"
            :class="cityFeedbackError ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'"
          >
            {{ cityFeedback }}
          </p>
        </div>

        <div class="px-3.5 py-2.5 space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="text-[12.5px] font-medium text-[var(--r-ink)]">Shortcut Windows</div>
              <div class="text-[11.5px] text-[var(--r-muted)]">
                Buat pintasan peluncur cepat tanpa terminal
              </div>
            </div>
            <div class="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                @click="makeShortcut('desktop')"
                :disabled="creatingShortcut"
                class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
              >
                Desktop
              </button>
              <button
                type="button"
                @click="makeShortcut('start_menu')"
                :disabled="creatingShortcut"
                class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
              >
                Start Menu
              </button>
            </div>
          </div>
          <p
            v-if="shortcutMsg"
            class="text-[11px]"
            :class="shortcutErr ? 'text-[var(--r-bad)]' : 'text-[var(--r-ok)]'"
          >
            {{ shortcutMsg }}
          </p>
        </div>

        <div class="flex items-center justify-between gap-2 px-3.5 py-2 text-[12px]">
          <span class="text-[var(--r-muted)]">Data & Log Lokal</span>
          <button
            type="button"
            @click="openLogs"
            class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
          >
            <FolderOpen class="h-3 w-3 text-[var(--r-muted)]" :stroke-width="1.8" />
            <span>Buka Folder Log</span>
          </button>
        </div>

        <div class="flex items-center justify-between px-3.5 py-2 text-[12px]">
          <span class="text-[var(--r-muted)]">Backend Lokal</span>
          <span class="metric-num font-medium text-[var(--r-ink)]">127.0.0.1:8765</span>
        </div>

        <div class="flex items-center justify-between gap-2 px-3.5 py-2 text-[12px]">
          <span class="text-[var(--r-muted)]">Shortcut & Panduan</span>
          <div class="flex items-center gap-1.5 shrink-0">
            <kbd class="r-kbd">{{ activeHotkeyCompact }}</kbd>
            <kbd class="r-kbd">Ctrl+K</kbd>
            <button
              type="button"
              @click="$emit('open-shortcuts')"
              class="r-btn r-btn-active h-6.5 px-2 text-[11px]"
            >
              <Keyboard class="h-3 w-3" :stroke-width="1.9" aria-hidden="true" />
              <span>Panduan</span>
            </button>
          </div>
        </div>

        <div class="flex items-center justify-between px-3.5 py-2 text-[12px]">
          <span class="text-[var(--r-muted)]">Versi & Memori</span>
          <span class="metric-num font-medium text-[var(--r-ink)]">
            Rainy v{{ appVersion }}<template v-if="rainyRssMb > 0"> · {{ rainyRssMb }} MB</template>
          </span>
        </div>
      </div>
    </section>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowUpRight, BarChart3, FolderOpen, Keyboard, LocateFixed, RotateCcw } from 'lucide-vue-next'
import RainyMascot from './RainyMascot.vue'
import SettingsCustomizationPanels from './SettingsCustomizationPanels.vue'
import { useRainyApi } from '../composables/useRainyApi'

const props = defineProps({
  settings: {
    type: Object,
    default: () => ({}),
  },
  windowState: {
    type: Object,
    default: () => ({ mascot_visible: true, dock_edge: '' }),
  },
  currentState: {
    type: String,
    default: 'normal',
  },
  activeOverride: {
    type: String,
    default: '',
  },
  hasGeminiApiKey: {
    type: Boolean,
    default: false,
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
  apiKeyStatus: {
    type: Object,
    default: () => ({ status: 'empty', label: 'Belum Diisi', detail: '' }),
  },
  keySource: {
    type: String,
    default: 'none',
  },
  recommendedModels: {
    type: Array,
    default: () => [],
  },
  hotkeyPresets: {
    type: Array,
    default: () => [],
  },
  hotkeyStatus: {
    type: Object,
    default: () => ({ main: { label: 'Alt + Space', active: false, conflict: false, error: '' } }),
  },
  focusSection: {
    type: String,
    default: '',
  },
  appVersion: {
    type: String,
    default: '0.1-beta',
  },
  rainyRssMb: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits([
  'select-state',
  'update-setting',
  'settings-synced',
  'reset-mascot',
  'toggle-mascot-visible',
  'dock-mascot',
  'api-key-updated',
  'openai-key-updated',
  'open-shortcuts',
])

const settingsTabs = [
  { id: 'umum', label: 'Umum' },
  { id: 'appearance', label: 'Tampilan' },
  { id: 'content', label: 'Konten' },
  { id: 'ai', label: 'AI & Macro' },
]
const activeSettingsTab = ref('umum')

const api = useRainyApi()
const aiSectionRef = ref(null)
const locationSectionRef = ref(null)
const apiKeyInputRef = ref(null)
const cityInputRef = ref(null)

const usage = ref(null)
const loadingUsage = ref(false)
const resettingUsage = ref(false)

async function loadUsage() {
  loadingUsage.value = true
  try {
    const res = await api.getGeminiUsage()
    if (res && res.today) {
      usage.value = res
    }
  } catch {
    // Keep resilient
  } finally {
    loadingUsage.value = false
  }
}

async function onResetUsage() {
  if (resettingUsage.value) return
  resettingUsage.value = true
  try {
    const res = await api.resetGeminiUsage()
    if (res?.usage) {
      usage.value = res.usage
    } else {
      await loadUsage()
    }
  } catch {
    // Ignore errors
  } finally {
    resettingUsage.value = false
  }
}

async function openAiStudioUsage() {
  const url = 'https://aistudio.google.com/usage'
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

function formatCompactNum(n) {
  const num = Number(n) || 0
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)} jt`
  if (num >= 1000) return `${(num / 1000).toFixed(1)} rb`
  return String(num)
}

function usageBarHeight(tokens) {
  const list = usage.value?.daily || []
  const maxVal = Math.max(1, ...list.map((d) => Number(d.total_tokens) || 0))
  const t = Number(tokens) || 0
  if (t <= 0) return 3
  return Math.max(6, Math.round((t / maxVal) * 30))
}

function modelSharePct(tokens) {
  const total = Math.max(1, Number(usage.value?.last_7d?.total_tokens || 1))
  return Math.max(6, Math.min(100, Math.round(((Number(tokens) || 0) / total) * 100)))
}

function scrollToRequestedSection() {
  if (!props.focusSection) return
  if (props.focusSection === 'ai' || props.focusSection === 'usage') {
    activeSettingsTab.value = 'ai'
  } else if (props.focusSection === 'appearance') {
    activeSettingsTab.value = 'appearance'
  } else if (props.focusSection === 'content') {
    activeSettingsTab.value = 'content'
  } else if (props.focusSection === 'location') {
    activeSettingsTab.value = 'umum'
  }
  nextTick(() => {
    if (props.focusSection === 'ai') {
      aiSectionRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      apiKeyInputRef.value?.focus()
    } else if (props.focusSection === 'location') {
      locationSectionRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      cityInputRef.value?.focus()
    }
  })
}

watch(
  () => props.focusSection,
  () => scrollToRequestedSection(),
)

onMounted(() => {
  loadUsage()
  scrollToRequestedSection()
})

const DEFAULT_MODELS = [
  { id: 'gemini-3.5-flash-lite', label: 'gemini-3.5-flash-lite' },
  { id: 'gemini-3.1-flash-lite', label: 'gemini-3.1-flash-lite' },
  { id: 'gemini-3.8-flash', label: 'gemini-3.8-flash' },
  { id: 'gemini-4-hydrogen', label: 'gemini-4-hydrogen' },
  { id: 'gemini-3.7-flash', label: 'gemini-3.7-flash' },
  { id: 'gemini-3.6-flash', label: 'gemini-3.6-flash' },
  { id: 'gemini-3.5-flash', label: 'gemini-3.5-flash' },
]

const modelOptions = computed(() => {
  const base = props.recommendedModels?.length ? [...props.recommendedModels] : [...DEFAULT_MODELS]
  const extras = [props.settings?.primary_model, props.settings?.fallback_model].filter(Boolean)
  for (const id of extras) {
    if (!base.some((m) => m.id === id)) {
      base.unshift({ id, label: id })
    }
  }
  return base
})

const DEFAULT_HOTKEY_PRESETS = [
  { id: 'alt+space', label: 'Alt + Space', keys: ['Alt', 'Space'] },
  { id: 'ctrl+shift+space', label: 'Ctrl + Shift + Space', keys: ['Ctrl', 'Shift', 'Space'] },
  { id: 'alt+q', label: 'Alt + Q', keys: ['Alt', 'Q'] },
]

const resolvedHotkeyPresets = computed(() =>
  props.hotkeyPresets?.length ? props.hotkeyPresets : DEFAULT_HOTKEY_PRESETS,
)

const activeHotkeyId = computed(() =>
  String(props.hotkeyStatus?.main?.preset || props.settings?.global_hotkey || 'alt+space')
    .trim()
    .toLowerCase(),
)

const activeHotkeyLabel = computed(() => props.hotkeyStatus?.main?.label || 'Alt + Space')

const activeHotkeyKeys = computed(() => {
  const keys = props.hotkeyStatus?.main?.keys
  if (Array.isArray(keys) && keys.length) return keys
  return activeHotkeyLabel.value.split('+').map((k) => k.trim()).filter(Boolean)
})

const isCustomHotkeyActive = computed(() => {
  if (typeof props.hotkeyStatus?.main?.is_custom === 'boolean') {
    return props.hotkeyStatus.main.is_custom
  }
  return !resolvedHotkeyPresets.value.some((p) => p.id === activeHotkeyId.value)
})

const activeHotkeyCompact = computed(() => {
  const raw = props.hotkeyStatus?.main?.label || 'Alt + Space'
  return raw.replace(/\s*\+\s*/g, '+')
})

// Custom Global Shortcut Recorder
const recordingHotkey = ref(false)
const recordingPreviewKeys = ref([])
const savingHotkey = ref(false)
const hotkeyFeedback = ref('')
const hotkeyFeedbackKind = ref('ok') // 'ok' | 'error'
let hotkeyFeedbackTimer = null

const CODE_TO_HOTKEY_KEY = {
  Space: 'space',
  Tab: 'tab',
  Enter: 'enter',
  Backspace: 'backspace',
  Backquote: 'backquote',
  Minus: 'minus',
  Equal: 'equal',
  BracketLeft: 'bracketleft',
  BracketRight: 'bracketright',
  Semicolon: 'semicolon',
  Quote: 'quote',
  Comma: 'comma',
  Period: 'period',
  Slash: 'slash',
  Backslash: 'backslash',
  ArrowUp: 'up',
  ArrowDown: 'down',
  ArrowLeft: 'left',
  ArrowRight: 'right',
  Home: 'home',
  End: 'end',
  PageUp: 'pageup',
  PageDown: 'pagedown',
  Insert: 'insert',
  Delete: 'delete',
}

const PURE_MODIFIER_CODES = new Set([
  'ControlLeft',
  'ControlRight',
  'AltLeft',
  'AltRight',
  'ShiftLeft',
  'ShiftRight',
  'MetaLeft',
  'MetaRight',
])

function extractMainKeyId(e) {
  const code = e.code || ''
  if (/^Key[A-Z]$/.test(code)) return code.slice(3).toLowerCase()
  if (/^Digit[0-9]$/.test(code)) return code.slice(5)
  if (/^F([1-9]|1[0-2])$/.test(code)) return code.toLowerCase()
  if (CODE_TO_HOTKEY_KEY[code]) return CODE_TO_HOTKEY_KEY[code]
  return ''
}

function getHeldModifierLabels(e) {
  const labels = []
  if (e.ctrlKey) labels.push('Ctrl')
  if (e.altKey) labels.push('Alt')
  if (e.shiftKey) labels.push('Shift')
  if (e.metaKey) labels.push('Win')
  return labels
}

function showHotkeyFeedback(message, kind = 'ok', autoClearMs = 4000) {
  if (hotkeyFeedbackTimer) {
    window.clearTimeout(hotkeyFeedbackTimer)
    hotkeyFeedbackTimer = null
  }
  hotkeyFeedback.value = message
  hotkeyFeedbackKind.value = kind
  if (autoClearMs > 0) {
    hotkeyFeedbackTimer = window.setTimeout(() => {
      hotkeyFeedback.value = ''
      hotkeyFeedbackTimer = null
    }, autoClearMs)
  }
}

async function applyHotkeySelection(comboId) {
  if (savingHotkey.value) return
  stopRecordingHotkey()
  savingHotkey.value = true
  hotkeyFeedback.value = ''
  try {
    const res = await api.updateSettings({ global_hotkey: comboId })
    emit('settings-synced', res)
    const main = res?.hotkey_status?.main
    if (main?.conflict) {
      hotkeyFeedback.value = ''
    } else if (main?.label) {
      showHotkeyFeedback(`Shortcut global aktif: ${main.label}`, 'ok', 3500)
    }
  } catch (err) {
    const msg =
      err?.message && !/^HTTP \d+$/.test(err.message)
        ? err.message
        : 'Kombinasi shortcut tidak valid atau ditolak sistem.'
    showHotkeyFeedback(msg, 'error', 6000)
  } finally {
    savingHotkey.value = false
  }
}

function onRecordKeyDown(e) {
  if (!recordingHotkey.value) return
  e.preventDefault()
  e.stopPropagation()
  if (typeof e.stopImmediatePropagation === 'function') {
    e.stopImmediatePropagation()
  }

  if (e.key === 'Escape' && !e.ctrlKey && !e.altKey && !e.shiftKey && !e.metaKey) {
    stopRecordingHotkey()
    return
  }

  const heldLabels = getHeldModifierLabels(e)
  recordingPreviewKeys.value = heldLabels

  if (PURE_MODIFIER_CODES.has(e.code)) {
    return
  }

  const mainKey = extractMainKeyId(e)
  if (!mainKey) {
    showHotkeyFeedback(
      'Tombol tersebut belum didukung. Gunakan huruf A-Z, angka 0-9, Space, atau F1-F12.',
      'error',
      4500,
    )
    return
  }

  const mods = []
  if (e.ctrlKey) mods.push('ctrl')
  if (e.altKey) mods.push('alt')
  if (e.shiftKey) mods.push('shift')
  if (e.metaKey) mods.push('win')

  if (!mods.some((m) => m === 'ctrl' || m === 'alt' || m === 'win')) {
    showHotkeyFeedback(
      'Sertakan minimal Ctrl, Alt, atau Win agar tidak bentrok saat mengetik normal.',
      'error',
      4500,
    )
    return
  }

  const comboId = [...mods, mainKey].join('+')
  applyHotkeySelection(comboId)
}

function onRecordKeyUp(e) {
  if (!recordingHotkey.value) return
  recordingPreviewKeys.value = getHeldModifierLabels(e)
}

function startRecordingHotkey() {
  if (recordingHotkey.value) return
  hotkeyFeedback.value = ''
  recordingPreviewKeys.value = []
  recordingHotkey.value = true
  window.__rainyRecordingHotkey = true
  window.addEventListener('keydown', onRecordKeyDown, true)
  window.addEventListener('keyup', onRecordKeyUp, true)
  window.addEventListener('blur', stopRecordingHotkey)
}

function stopRecordingHotkey() {
  if (!recordingHotkey.value) return
  recordingHotkey.value = false
  window.__rainyRecordingHotkey = false
  recordingPreviewKeys.value = []
  window.removeEventListener('keydown', onRecordKeyDown, true)
  window.removeEventListener('keyup', onRecordKeyUp, true)
  window.removeEventListener('blur', stopRecordingHotkey)
}

onBeforeUnmount(() => {
  stopRecordingHotkey()
  if (hotkeyFeedbackTimer) {
    window.clearTimeout(hotkeyFeedbackTimer)
    hotkeyFeedbackTimer = null
  }
})

const apiKeyDraft = ref('')
const savingKey = ref(false)
const confirmDeleteKey = ref(false)
const keyFeedback = ref('')
const keyFeedbackKind = ref('ok') // 'ok' | 'error' | 'warn'
const canSaveOffline = ref(false)
const localValidationStatus = ref('') // '' | 'valid' | 'invalid' | 'offline' | 'empty'

const effectiveKeyStatus = computed(() => {
  if (localValidationStatus.value) return localValidationStatus.value
  if (props.apiKeyStatus?.status) return props.apiKeyStatus.status
  return props.hasGeminiApiKey ? 'valid' : 'empty'
})

const keyStatusBadgeLabel = computed(() => {
  const st = effectiveKeyStatus.value
  if (st === 'valid') return 'Aktif'
  if (st === 'invalid') return 'Tidak Valid'
  if (st === 'offline') return 'Offline'
  return 'Belum Diisi'
})

const keyStatusBadgeClass = computed(() => {
  const st = effectiveKeyStatus.value
  if (st === 'valid') return 'bg-[var(--r-ok-bg)] text-[var(--r-ok)]'
  if (st === 'invalid') return 'bg-[var(--r-bad-bg)] text-[var(--r-bad)]'
  if (st === 'offline') return 'bg-[var(--r-warn-bg)] text-[var(--r-warn)]'
  return 'bg-[var(--r-surface-active)] text-[var(--r-muted)]'
})

const keyFeedbackClass = computed(() => {
  if (keyFeedbackKind.value === 'error') return 'text-[var(--r-bad)]'
  if (keyFeedbackKind.value === 'warn') return 'text-[var(--r-warn)]'
  return 'text-[var(--r-ok)]'
})

const keyStorageHint = computed(() => {
  if (props.keySource === 'dev_env') {
    return 'Aktif dari fallback .env (mode dev). Simpan key baru untuk mengenkripsi via Windows DPAPI.'
  }
  return 'Disimpan terenkripsi di penyimpanan aman Windows (%APPDATA%\\Rainy) dan tidak pernah diekspos ke frontend.'
})

const creatingShortcut = ref(false)
const shortcutMsg = ref('')
const shortcutErr = ref(false)

async function makeShortcut(location) {
  if (creatingShortcut.value) return
  creatingShortcut.value = true
  shortcutMsg.value = ''
  shortcutErr.value = false
  try {
    await api.createShortcut(location)
    shortcutMsg.value =
      location === 'desktop'
        ? 'Shortcut Rainy berhasil dibuat di Desktop.'
        : 'Shortcut Rainy berhasil ditambahkan ke Start Menu.'
  } catch (err) {
    shortcutErr.value = true
    shortcutMsg.value = err?.message || 'Gagal membuat shortcut.'
  } finally {
    creatingShortcut.value = false
  }
}

async function openLogs() {
  try {
    await api.openLogsFolder()
  } catch {
    // Ignore
  }
}

async function submitApiKey(allowOffline = false) {
  const clean = apiKeyDraft.value.trim()
  if (!clean || savingKey.value) return
  savingKey.value = true
  confirmDeleteKey.value = false
  keyFeedback.value = ''
  canSaveOffline.value = false
  try {
    const res = await api.saveGeminiApiKey(clean, allowOffline)
    if (res?.saved) {
      apiKeyDraft.value = ''
      localValidationStatus.value = res.status || 'valid'
      keyFeedbackKind.value = res.status === 'offline' ? 'warn' : 'ok'
      keyFeedback.value = res.detail || 'API Key berhasil diverifikasi dan disimpan aman.'
      emit('api-key-updated', {
        configured: Boolean(res.has_gemini_api_key),
        status: res.api_key_status,
        keySource: res.key_source,
      })
    } else if (res?.status === 'offline') {
      localValidationStatus.value = 'offline'
      keyFeedbackKind.value = 'warn'
      canSaveOffline.value = Boolean(res.can_save_offline)
      keyFeedback.value = res.detail || 'Offline / tidak dapat diverifikasi.'
    } else {
      localValidationStatus.value = props.hasGeminiApiKey ? 'valid' : 'invalid'
      keyFeedbackKind.value = 'error'
      keyFeedback.value = res?.detail || 'API Key tidak valid. Key lama tetap aman.'
    }
  } catch (err) {
    keyFeedbackKind.value = 'error'
    keyFeedback.value = err?.message || 'Gagal memverifikasi API Key.'
  } finally {
    savingKey.value = false
  }
}

async function removeApiKey() {
  if (savingKey.value) return
  savingKey.value = true
  confirmDeleteKey.value = false
  keyFeedback.value = ''
  canSaveOffline.value = false
  try {
    const res = await api.deleteGeminiApiKey()
    localValidationStatus.value = 'empty'
    keyFeedbackKind.value = 'ok'
    keyFeedback.value = 'API Key berhasil dihapus dari penyimpanan aman dan memori.'
    emit('api-key-updated', {
      configured: false,
      status: res?.api_key_status || { status: 'empty', label: 'Belum Diisi', detail: '' },
      keySource: 'none',
    })
  } catch (err) {
    keyFeedbackKind.value = 'error'
    keyFeedback.value = err?.message || 'Gagal menghapus API Key.'
  } finally {
    savingKey.value = false
  }
}

const activeDockEdge = computed(
  () => props.windowState?.dock_edge ?? props.settings?.mascot_dock_edge ?? '',
)

const mascotPositionLabel = computed(() => {
  if (!props.windowState?.mascot_visible) {
    return 'Tersembunyi'
  }
  if (activeDockEdge.value === 'right') {
    return 'Dock di tepi kanan'
  }
  if (activeDockEdge.value === 'left') {
    return 'Dock di tepi kiri'
  }
  if (props.settings?.mascot_x !== null && props.settings?.mascot_y !== null) {
    return `x=${props.settings.mascot_x}, y=${props.settings.mascot_y}`
  }
  return 'Default kanan bawah'
})

const dockOptions = [
  { label: 'Bebas', value: '' },
  { label: 'Kiri', value: 'left' },
  { label: 'Kanan', value: 'right' },
]

const eyeBreakOptions = [
  { label: 'Mati', value: 0 },
  { label: '45m', value: 45 },
  { label: '60m', value: 60 },
]

const cityDraft = ref(props.settings?.city || 'Jakarta')
const cityFeedback = ref('')
const cityFeedbackError = ref(false)
const detectingCity = ref(false)

watch(
  () => props.settings?.city,
  (val) => {
    if (val) cityDraft.value = val
  },
)

function saveCity() {
  const clean = cityDraft.value.trim()
  if (!clean) return
  cityFeedbackError.value = false
  emit('update-setting', { city: clean })
  cityFeedback.value = `Lokasi diperbarui ke ${clean}. Cuaca dan jadwal sholat dimuat ulang.`
  window.setTimeout(() => {
    cityFeedback.value = ''
  }, 3500)
}

async function autoDetectCity() {
  if (detectingCity.value) return
  detectingCity.value = true
  cityFeedback.value = ''
  cityFeedbackError.value = false
  try {
    const res = await api.detectLocation(true)
    if (res?.ok && res.city) {
      cityDraft.value = res.city
      emit('update-setting', { city: res.city })
      cityFeedback.value = `Lokasi terdeteksi otomatis: ${res.city}.`
    } else {
      cityFeedbackError.value = true
      cityFeedback.value = res?.error || 'Gagal mendeteksi lokasi otomatis.'
    }
  } catch {
    cityFeedbackError.value = true
    cityFeedback.value = 'Tidak dapat mendeteksi kota saat offline.'
  } finally {
    detectingCity.value = false
  }
}

const stateOptions = [
  { label: 'Auto', value: '' },
  { label: 'Normal', value: 'normal' },
  { label: 'Rain', value: 'rain' },
  { label: 'Hot', value: 'hot' },
  { label: 'Low Batt', value: 'low-battery' },
  { label: 'Charging', value: 'charging' },
  { label: 'Prayer', value: 'prayer' },
  { label: 'Thinking', value: 'thinking' },
]
</script>
