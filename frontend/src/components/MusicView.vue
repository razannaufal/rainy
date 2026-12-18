<template>
  <div class="flex h-full min-h-0 flex-col px-3.5 pt-2.5 pb-3 gap-2.5">
    <!-- ==================================================================
         ARTIST PROFILE VIEW (Opened whenever user clicks an Artist name)
         ================================================================== -->
    <template v-if="player.artistProfile.value">
      <div class="flex shrink-0 items-center justify-between gap-2">
        <button
          type="button"
          @click="player.closeArtist()"
          class="r-btn r-btn-quiet h-7 px-2 -ml-2 text-[12px] text-[var(--r-ink)]"
        >
          <ArrowLeft class="h-3.5 w-3.5" :stroke-width="1.8" />
          <span>Kembali</span>
        </button>
        <span class="text-[11.5px] font-medium text-[var(--r-muted)]">Artis Lagu</span>
      </div>

      <div class="rainy-scroll flex-1 min-h-0 overflow-y-auto space-y-2.5 pr-0.5">
        <!-- Artist Hero Surface -->
        <section class="r-surface p-3.5">
          <div class="flex items-center gap-3">
            <div class="relative h-14 w-14 shrink-0 overflow-hidden rounded-[10px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] flex items-center justify-center">
              <img
                v-if="player.artistProfile.value.artwork_url"
                :src="player.artistProfile.value.artwork_url"
                :alt="player.artistProfile.value.name"
                class="h-full w-full object-cover"
              />
              <Mic2 v-else class="h-6 w-6 text-[var(--r-subtle)]" :stroke-width="1.6" />
            </div>

            <div class="min-w-0 flex-1">
              <h3 class="truncate text-[15px] font-semibold tracking-[-0.02em] text-[var(--r-ink)]">
                {{ player.artistProfile.value.name }}
              </h3>
              <div class="mt-1 flex flex-wrap items-center gap-1.5 text-[11.5px] text-[var(--r-muted)]">
                <span
                  v-if="player.artistProfile.value.genre"
                  class="rounded-[5px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10.5px] font-medium text-[var(--r-accent-ink)]"
                >
                  {{ player.artistProfile.value.genre }}
                </span>
                <span v-if="player.artistProfile.value.tracks?.length" class="metric-num">
                  {{ player.artistProfile.value.tracks.length }} lagu populer
                </span>
              </div>
            </div>

            <button
              v-if="player.artistProfile.value.artist_url"
              type="button"
              @click="openExternal(player.artistProfile.value.artist_url)"
              class="r-icon-btn shrink-0"
              aria-label="Buka halaman artis di browser"
              title="Buka halaman artis di browser"
            >
              <ExternalLink class="h-3.5 w-3.5" :stroke-width="1.75" aria-hidden="true" />
            </button>
          </div>

          <!-- Albums Strip -->
          <div
            v-if="player.artistProfile.value.albums?.length"
            class="mt-3 border-t border-[var(--r-line)] pt-2.5"
          >
            <div class="mb-1.5 text-[11px] font-medium text-[var(--r-muted)]">Album & Rilisan</div>
            <div class="flex gap-2 overflow-x-auto pb-1 rainy-scroll">
              <div
                v-for="alb in player.artistProfile.value.albums"
                :key="alb.name"
                class="flex shrink-0 items-center gap-2 rounded-[8px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2 py-1.5 max-w-[175px]"
              >
                <img
                  v-if="alb.artwork_url"
                  :src="alb.artwork_url"
                  :alt="alb.name"
                  class="h-7 w-7 shrink-0 rounded-[5px] object-cover"
                />
                <div class="min-w-0">
                  <div class="truncate text-[11.5px] font-medium text-[var(--r-ink)] leading-tight">
                    {{ alb.name }}
                  </div>
                  <div v-if="alb.release_year" class="metric-num text-[10px] text-[var(--r-subtle)]">
                    {{ alb.release_year }}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- Artist Top Tracks -->
        <section class="r-surface overflow-hidden">
          <div class="flex items-center justify-between border-b border-[var(--r-line)] px-3.5 py-2">
            <h4 class="text-[12.5px] font-semibold text-[var(--r-ink)]">Lagu Populer</h4>
            <span class="text-[11px] text-[var(--r-subtle)]">Klik untuk putar & lirik</span>
          </div>

          <div v-if="player.artistLoading.value" class="r-rows">
            <div v-for="n in 4" :key="n" class="flex items-center gap-2.5 px-3.5 py-2.5 animate-pulse">
              <div class="h-9 w-9 rounded-[6px] bg-[var(--r-surface-active)]" />
              <div class="flex-1 space-y-1.5">
                <div class="h-3 w-36 rounded bg-[var(--r-surface-active)]" />
                <div class="h-2.5 w-24 rounded bg-[var(--r-surface-active)]" />
              </div>
            </div>
          </div>

          <div v-else-if="player.artistError.value" class="px-4 py-6 text-center text-[12px] text-[var(--r-muted)]">
            {{ player.artistError.value }}
          </div>

          <ul v-else-if="player.artistProfile.value.tracks?.length" class="r-rows">
            <li
              v-for="track in player.artistProfile.value.tracks"
              :key="track.id"
              class="group flex items-center gap-2.5 px-3.5 py-2 transition-colors hover:bg-[var(--r-surface-subtle)]"
            >
              <button
                type="button"
                @click="selectSearchTrackAndPlay(track, player.artistProfile.value.tracks)"
                class="flex flex-1 items-center gap-2.5 min-w-0 text-left cursor-pointer"
              >
                <div class="relative h-9 w-9 shrink-0 overflow-hidden rounded-[6px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] flex items-center justify-center">
                  <img
                    v-if="track.artwork_small || track.artwork_url"
                    :src="track.artwork_small || track.artwork_url"
                    :alt="track.title"
                    class="h-full w-full object-cover"
                  />
                  <Music2 v-else class="h-4 w-4 text-[var(--r-subtle)]" :stroke-width="1.7" />
                  <div
                    class="absolute inset-0 flex items-center justify-center bg-black/35 text-white opacity-0 transition-opacity group-hover:opacity-100"
                    :class="{ '!opacity-100': isCurrentTrackId(track.id) }"
                  >
                    <span v-if="isCurrentTrackId(track.id) && player.isPlaying.value" class="r-eq r-eq--white">
                      <i /><i /><i />
                    </span>
                    <Play v-else class="h-3.5 w-3.5 fill-current" />
                  </div>
                </div>

                <div class="min-w-0 flex-1">
                  <div
                    class="truncate text-[12.5px] font-medium leading-tight"
                    :class="isCurrentTrackId(track.id) ? 'text-[var(--r-accent)]' : 'text-[var(--r-ink)]'"
                  >
                    {{ track.title }}
                  </div>
                  <div class="mt-0.5 truncate text-[11px] text-[var(--r-muted)]">
                    {{ track.album || track.artist }}
                    <span v-if="track.release_year" class="metric-num text-[var(--r-subtle)]">
                      · {{ track.release_year }}
                    </span>
                  </div>
                </div>

                <span class="metric-num shrink-0 text-[11px] text-[var(--r-subtle)]">
                  {{ formatDuration(track.duration_sec) }}
                </span>
              </button>
            </li>
          </ul>
        </section>
      </div>
    </template>

    <!-- ==================================================================
         MAIN MUSIC WORKSPACE (Player + Synced Lyrics | Cari | Lokal)
         ================================================================== -->
    <template v-else>
      <!-- Top Sub-Navigation & Source Controls -->
      <div class="flex shrink-0 items-center justify-between gap-2">
        <div class="r-segment text-[11.5px]">
          <button
            v-for="tab in subTabs"
            :key="tab.id"
            type="button"
            @click="activeSubTab = tab.id"
            class="r-segment-item inline-flex items-center gap-1.5 px-2.5 py-1"
            :class="{ 'is-active': activeSubTab === tab.id }"
          >
            <span>{{ tab.label }}</span>
            <span
              v-if="tab.id === 'player' && player.isPlaying.value"
              class="r-eq r-eq--accent"
              aria-hidden="true"
            >
              <i /><i /><i />
            </span>
            <span
              v-else-if="tab.id === 'soundscape' && soundscape.isPlaying.value"
              class="h-1.5 w-1.5 rounded-full bg-[var(--r-accent)]"
              aria-hidden="true"
            />
            <span
              v-else-if="tab.id === 'local' && player.localLibrary.value.count > 0"
              class="metric-num text-[10px] text-[var(--r-subtle)]"
            >
              {{ player.localLibrary.value.count }}
            </span>
          </button>
        </div>

        <div class="flex items-center gap-1">
          <!-- Jump back to Live Windows session when currently playing Preview/Local -->
          <button
            v-if="player.sourceMode.value !== 'system' && player.hasActiveSystemSession.value"
            type="button"
            @click="backToLiveSystem"
            class="r-btn r-btn-active h-7 px-2 text-[11px]"
            :title="`Kembali ke ${player.systemState.value.app_name || 'Windows Media'}`"
          >
            <Radio class="h-3 w-3" :stroke-width="2" />
            <span class="max-w-[72px] truncate">{{ player.systemState.value.app_name || 'Live' }}</span>
          </button>

          <!-- Session Picker when multiple Windows media apps are active -->
          <button
            v-else-if="activeSubTab === 'player' && systemSessions.length > 1"
            type="button"
            @click="showSessionMenu = !showSessionMenu"
            class="r-btn r-btn-secondary h-7 px-2 text-[11px]"
            title="Pilih sumber pemutar Windows"
          >
            <Radio class="h-3 w-3 text-[var(--r-accent)]" :stroke-width="2" />
            <span>{{ systemSessions.length }} app</span>
          </button>

          <button
            v-if="activeSubTab !== 'soundscape'"
            type="button"
            @click="refreshCurrentTab"
            :disabled="refreshCooldown"
            class="r-icon-btn !h-7 !w-7 disabled:opacity-45"
            aria-label="Sinkronkan ulang musik"
            :title="refreshCooldown ? 'Tunggu beberapa detik sebelum memuat ulang' : 'Sinkronkan ulang'"
          >
            <RefreshCw
              class="h-3.5 w-3.5"
              :stroke-width="1.8"
              :class="{ 'animate-spin': player.localLibraryLoading.value && activeSubTab === 'local' }"
              aria-hidden="true"
            />
          </button>
        </div>
      </div>

      <!-- Optional Windows Session Switcher Strip -->
      <div
        v-if="showSessionMenu && systemSessions.length > 1 && activeSubTab === 'player'"
        class="r-surface shrink-0 px-2.5 py-2 flex flex-wrap items-center gap-1.5"
      >
        <span class="text-[11px] text-[var(--r-muted)] mr-0.5">Sumber Windows:</span>
        <button
          v-for="sess in systemSessions"
          :key="sess.id"
          type="button"
          @click="selectSystemSession(sess.id)"
          class="r-btn h-6 px-2 text-[11px]"
          :class="sess.is_active && player.sourceMode.value === 'system' ? 'r-btn-active' : 'r-btn-secondary'"
        >
          <span
            class="h-1.5 w-1.5 rounded-full"
            :class="sess.status === 'playing' ? 'bg-emerald-600' : 'bg-[var(--r-subtle)]'"
          />
          <span>{{ sess.app_name }}</span>
        </button>
      </div>

      <!-- ================================================================
           SUB-TAB 1: PLAYER + SYNCED LYRICS
           ================================================================ -->
      <div v-if="activeSubTab === 'player'" class="flex flex-1 min-h-0 flex-col gap-2.5">
        <!-- A. Now Playing Player Card (Atmospheric Focal Surface) -->
        <section v-if="track" class="r-surface-sky shrink-0 overflow-hidden">
          <!-- Compact Mini-Player Bar (when Lyrics Expanded) -->
          <div
            v-if="lyricsExpanded"
            class="flex items-center justify-between gap-2.5 px-3 py-2"
          >
            <div class="flex items-center gap-2.5 min-w-0 flex-1">
              <div class="relative h-9 w-9 shrink-0 overflow-hidden rounded-[8px] border border-[var(--r-line-sky)] bg-white flex items-center justify-center">
                <img
                  v-if="track.artwork_url"
                  :src="track.artwork_url"
                  :alt="track.title"
                  class="h-full w-full object-cover"
                />
                <Disc3 v-else class="h-4 w-4 text-[var(--r-subtle)]" :stroke-width="1.6" aria-hidden="true" />
              </div>
              <div class="min-w-0 flex-1">
                <div class="truncate text-[12.5px] font-bold text-[var(--r-ink)] leading-tight">
                  {{ track.title }}
                </div>
                <button
                  v-if="track.artist"
                  type="button"
                  @click="player.openArtist(track.artist, track.artist_id)"
                  class="block max-w-full truncate text-[11px] font-semibold text-[var(--r-accent-ink)] hover:underline"
                >
                  {{ track.artist }}
                </button>
              </div>
            </div>

            <div class="flex items-center gap-1 shrink-0">
              <button
                type="button"
                @click="player.previousTrack()"
                :disabled="player.controlBusy.value"
                class="r-icon-btn !h-7 !w-7"
                aria-label="Lagu sebelumnya"
                title="Sebelumnya"
              >
                <SkipBack class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
              </button>
              <button
                type="button"
                @click="player.togglePlayPause()"
                :disabled="player.controlBusy.value"
                class="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--r-accent)] text-white transition-colors hover:bg-[var(--r-accent-hover)]"
                :aria-label="player.isPlaying.value ? 'Jeda lagu' : 'Putar lagu'"
                :title="player.isPlaying.value ? 'Jeda' : 'Putar'"
              >
                <Pause v-if="player.isPlaying.value" class="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                <Play v-else class="h-3.5 w-3.5 fill-current translate-x-[0.5px]" aria-hidden="true" />
              </button>
              <button
                type="button"
                @click="player.nextTrack()"
                :disabled="player.controlBusy.value"
                class="r-icon-btn !h-7 !w-7"
                aria-label="Lagu berikutnya"
                title="Berikutnya"
              >
                <SkipForward class="h-3.5 w-3.5" :stroke-width="2" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- Full Player Surface -->
          <div v-else class="p-3.5">
            <div class="flex items-center gap-3">
              <!-- Cover Art -->
              <div class="relative h-[64px] w-[64px] shrink-0 overflow-hidden rounded-[11px] border border-[var(--r-line-sky)] bg-white shadow-[0_2px_6px_rgba(3,105,161,0.1)] flex items-center justify-center">
                <img
                  v-if="track.artwork_url"
                  :src="track.artwork_url"
                  :alt="track.title"
                  class="h-full w-full object-cover"
                />
                <Disc3
                  v-else
                  class="h-7 w-7 text-[var(--r-subtle)]"
                  :class="{ 'animate-spin [animation-duration:8s]': player.isPlaying.value }"
                  :stroke-width="1.5"
                  aria-hidden="true"
                />
                <span
                  v-if="player.isPlaying.value"
                  class="absolute right-1 bottom-1 flex h-4 w-4 items-center justify-center rounded-[5px] bg-[rgba(15,23,42,0.78)]"
                  aria-hidden="true"
                >
                  <span class="r-eq r-eq--white"><i /><i /><i /></span>
                </span>
              </div>

              <!-- Title, Clickable Artist & Album -->
              <div class="min-w-0 flex-1">
                <div class="flex items-center justify-between gap-2">
                  <span class="inline-flex items-center gap-1.5 rounded-[5px] bg-white/85 border border-[var(--r-line-sky)] px-1.5 py-[2px] text-[10.5px] font-semibold text-[var(--r-muted)]">
                    <span
                      v-if="player.isPlaying.value"
                      class="h-1.5 w-1.5 rounded-full bg-[#166534]"
                      aria-hidden="true"
                    />
                    <span>{{ track.sourceLabel }}</span>
                  </span>

                  <button
                    v-if="track.artist && track.artist !== 'Artis tidak diketahui'"
                    type="button"
                    @click="player.openArtist(track.artist, track.artist_id)"
                    class="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--r-accent-ink)] hover:underline"
                    title="Lihat info artis dan lagu lainnya"
                  >
                    <UserRound class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
                    <span>Info Artis</span>
                  </button>
                </div>

                <h2
                  class="mt-1 truncate text-[15px] font-bold tracking-[-0.02em] text-[var(--r-ink)] leading-snug"
                  :title="track.title"
                >
                  {{ track.title }}
                </h2>

                <div class="mt-0.5 flex items-center gap-1.5 min-w-0 text-[12px]">
                  <button
                    v-if="track.artist"
                    type="button"
                    @click="player.openArtist(track.artist, track.artist_id)"
                    class="truncate font-semibold text-[var(--r-accent-ink)] hover:underline"
                    :title="`Buka artis: ${track.artist}`"
                  >
                    {{ track.artist }}
                  </button>
                  <span v-else class="text-[var(--r-subtle)]">Artis tidak diketahui</span>

                  <template v-if="track.album">
                    <span class="shrink-0 text-[var(--r-subtle)]" aria-hidden="true">·</span>
                    <span class="truncate text-[11.5px] text-[var(--r-muted)]" :title="track.album">
                      {{ track.album }}
                    </span>
                  </template>
                </div>
              </div>
            </div>

            <!-- Accessible Native Range Seekbar -->
            <div class="mt-3">
              <input
                type="range"
                min="0"
                :max="player.durationSec.value > 0 ? player.durationSec.value : 1"
                step="0.5"
                :value="Math.min(player.displayPosition.value, player.durationSec.value || 1)"
                :disabled="!track.can_seek || player.durationSec.value <= 0"
                @input="onSeekRangeInput"
                class="r-range block h-4 w-full"
                :style="{ '--r-range-pct': `${player.progressPercent.value}%` }"
                aria-label="Posisi pemutaran lagu"
              />

              <div class="mt-0.5 flex items-center justify-between text-[10.5px] text-[var(--r-subtle)] metric-num">
                <span>{{ formatDuration(player.displayPosition.value) }}</span>
                <span v-if="player.internalError.value" class="font-sans text-[11px] font-medium text-[var(--r-warn)] truncate px-2">
                  {{ player.internalError.value }}
                </span>
                <span>{{ player.durationSec.value > 0 ? formatDuration(player.durationSec.value) : '--:--' }}</span>
              </div>
            </div>

            <!-- Transport Controls Row -->
            <div class="mt-2 flex items-center justify-between gap-2">
              <!-- Left Utility -->
              <div class="flex items-center gap-1 w-[84px]">
                <button
                  v-if="player.sourceMode.value === 'local'"
                  type="button"
                  @click="player.toggleShuffle()"
                  class="r-icon-btn !h-7 !w-7"
                  :class="{ 'is-active': player.shuffle.value }"
                  :aria-pressed="player.shuffle.value"
                  aria-label="Acak antrean"
                  title="Acak antrean"
                >
                  <Shuffle class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                </button>
                <button
                  v-if="player.sourceMode.value !== 'system'"
                  type="button"
                  @click="player.cycleRepeat()"
                  class="r-icon-btn !h-7 !w-7"
                  :class="{ 'is-active': player.repeatMode.value !== 'off' }"
                  :aria-label="repeatTitle"
                  :title="repeatTitle"
                >
                  <Repeat1 v-if="player.repeatMode.value === 'one'" class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
                  <Repeat v-else class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                </button>
              </div>

              <!-- Center Primary Transport -->
              <div class="flex items-center gap-2">
                <button
                  type="button"
                  @click="player.previousTrack()"
                  :disabled="player.controlBusy.value || (!track.can_previous && player.sourceMode.value !== 'system')"
                  class="r-icon-btn !h-8 !w-8"
                  aria-label="Lagu sebelumnya"
                  title="Lagu sebelumnya"
                >
                  <SkipBack class="h-4 w-4" :stroke-width="1.9" aria-hidden="true" />
                </button>

                <button
                  type="button"
                  @click="player.togglePlayPause()"
                  :disabled="player.controlBusy.value || (player.sourceMode.value === 'preview' && !track.has_audio)"
                  class="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--r-accent)] text-white shadow-[0_2px_6px_rgba(3,105,161,0.3)] transition-all hover:bg-[var(--r-accent-hover)] active:scale-[0.96] disabled:opacity-45"
                  :aria-label="player.isPlaying.value ? 'Jeda lagu' : 'Putar lagu'"
                  :title="player.isPlaying.value ? 'Jeda' : 'Putar'"
                >
                  <Loader2 v-if="player.internalLoading.value" class="h-4 w-4 animate-spin" aria-hidden="true" />
                  <Pause v-else-if="player.isPlaying.value" class="h-4 w-4 fill-current" aria-hidden="true" />
                  <Play v-else class="h-4 w-4 fill-current translate-x-[1px]" aria-hidden="true" />
                </button>

                <button
                  type="button"
                  @click="player.nextTrack()"
                  :disabled="player.controlBusy.value || (!track.can_next && player.sourceMode.value !== 'system')"
                  class="r-icon-btn !h-8 !w-8"
                  aria-label="Lagu berikutnya"
                  title="Lagu berikutnya"
                >
                  <SkipForward class="h-4 w-4" :stroke-width="1.9" aria-hidden="true" />
                </button>
              </div>

              <!-- Right Utility (Volume for internal audio, or Search shortcut) -->
              <div class="flex items-center justify-end gap-1 w-[84px]">
                <template v-if="player.sourceMode.value !== 'system'">
                  <button
                    type="button"
                    @click="player.toggleMute()"
                    class="r-icon-btn !h-7 !w-7 shrink-0"
                    :aria-label="player.muted.value ? 'Bunyikan suara' : 'Bisukan suara'"
                    :title="player.muted.value ? 'Bunyikan' : 'Bisukan'"
                  >
                    <VolumeX v-if="player.muted.value || player.volume.value === 0" class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                    <Volume2 v-else class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                  </button>
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.02"
                    :value="player.muted.value ? 0 : player.volume.value"
                    @input="player.setVolume(Number($event.target.value))"
                    class="r-range w-12"
                    :style="{ '--r-range-pct': `${(player.muted.value ? 0 : player.volume.value) * 100}%` }"
                    aria-label="Volume pemutar"
                  />
                </template>
                <button
                  v-else
                  type="button"
                  @click="activeSubTab = 'search'"
                  class="r-icon-btn !h-7 !w-7"
                  aria-label="Cari lagu atau artis lain"
                  title="Cari lagu atau artis lain"
                >
                  <Search class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>
        </section>

        <!-- Empty Player State (Elevated Resume Card + Crisp Compact Discovery Card) -->
        <div v-if="!track" class="space-y-2.5">
          <!-- Promoted Focal Card when a dedicated music app is paused in background -->
          <section
            v-if="resumableSessions.length"
            class="r-surface-sky overflow-hidden"
          >
            <div class="flex items-center justify-between border-b border-[var(--r-line-sky)] px-3.5 py-2">
              <span class="text-[11px] font-semibold text-[var(--r-accent-ink)]">
                Tersedia di background (dijeda)
              </span>
              <span class="text-[11px] text-[var(--r-muted)]">Klik untuk lanjut</span>
            </div>
            <div class="divide-y divide-[var(--r-line-sky)]">
              <button
                v-for="idleSess in resumableSessions.slice(0, 2)"
                :key="idleSess.id"
                type="button"
                @click="player.resumeIdleSession(idleSess.id)"
                :disabled="player.controlBusy.value"
                class="flex w-full items-center justify-between gap-3 px-3.5 py-3 text-left transition-colors hover:bg-white/60"
              >
                <div class="flex items-center gap-2.5 min-w-0 flex-1">
                  <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[10px] border border-[var(--r-line-sky)] bg-white text-[var(--r-accent)]">
                    <Music2 class="h-4.5 w-4.5" :stroke-width="1.8" aria-hidden="true" />
                  </div>
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-[13.5px] font-bold text-[var(--r-ink)] leading-snug">
                      {{ idleSess.title }}
                    </div>
                    <div class="mt-0.5 truncate text-[12px] font-medium text-[var(--r-ink-2)]">
                      {{ idleSess.artist || idleSess.app_name }}<span v-if="idleSess.artist"> · {{ idleSess.app_name }}</span>
                    </div>
                  </div>
                </div>
                <span class="r-btn r-btn-primary h-8 shrink-0 px-3 text-[12px]">
                  <Play class="h-3 w-3 fill-current" aria-hidden="true" />
                  <span>Lanjutkan</span>
                </span>
              </button>
            </div>
          </section>

          <!-- Compact Idle / Discovery Card (zero dead hollow stretch) -->
          <section class="r-surface px-4 py-5 text-center">
            <div
              v-if="!resumableSessions.length"
              class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-[12px] border border-[var(--r-line-sky)] bg-[var(--r-surface-sky)] text-[var(--r-accent)]"
            >
              <Music2 class="h-5 w-5" :stroke-width="1.8" aria-hidden="true" />
            </div>

            <h2 class="text-[14px] font-bold tracking-[-0.015em] text-[var(--r-ink)]">
              {{ resumableSessions.length ? 'Atau cari lagu dan file lokal' : 'Belum ada lagu yang diputar' }}
            </h2>

            <p class="mx-auto mt-1 max-w-[310px] text-[12px] leading-relaxed text-[var(--r-muted)]">
              Putar lagu di Spotify atau YouTube Music untuk lirik otomatis. Media sosial seperti Instagram dan TikTok disaring otomatis.
            </p>

            <div class="mt-3.5 flex flex-wrap items-center justify-center gap-2">
              <button
                type="button"
                @click="activeSubTab = 'search'"
                class="r-btn h-8 px-3.5 text-[12px]"
                :class="resumableSessions.length ? 'r-btn-secondary' : 'r-btn-primary'"
              >
                <Search class="h-3.5 w-3.5" :stroke-width="1.9" aria-hidden="true" />
                <span>Cari Lagu & Lirik</span>
              </button>
              <button
                type="button"
                @click="activeSubTab = 'local'"
                class="r-btn r-btn-secondary h-8 px-3 text-[12px]"
              >
                <FolderOpen class="h-3.5 w-3.5" :stroke-width="1.8" aria-hidden="true" />
                <span>Musik Lokal</span>
              </button>
            </div>

            <!-- Balanced 5-Chip Single Row -->
            <div class="mt-4 border-t border-[var(--r-line)] pt-3">
              <div class="text-[11px] font-semibold text-[var(--r-muted)]">Jelajahi cepat</div>
              <div class="mt-2 flex flex-wrap justify-center gap-1.5">
                <button
                  v-for="chip in quickArtists"
                  :key="chip"
                  type="button"
                  @click="quickSearch(chip)"
                  class="rounded-[7px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2.5 py-1 text-[11.5px] font-semibold text-[var(--r-ink-2)] transition-colors hover:border-[var(--r-accent-border)] hover:bg-[var(--r-accent-tint)] hover:text-[var(--r-accent-ink)]"
                >
                  {{ chip }}
                </button>
              </div>
            </div>
          </section>
        </div>

        <!-- B. Synced Lyrics Stage (Shown whenever a track is loaded) -->
        <section
          v-if="track"
          class="r-surface flex flex-1 min-h-0 flex-col overflow-hidden"
        >
          <!-- Lyrics Header -->
          <div class="flex shrink-0 items-center justify-between gap-2 border-b border-[var(--r-line)] px-3.5 py-2">
            <div class="flex items-center gap-1.5 min-w-0">
              <AlignLeft class="h-3.5 w-3.5 shrink-0 text-[var(--r-muted)]" :stroke-width="1.8" />
              <span class="text-[12.5px] font-semibold text-[var(--r-ink)]">Lirik</span>

              <span
                v-if="player.lyricsLoading.value"
                class="text-[10.5px] text-[var(--r-subtle)]"
              >
                Mencari...
              </span>
              <span
                v-else-if="player.isSyncedKaraokeActive.value"
                class="rounded-[4px] bg-[var(--r-accent-tint)] px-1.5 py-[1px] text-[10px] font-medium text-[var(--r-accent-ink)]"
              >
                Tersinkron
              </span>
              <span
                v-else-if="player.lyrics.value.available && player.sourceMode.value === 'preview'"
                class="rounded-[4px] bg-[var(--r-surface-subtle)] px-1.5 py-[1px] text-[10px] font-medium text-[var(--r-muted)]"
              >
                Lengkap
              </span>
              <span
                v-else-if="player.lyrics.value.instrumental"
                class="rounded-[4px] bg-[var(--r-surface-subtle)] px-1.5 py-[1px] text-[10px] font-medium text-[var(--r-muted)]"
              >
                Instrumental
              </span>
              <span
                v-else-if="player.lyrics.value.available"
                class="rounded-[4px] bg-[var(--r-surface-subtle)] px-1.5 py-[1px] text-[10px] font-medium text-[var(--r-muted)]"
              >
                Teks
              </span>
            </div>

            <div class="flex items-center gap-1 shrink-0">
              <button
                v-if="player.isSyncedKaraokeActive.value"
                type="button"
                @click="$emit('toggle-floating-lyrics')"
                class="r-btn h-6 px-2 text-[10.5px]"
                :class="floatingLyricsEnabled ? 'r-btn-active' : 'r-btn-quiet'"
                :aria-pressed="floatingLyricsEnabled"
                title="Tampilkan 1 baris lirik melayang di dekat maskot saat panel ditutup"
              >
                Melayang
              </button>

              <button
                v-if="player.isSyncedKaraokeActive.value"
                type="button"
                @click="userScrolledLyrics ? snapToActiveLyric() : toggleAutoScroll()"
                class="r-btn h-6 px-2 text-[10.5px]"
                :class="autoScroll && !userScrolledLyrics ? 'r-btn-active' : 'r-btn-quiet'"
                :title="userScrolledLyrics ? 'Auto-scroll dijeda sementara, klik untuk kembali ke baris aktif' : 'Ikuti baris lirik secara otomatis'"
              >
                {{ userScrolledLyrics ? 'Auto (Jeda)' : 'Auto' }}
              </button>

              <button
                type="button"
                @click="toggleLyricsAdjust"
                class="r-icon-btn !h-6 !w-6"
                :class="{ 'is-active': showLyricsAdjust }"
                aria-label="Ganti versi lirik atau cari manual"
                title="Ganti versi lirik atau cari manual"
              >
                <SlidersHorizontal class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
              </button>

              <button
                type="button"
                @click="lyricsExpanded = !lyricsExpanded"
                class="r-icon-btn !h-6 !w-6"
                :class="{ 'is-active': lyricsExpanded }"
                :aria-label="lyricsExpanded ? 'Kembalikan ukuran pemutar' : 'Perbesar area lirik'"
                :title="lyricsExpanded ? 'Kembalikan ukuran pemutar' : 'Perbesar area lirik'"
              >
                <Minimize2 v-if="lyricsExpanded" class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
                <Maximize2 v-else class="h-3 w-3" :stroke-width="1.8" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- Inline Lyrics Adjust / Candidate Switcher Drawer -->
          <div
            v-if="showLyricsAdjust"
            class="shrink-0 border-b border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-3.5 py-2.5 space-y-2"
          >
            <form class="flex items-center gap-1.5" @submit.prevent="submitManualLyricsSearch">
              <input
                v-model="manualLyricsTitle"
                type="text"
                placeholder="Judul lagu"
                aria-label="Judul lagu untuk pencarian lirik manual"
                class="r-input h-7 flex-1 min-w-0 px-2 text-[11.5px]"
              />
              <input
                v-model="manualLyricsArtist"
                type="text"
                placeholder="Artis"
                aria-label="Nama artis untuk pencarian lirik manual"
                class="r-input h-7 w-[112px] shrink-0 px-2 text-[11.5px]"
              />
              <button
                type="submit"
                :disabled="!manualLyricsTitle.trim() || player.lyricsLoading.value"
                class="r-btn r-btn-primary h-7 shrink-0 px-2.5 text-[11.5px]"
              >
                Cari
              </button>
            </form>

            <div
              v-if="player.lyrics.value.candidates?.length > 1"
              class="space-y-1"
            >
              <div class="text-[10.5px] font-medium text-[var(--r-muted)]">Pilih versi lirik:</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="cand in player.lyrics.value.candidates.slice(0, 5)"
                  :key="cand.id"
                  type="button"
                  @click="pickLyricsCandidate(cand.id)"
                  class="rounded-[5px] border px-2 py-0.5 text-[10.5px] cursor-pointer transition-colors"
                  :class="
                    player.lyrics.value.lrclib_id === cand.id
                      ? 'border-[var(--r-accent-border)] bg-[var(--r-accent-tint)] text-[var(--r-accent-ink)] font-medium'
                      : 'border-[var(--r-line)] bg-white text-[var(--r-ink-2)] hover:border-[var(--r-line-strong)]'
                  "
                >
                  {{ cand.track_name }}
                  <span v-if="cand.duration_sec" class="metric-num opacity-70">
                    ({{ formatDuration(cand.duration_sec) }})
                  </span>
                  <span v-if="cand.has_synced" class="ml-0.5 text-[var(--r-accent)]">•</span>
                </button>
              </div>
            </div>
          </div>

          <!-- Lyrics Scroll Viewport -->
          <div
            ref="lyricsScrollRef"
            class="rainy-scroll relative flex-1 min-h-0 overflow-y-auto px-3.5 py-3"
            @wheel.passive="onUserLyricsScroll"
            @touchmove.passive="onUserLyricsScroll"
          >
            <!-- Loading Skeleton -->
            <div v-if="player.lyricsLoading.value" class="space-y-3 py-2 animate-pulse">
              <div class="h-3.5 w-3/5 rounded bg-[var(--r-surface-active)]" />
              <div class="h-3.5 w-4/5 rounded bg-[var(--r-surface-active)]" />
              <div class="h-3.5 w-2/3 rounded bg-[var(--r-surface-active)]" />
              <div class="h-3.5 w-5/6 rounded bg-[var(--r-surface-active)]" />
              <div class="h-3.5 w-1/2 rounded bg-[var(--r-surface-active)]" />
            </div>

            <!-- Synced Karaoke Lyrics (Interactive buttons ONLY when seekable) -->
            <div
              v-else-if="player.isSyncedKaraokeActive.value"
              class="space-y-1.5 py-4"
            >
              <template v-for="(line, idx) in player.lyrics.value.synced_lines" :key="`${line.time_sec}-${idx}`">
                <button
                  v-if="track.can_seek"
                  :ref="(el) => setLyricLineRef(el, idx)"
                  type="button"
                  @click="onSyncedLineClick(line.time_sec)"
                  class="block w-full rounded-r-[7px] border-l-[3px] py-1.5 pr-2.5 pl-2.5 text-left transition-all duration-200"
                  :class="lyricLineClass(idx)"
                >
                  {{ line.text }}
                </button>
                <p
                  v-else
                  :ref="(el) => setLyricLineRef(el, idx)"
                  class="block w-full rounded-r-[7px] border-l-[3px] py-1.5 pr-2.5 pl-2.5 text-left transition-all duration-200"
                  :class="lyricLineClass(idx)"
                >
                  {{ line.text }}
                </p>
              </template>
            </div>

            <!-- Instrumental Notice -->
            <div
              v-else-if="player.lyrics.value.instrumental"
              class="flex h-full flex-col items-center justify-center py-6 text-center"
            >
              <Music2 class="h-6 w-6 text-[var(--r-subtle)]" :stroke-width="1.6" />
              <p class="mt-2 text-[12.5px] font-medium text-[var(--r-ink-2)]">Lagu Instrumental</p>
              <p class="mt-0.5 text-[11.5px] text-[var(--r-subtle)]">Track ini tidak memiliki vokal/lirik.</p>
            </div>

            <!-- Plain Lyrics / Preview Full Lyrics -->
            <div
              v-else-if="player.lyrics.value.available && player.lyrics.value.plain_lines?.length"
              class="space-y-1.5 py-1 text-[13px] leading-[1.68] text-[var(--r-ink-2)] select-text"
            >
              <p
                v-for="(line, idx) in player.lyrics.value.plain_lines"
                :key="idx"
                :class="line.trim() === '' ? 'h-2.5' : ''"
              >
                {{ line }}
              </p>
            </div>

            <!-- Lyrics Not Found -->
            <div
              v-else
              class="flex h-full flex-col items-center justify-center px-3 py-6 text-center"
            >
              <p class="text-[12.5px] font-medium text-[var(--r-ink-2)]">
                {{ player.lyrics.value.error || 'Lirik belum ditemukan' }}
              </p>
              <p class="mt-1 text-[11.5px] text-[var(--r-subtle)]">
                Coba sesuaikan judul atau nama artis untuk pencarian manual.
              </p>
              <div class="mt-3 flex items-center gap-1.5">
                <button
                  type="button"
                  @click="openManualLyricsEditor"
                  class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
                >
                  Cari Manual
                </button>
                <button
                  type="button"
                  @click="player.fetchLyricsForCurrent({ refresh: true })"
                  class="r-btn r-btn-quiet h-7 px-2.5 text-[11.5px]"
                >
                  Coba Lagi
                </button>
              </div>
            </div>

            <!-- Return to Active Lyric Pill (shown when user scrolled away during synced playback) -->
            <button
              v-if="userScrolledLyrics && player.isSyncedKaraokeActive.value && player.activeLyricIndex.value >= 0"
              type="button"
              @click="snapToActiveLyric"
              class="sticky bottom-2 left-1/2 -translate-x-1/2 r-btn r-btn-primary h-7 px-3 text-[11px] shadow-[0_2px_10px_rgba(0,113,227,0.28)]"
            >
              Ke lirik aktif
            </button>
          </div>
        </section>
      </div>

      <!-- ================================================================
           SUB-TAB 2: CARI LAGU, ARTIS & LIRIK
           ================================================================ -->
      <div v-else-if="activeSubTab === 'search'" class="flex flex-1 min-h-0 flex-col gap-2.5">
        <form class="flex shrink-0 items-center gap-1.5" @submit.prevent="runSearch">
          <div class="relative flex-1">
            <Search class="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[var(--r-subtle)]" :stroke-width="1.8" />
            <input
              ref="searchInputRef"
              v-model="searchQuery"
              type="text"
              placeholder="Cari judul lagu atau nama artis..."
              aria-label="Cari judul lagu atau nama artis"
              class="r-input h-8 w-full pr-7 pl-8 text-[12.5px]"
            />
            <button
              v-if="searchQuery"
              type="button"
              @click="clearSearch"
              class="absolute top-1/2 right-1.5 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded text-[var(--r-subtle)] hover:text-[var(--r-ink)]"
              aria-label="Bersihkan pencarian"
              title="Bersihkan"
            >
              <X class="h-3 w-3" aria-hidden="true" />
            </button>
          </div>
          <button
            type="submit"
            :disabled="!searchQuery.trim() || searchLoading"
            class="r-btn r-btn-primary h-8 shrink-0 px-3 text-[12px]"
          >
            Cari
          </button>
        </form>

        <section class="r-surface flex flex-1 min-h-0 flex-col overflow-hidden">
          <!-- Loading -->
          <div v-if="searchLoading" class="r-rows">
            <div v-for="n in 5" :key="n" class="flex items-center gap-2.5 px-3.5 py-2.5 animate-pulse">
              <div class="h-10 w-10 rounded-[7px] bg-[var(--r-surface-active)]" />
              <div class="flex-1 space-y-1.5">
                <div class="h-3 w-40 rounded bg-[var(--r-surface-active)]" />
                <div class="h-2.5 w-28 rounded bg-[var(--r-surface-active)]" />
              </div>
            </div>
          </div>

          <!-- Error -->
          <div v-else-if="searchError" class="flex flex-1 flex-col items-center justify-center px-4 text-center">
            <p class="text-[12px] font-medium text-[var(--r-ink-2)]">{{ searchError }}</p>
            <button
              type="button"
              @click="runSearch"
              class="r-btn r-btn-secondary mt-3 h-7 px-3 text-[11.5px]"
            >
              Coba Lagi
            </button>
          </div>

          <!-- Results -->
          <div v-else-if="searchResults.length" class="rainy-scroll flex-1 overflow-y-auto">
            <ul class="r-rows">
              <li
                v-for="item in searchResults"
                :key="item.id"
                class="group flex items-center gap-2.5 px-3.5 py-2 transition-colors hover:bg-[var(--r-surface-subtle)]"
              >
                <button
                  type="button"
                  @click="selectSearchTrackAndPlay(item, searchResults)"
                  class="relative h-10 w-10 shrink-0 overflow-hidden rounded-[7px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] flex items-center justify-center cursor-pointer"
                  title="Putar preview & lihat lirik"
                >
                  <img
                    v-if="item.artwork_small || item.artwork_url"
                    :src="item.artwork_small || item.artwork_url"
                    :alt="item.title"
                    class="h-full w-full object-cover"
                  />
                  <Music2 v-else class="h-4 w-4 text-[var(--r-subtle)]" :stroke-width="1.7" />
                  <div
                    class="absolute inset-0 flex items-center justify-center bg-black/35 text-white opacity-0 transition-opacity group-hover:opacity-100"
                    :class="{ '!opacity-100': isCurrentTrackId(item.id) }"
                  >
                    <span v-if="isCurrentTrackId(item.id) && player.isPlaying.value" class="r-eq r-eq--white">
                      <i /><i /><i />
                    </span>
                    <Play v-else class="h-3.5 w-3.5 fill-current" />
                  </div>
                </button>

                <div class="min-w-0 flex-1">
                  <button
                    type="button"
                    @click="selectSearchTrackAndPlay(item, searchResults)"
                    class="block max-w-full truncate text-left text-[12.5px] font-medium leading-tight cursor-pointer transition-colors hover:text-[var(--r-accent)]"
                    :class="isCurrentTrackId(item.id) ? 'text-[var(--r-accent)]' : 'text-[var(--r-ink)]'"
                  >
                    {{ item.title }}
                  </button>
                  <div class="mt-0.5 flex items-center gap-1.5 text-[11px] min-w-0">
                    <button
                      type="button"
                      @click="player.openArtist(item.artist, item.artist_id)"
                      class="truncate font-medium text-[var(--r-ink-2)] hover:text-[var(--r-accent)] hover:underline cursor-pointer"
                      :title="`Lihat profil artis ${item.artist}`"
                    >
                      {{ item.artist }}
                    </button>
                    <template v-if="item.album">
                      <span class="shrink-0 text-[var(--r-subtle)]">·</span>
                      <span class="truncate text-[var(--r-subtle)]">{{ item.album }}</span>
                    </template>
                  </div>
                </div>

                <div class="flex shrink-0 items-center gap-1.5">
                  <span class="metric-num text-[11px] text-[var(--r-subtle)]">
                    {{ formatDuration(item.duration_sec) }}
                  </span>
                </div>
              </li>
            </ul>
          </div>

          <!-- Empty / Initial Search Prompt -->
          <div v-else class="flex flex-1 flex-col items-center justify-center px-5 text-center">
            <Search class="h-6 w-6 text-[var(--r-subtle)]" :stroke-width="1.6" />
            <p class="mt-2.5 text-[13px] font-medium text-[var(--r-ink-2)]">
              {{ hasSearched ? 'Lagu tidak ditemukan' : 'Cari lagu, artis, & lirik' }}
            </p>
            <p class="mt-1 text-[11.5px] text-[var(--r-subtle)]">
              {{ hasSearched ? 'Coba kata kunci judul lagu atau nama penyanyi lain.' : 'Putar preview 30 detik, baca lirik lengkap, dan jelajahi lagu per artis.' }}
            </p>

            <div class="mt-4 flex flex-wrap justify-center gap-1.5">
              <button
                v-for="chip in quickArtists"
                :key="chip"
                type="button"
                @click="quickSearch(chip)"
                class="rounded-[6px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] px-2.5 py-1 text-[11.5px] font-medium text-[var(--r-ink-2)] cursor-pointer transition-colors hover:border-[var(--r-accent-border)] hover:bg-[var(--r-accent-tint)] hover:text-[var(--r-accent-ink)]"
              >
                {{ chip }}
              </button>
            </div>
          </div>
        </section>
      </div>

      <!-- ================================================================
           SUB-TAB 3: PEMUTAR MUSIK LOKAL
           ================================================================ -->
      <div v-else-if="activeSubTab === 'local'" class="flex flex-1 min-h-0 flex-col gap-2.5">
        <!-- Toolbar -->
        <div class="flex shrink-0 items-center justify-between gap-1.5">
          <div class="flex items-center gap-1.5">
            <button
              type="button"
              @click="onPickLocal('folder')"
              :disabled="pickingLocal"
              class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
            >
              <FolderPlus class="h-3.5 w-3.5 text-[var(--r-muted)]" :stroke-width="1.8" />
              <span>Pilih Folder</span>
            </button>
            <button
              type="button"
              @click="onPickLocal('files')"
              :disabled="pickingLocal"
              class="r-btn r-btn-secondary h-7 px-2.5 text-[11.5px]"
            >
              <FileAudio class="h-3.5 w-3.5 text-[var(--r-muted)]" :stroke-width="1.8" />
              <span>Tambah File</span>
            </button>
          </div>

          <button
            type="button"
            @click="showManualFolderInput = !showManualFolderInput"
            class="r-btn r-btn-quiet h-7 px-2 text-[11px]"
            title="Tambah path folder secara manual"
          >
            Path
          </button>
        </div>

        <!-- Optional Manual Path Input -->
        <form
          v-if="showManualFolderInput"
          class="flex shrink-0 items-center gap-1.5"
          @submit.prevent="submitManualFolder"
        >
          <input
            v-model="manualFolderPath"
            type="text"
            placeholder="Contoh: D:\Musik"
            aria-label="Path folder musik lokal"
            class="r-input h-7 flex-1 px-2.5 text-[11.5px]"
          />
          <button
            type="submit"
            :disabled="!manualFolderPath.trim()"
            class="r-btn r-btn-primary h-7 px-2.5 text-[11.5px]"
          >
            Tambah
          </button>
        </form>

        <p v-if="localActionError" class="shrink-0 text-[11px] text-[var(--r-bad)]">
          {{ localActionError }}
        </p>

        <!-- Configured Folders Strip -->
        <div
          v-if="player.localLibrary.value.folders?.length"
          class="flex shrink-0 flex-wrap gap-1"
        >
          <span
            v-for="folder in player.localLibrary.value.folders"
            :key="folder"
            class="inline-flex items-center gap-1 rounded-[5px] border border-[var(--r-line)] bg-[var(--r-surface)] px-2 py-0.5 text-[10.5px] text-[var(--r-muted)] max-w-full"
          >
            <FolderOpen class="h-3 w-3 shrink-0" :stroke-width="1.7" />
            <span class="truncate max-w-[180px]" :title="folder">{{ folderLabel(folder) }}</span>
            <button
              type="button"
              @click="player.removeLocalFolder(folder)"
              class="text-[var(--r-subtle)] hover:text-[var(--r-bad)]"
              :aria-label="`Hapus folder ${folderLabel(folder)}`"
              title="Hapus folder dari pustaka"
            >
              <X class="h-3 w-3" aria-hidden="true" />
            </button>
          </span>
        </div>

        <!-- Filter Input (when library has multiple songs) -->
        <div v-if="player.localLibrary.value.tracks?.length > 5" class="relative shrink-0">
          <Search class="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[var(--r-subtle)]" :stroke-width="1.8" />
          <input
            v-model="localFilter"
            type="text"
            placeholder="Filter judul atau artis lokal..."
            aria-label="Filter lagu lokal"
            class="r-input h-7 w-full pr-2.5 pl-8 text-[12px]"
          />
        </div>

        <!-- Local Track List -->
        <section class="r-surface flex flex-1 min-h-0 flex-col overflow-hidden">
          <div
            v-if="player.localLibraryLoading.value && !player.localLibrary.value.tracks?.length"
            class="flex flex-1 items-center justify-center text-[12px] text-[var(--r-subtle)]"
          >
            Memindai file audio...
          </div>

          <div v-else-if="filteredLocalTracks.length" class="rainy-scroll flex-1 overflow-y-auto">
            <ul class="r-rows">
              <li
                v-for="item in filteredLocalTracks"
                :key="item.id"
                class="group flex items-center gap-2.5 px-3.5 py-2 transition-colors hover:bg-[var(--r-surface-subtle)]"
              >
                <button
                  type="button"
                  @click="selectLocalTrackAndPlay(item)"
                  class="relative h-9 w-9 shrink-0 overflow-hidden rounded-[6px] border border-[var(--r-line)] bg-[var(--r-surface-subtle)] flex items-center justify-center cursor-pointer"
                >
                  <img
                    v-if="item.has_artwork && item.artwork_url"
                    :src="item.artwork_url"
                    :alt="item.title"
                    class="h-full w-full object-cover"
                  />
                  <FileAudio v-else class="h-4 w-4 text-[var(--r-subtle)]" :stroke-width="1.7" />
                  <div
                    class="absolute inset-0 flex items-center justify-center bg-black/35 text-white opacity-0 transition-opacity group-hover:opacity-100"
                    :class="{ '!opacity-100': isCurrentTrackId(item.id) }"
                  >
                    <span v-if="isCurrentTrackId(item.id) && player.isPlaying.value" class="r-eq r-eq--white">
                      <i /><i /><i />
                    </span>
                    <Play v-else class="h-3.5 w-3.5 fill-current" />
                  </div>
                </button>

                <div class="min-w-0 flex-1">
                  <button
                    type="button"
                    @click="selectLocalTrackAndPlay(item)"
                    class="block max-w-full truncate text-left text-[12.5px] font-medium leading-tight cursor-pointer hover:text-[var(--r-accent)]"
                    :class="isCurrentTrackId(item.id) ? 'text-[var(--r-accent)]' : 'text-[var(--r-ink)]'"
                  >
                    {{ item.title }}
                  </button>
                  <div class="mt-0.5 flex items-center gap-1.5 text-[11px] min-w-0">
                    <button
                      v-if="item.artist && item.artist !== 'Artis tidak diketahui'"
                      type="button"
                      @click="player.openArtist(item.artist)"
                      class="truncate font-medium text-[var(--r-muted)] hover:text-[var(--r-accent)] hover:underline cursor-pointer"
                    >
                      {{ item.artist }}
                    </button>
                    <span v-else class="truncate text-[var(--r-subtle)]">{{ item.artist }}</span>
                    <span
                      v-if="item.has_local_lyrics"
                      class="shrink-0 rounded-[4px] bg-[var(--r-accent-tint)] px-1 py-[0.5px] text-[9.5px] font-medium text-[var(--r-accent-ink)]"
                    >
                      LRC
                    </span>
                  </div>
                </div>

                <span class="metric-num shrink-0 text-[11px] text-[var(--r-subtle)]">
                  {{ formatDuration(item.duration_sec) }}
                </span>
              </li>
            </ul>
          </div>

          <div v-else class="flex flex-1 flex-col items-center justify-center px-5 py-6 text-center">
            <FolderOpen class="h-6 w-6 text-[var(--r-subtle)]" :stroke-width="1.6" />
            <p class="mt-2.5 text-[13px] font-medium text-[var(--r-ink-2)]">
              Belum ada file lagu lokal
            </p>
            <p class="mt-1 max-w-[280px] text-[11.5px] leading-relaxed text-[var(--r-subtle)]">
              Mendukung MP3, FLAC, M4A, WAV, dan OGG beserta lirik otomatis (.lrc atau LRCLIB).
            </p>
            <div class="mt-3.5 flex items-center gap-2">
              <button
                type="button"
                @click="onPickLocal('folder')"
                :disabled="pickingLocal"
                class="r-btn r-btn-primary h-7.5 px-3 text-[12px]"
              >
                <FolderPlus class="h-3.5 w-3.5" :stroke-width="1.9" />
                <span>Pilih Folder Musik</span>
              </button>
            </div>
          </div>
        </section>
      </div>
      <!-- ================================================================
           SUB-TAB 4: RAINY AMBIENT SOUNDSCAPE MIXER (Phase 6A)
           ================================================================ -->
      <SoundscapePanel v-else-if="activeSubTab === 'soundscape'" />
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  AlignLeft,
  ArrowLeft,
  Disc3,
  ExternalLink,
  FileAudio,
  FolderOpen,
  FolderPlus,
  Loader2,
  Maximize2,
  Mic2,
  Minimize2,
  Music2,
  Pause,
  Play,
  Radio,
  RefreshCw,
  Repeat,
  Repeat1,
  Search,
  Shuffle,
  SkipBack,
  SkipForward,
  SlidersHorizontal,
  UserRound,
  Volume2,
  VolumeX,
  X,
} from 'lucide-vue-next'
import SoundscapePanel from './SoundscapePanel.vue'
import { formatDuration, useMusicPlayer } from '../composables/useMusicPlayer'
import { useRainyApi } from '../composables/useRainyApi'
import { useSoundscape } from '../composables/useSoundscape'

const props = defineProps({
  requestedSubTab: {
    type: String,
    default: '',
  },
  subTabSignal: {
    type: Number,
    default: 0,
  },
  floatingLyricsEnabled: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['toggle-floating-lyrics'])

const api = useRainyApi()
const player = useMusicPlayer()
const soundscape = useSoundscape()

const subTabs = [
  { id: 'player', label: 'Player' },
  { id: 'search', label: 'Cari' },
  { id: 'local', label: 'Lokal' },
  { id: 'soundscape', label: 'Suara' },
]

const quickArtists = ['Tulus', 'Hindia', 'Bernadya', 'NIKI', 'Coldplay']

const activeSubTab = ref('player')
const lyricsExpanded = ref(false)
const autoScroll = ref(true)
const userScrolledLyrics = ref(false)
const showSessionMenu = ref(false)
const showLyricsAdjust = ref(false)

const manualLyricsTitle = ref('')
const manualLyricsArtist = ref('')

// Search tab state
const searchQuery = ref('')
const searchResults = ref([])
const searchLoading = ref(false)
const searchError = ref('')
const hasSearched = ref(false)
const searchInputRef = ref(null)

// Local tab state
const pickingLocal = ref(false)
const showManualFolderInput = ref(false)
const manualFolderPath = ref('')
const localFilter = ref('')
const localActionError = ref('')

// Refs for karaoke lyric line auto-scroll
const lyricsScrollRef = ref(null)
const lyricLineEls = new Map()
let userScrollResetTimer = null

const track = computed(() => player.currentTrack.value)
const systemSessions = computed(() => player.systemState.value.sessions || [])
const resumableSessions = computed(() => player.resumableSessions.value || [])

const repeatTitle = computed(() => {
  if (player.repeatMode.value === 'one') return 'Ulangi 1 lagu'
  if (player.repeatMode.value === 'all') return 'Ulangi semua antrean'
  return 'Mode ulangi mati'
})

const filteredLocalTracks = computed(() => {
  const list = player.localLibrary.value.tracks || []
  const q = localFilter.value.trim().toLowerCase()
  if (!q) return list
  return list.filter(
    (t) =>
      (t.title || '').toLowerCase().includes(q) ||
      (t.artist || '').toLowerCase().includes(q) ||
      (t.album || '').toLowerCase().includes(q),
  )
})

function isCurrentTrackId(id) {
  return Boolean(track.value && String(track.value.id) === String(id))
}

function setLyricLineRef(el, idx) {
  if (el) {
    lyricLineEls.set(idx, el)
  } else {
    lyricLineEls.delete(idx)
  }
}

function lyricLineClass(idx) {
  const active = player.activeLyricIndex.value
  if (idx === active) {
    return 'border-[var(--r-blush)] bg-[var(--r-blush-tint)] text-[14.5px] font-bold leading-[1.45] text-[var(--r-ink)]'
  }
  if (active >= 0 && idx < active) {
    return 'border-transparent text-[13px] leading-[1.52] text-[var(--r-subtle)] hover:text-[var(--r-ink-2)]'
  }
  return 'border-transparent text-[13px] leading-[1.52] text-[var(--r-muted)] hover:text-[var(--r-ink)]'
}

function scrollActiveLyricIntoView(behavior = 'smooth') {
  const idx = player.activeLyricIndex.value
  if (idx < 0) return
  const el = lyricLineEls.get(idx)
  if (!el || !lyricsScrollRef.value) return
  try {
    el.scrollIntoView({ behavior, block: 'center' })
  } catch {
    // Ignore scroll error if detached
  }
}

function onUserLyricsScroll() {
  if (!player.isSyncedKaraokeActive.value || !autoScroll.value) return
  userScrolledLyrics.value = true
  if (userScrollResetTimer !== null) {
    window.clearTimeout(userScrollResetTimer)
  }
  userScrollResetTimer = window.setTimeout(() => {
    userScrolledLyrics.value = false
    userScrollResetTimer = null
  }, 6000)
}

function snapToActiveLyric() {
  userScrolledLyrics.value = false
  if (userScrollResetTimer !== null) {
    window.clearTimeout(userScrollResetTimer)
    userScrollResetTimer = null
  }
  autoScroll.value = true
  scrollActiveLyricIntoView('smooth')
}

function toggleAutoScroll() {
  autoScroll.value = !autoScroll.value
  if (autoScroll.value) {
    snapToActiveLyric()
  }
}

function onSyncedLineClick(timeSec) {
  if (!track.value?.can_seek) return
  player.seekTo(timeSec)
}

function onSeekRangeInput(e) {
  if (!track.value?.can_seek || player.durationSec.value <= 0) return
  const nextSec = Number(e?.target?.value)
  if (Number.isFinite(nextSec)) {
    player.seekTo(nextSec)
  }
}

function toggleLyricsAdjust() {
  showLyricsAdjust.value = !showLyricsAdjust.value
  if (showLyricsAdjust.value && track.value) {
    manualLyricsTitle.value = track.value.title || ''
    manualLyricsArtist.value = track.value.artist || ''
  }
}

function openManualLyricsEditor() {
  showLyricsAdjust.value = true
  if (track.value) {
    manualLyricsTitle.value = track.value.title || ''
    manualLyricsArtist.value = track.value.artist || ''
  }
}

async function submitManualLyricsSearch() {
  const t = manualLyricsTitle.value.trim()
  if (!t) return
  await player.fetchLyricsForCurrent({
    title: t,
    artist: manualLyricsArtist.value.trim(),
    manual: true,
    refresh: true,
  })
}

async function pickLyricsCandidate(candidateId) {
  await player.fetchLyricsForCurrent({ candidate_id: candidateId, manual: true })
}

async function selectSystemSession(sessionId) {
  showSessionMenu.value = false
  await player.switchToSystemMode(sessionId, { allowPaused: true })
}

async function backToLiveSystem() {
  await player.switchToSystemMode()
  activeSubTab.value = 'player'
}

const refreshCooldown = ref(false)
let refreshCooldownTimer = null

async function refreshCurrentTab() {
  if (refreshCooldown.value) return
  refreshCooldown.value = true
  if (refreshCooldownTimer !== null) window.clearTimeout(refreshCooldownTimer)
  refreshCooldownTimer = window.setTimeout(() => {
    refreshCooldown.value = false
    refreshCooldownTimer = null
  }, 4000)
  if (activeSubTab.value === 'local') {
    await player.loadLocalLibrary()
  } else if (activeSubTab.value === 'search' && searchQuery.value.trim()) {
    await runSearch()
  } else {
    await player.pollSystemNowPlaying()
    if (track.value) {
      await player.fetchLyricsForCurrent({ refresh: true })
    }
  }
}

async function runSearch() {
  const q = searchQuery.value.trim()
  if (!q) return
  searchLoading.value = true
  searchError.value = ''
  hasSearched.value = true
  try {
    const res = await api.searchMusic(q, 15)
    if (res?.available && Array.isArray(res.items)) {
      searchResults.value = res.items
    } else {
      searchResults.value = []
      searchError.value = res?.error || 'Pencarian gagal.'
    }
  } catch {
    searchError.value = 'Tidak dapat terhubung ke pencarian lagu.'
  } finally {
    searchLoading.value = false
  }
}

function clearSearch() {
  searchQuery.value = ''
  searchResults.value = []
  searchError.value = ''
  hasSearched.value = false
}

async function quickSearch(term) {
  searchQuery.value = term
  activeSubTab.value = 'search'
  await runSearch()
}

async function selectSearchTrackAndPlay(item, queueList) {
  player.closeArtist()
  activeSubTab.value = 'player'
  await player.playSearchTrack(item, queueList, { autoPlay: true })
}

async function selectLocalTrackAndPlay(item) {
  player.closeArtist()
  activeSubTab.value = 'player'
  await player.playLocalTrack(item, filteredLocalTracks.value)
}

async function onPickLocal(mode) {
  if (pickingLocal.value) return
  pickingLocal.value = true
  localActionError.value = ''
  try {
    const res = await player.pickLocalMusic(mode)
    if (res && !res.ok && res.error) {
      localActionError.value = res.error
    }
  } catch (err) {
    localActionError.value = err?.message || 'Gagal membuka dialog file.'
  } finally {
    pickingLocal.value = false
  }
}

async function submitManualFolder() {
  const path = manualFolderPath.value.trim()
  if (!path) return
  localActionError.value = ''
  try {
    await player.addLocalFolder(path)
    manualFolderPath.value = ''
    showManualFolderInput.value = false
  } catch (err) {
    localActionError.value = err?.message || 'Folder tidak ditemukan.'
  }
}

function folderLabel(folderPath) {
  const parts = String(folderPath || '').split(/[\\/]/).filter(Boolean)
  return parts.length ? parts[parts.length - 1] : folderPath
}

async function openExternal(url) {
  if (!url) return
  try {
    await api.openExternalUrl(url)
  } catch {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

watch(
  () => player.activeLyricIndex.value,
  async (nextIdx) => {
    if (nextIdx < 0 || !autoScroll.value || userScrolledLyrics.value) return
    await nextTick()
    scrollActiveLyricIntoView('smooth')
  },
)

watch(
  () => `${track.value?.id || ''}|${track.value?.title || ''}|${track.value?.artist || ''}`,
  () => {
    lyricLineEls.clear()
    userScrolledLyrics.value = false
    showLyricsAdjust.value = false
    if (lyricsScrollRef.value) {
      lyricsScrollRef.value.scrollTop = 0
    }
  },
)

watch(activeSubTab, async (tab) => {
  if (tab === 'search') {
    await nextTick()
    searchInputRef.value?.focus()
  } else if (tab === 'local') {
    player.loadLocalLibrary()
  }
})

watch(
  () => props.subTabSignal,
  () => {
    if (props.requestedSubTab && ['player', 'search', 'local', 'soundscape'].includes(props.requestedSubTab)) {
      activeSubTab.value = props.requestedSubTab
    }
  },
)

onMounted(() => {
  if (props.requestedSubTab && ['player', 'search', 'local', 'soundscape'].includes(props.requestedSubTab)) {
    activeSubTab.value = props.requestedSubTab
  }
  player.setMusicTabActive(true)
})

onBeforeUnmount(() => {
  player.setMusicTabActive(false)
  if (userScrollResetTimer !== null) {
    window.clearTimeout(userScrollResetTimer)
    userScrollResetTimer = null
  }
  if (refreshCooldownTimer !== null) {
    window.clearTimeout(refreshCooldownTimer)
    refreshCooldownTimer = null
  }
})
</script>

<style scoped>
/* Subtle restrained 3-bar audio equalizer */
.r-eq {
  display: inline-flex;
  align-items: flex-end;
  gap: 1.5px;
  height: 10px;
}

.r-eq i {
  display: block;
  width: 2px;
  border-radius: 9999px;
  animation: r-eq-bounce 0.9s var(--r-ease) infinite alternate;
}

.r-eq--accent i {
  background: var(--r-accent);
}

.r-eq--white i {
  background: #ffffff;
}

.r-eq i:nth-child(1) {
  height: 4px;
  animation-delay: 0s;
}

.r-eq i:nth-child(2) {
  height: 9px;
  animation-delay: 0.22s;
}

.r-eq i:nth-child(3) {
  height: 6px;
  animation-delay: 0.45s;
}

@keyframes r-eq-bounce {
  0% {
    height: 3px;
  }
  100% {
    height: 10px;
  }
}
</style>
