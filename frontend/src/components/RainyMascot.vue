<template>
  <div
    class="rainy-mascot"
    :class="{ 'is-interactive': interactive, 'is-mini': mini }"
    :data-state="normalizedState"
    :style="wrapperStyle"
  >
    <svg
      class="rainy-svg"
      viewBox="0 0 140 140"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      :aria-label="`Rainy mascot (${normalizedState})`"
    >
      <defs>
        <!-- Exact Cloud Silhouette Clip Path for Painterly Volumetric Passes -->
        <clipPath :id="ids.cloudClip">
          <path :d="CLOUD_PATH" />
        </clipPath>

        <!-- Lightweight Painterly Softening Filters -->
        <filter
          :id="ids.softWash"
          x="-30%"
          y="-30%"
          width="160%"
          height="160%"
          color-interpolation-filters="sRGB"
        >
          <feGaussianBlur stdDeviation="3.8" />
        </filter>

        <filter
          :id="ids.blushBlur"
          x="-45%"
          y="-45%"
          width="190%"
          height="190%"
          color-interpolation-filters="sRGB"
        >
          <feGaussianBlur stdDeviation="2.1" />
        </filter>

        <filter
          :id="ids.rimBlur"
          x="-25%"
          y="-25%"
          width="150%"
          height="150%"
          color-interpolation-filters="sRGB"
        >
          <feGaussianBlur stdDeviation="1.6" />
        </filter>

        <!-- 1. Main Atmospheric Cloud Base Gradient (Translucent dreamy glass-vapor stops) -->
        <linearGradient
          :id="ids.baseGrad"
          x1="16%"
          y1="6%"
          x2="86%"
          y2="96%"
        >
          <stop offset="0%" style="stop-color: var(--cloud-lit)" stop-opacity="0.72" />
          <stop offset="28%" style="stop-color: var(--cloud-top)" stop-opacity="0.66" />
          <stop offset="58%" style="stop-color: var(--cloud-mid)" stop-opacity="0.64" />
          <stop offset="84%" style="stop-color: var(--cloud-deep)" stop-opacity="0.72" />
          <stop offset="100%" style="stop-color: var(--cloud-shadow)" stop-opacity="0.80" />
        </linearGradient>

        <!-- 2. Crown Sunlight Bloom (Airy luminous upper-left sheen) -->
        <radialGradient
          :id="ids.sunBloom"
          cx="44%"
          cy="28%"
          r="58%"
          fx="38%"
          fy="22%"
        >
          <stop offset="0%" style="stop-color: var(--puff-sun)" stop-opacity="0.78" />
          <stop offset="44%" style="stop-color: var(--cloud-top)" stop-opacity="0.40" />
          <stop offset="100%" style="stop-color: var(--cloud-mid)" stop-opacity="0" />
        </radialGradient>

        <!-- 3. Secondary Puff Dome Light (Soft translucent volume separation) -->
        <radialGradient
          :id="ids.puffLight"
          cx="42%"
          cy="34%"
          r="62%"
        >
          <stop offset="0%" style="stop-color: var(--puff-highlight)" stop-opacity="0.66" />
          <stop offset="55%" style="stop-color: var(--cloud-top)" stop-opacity="0.24" />
          <stop offset="100%" style="stop-color: var(--cloud-mid)" stop-opacity="0" />
        </radialGradient>

        <!-- 4. Painterly Underbelly Core Shadow (Soft translucent watercolor wash) -->
        <linearGradient
          :id="ids.bellyShadow"
          x1="22%"
          y1="0%"
          x2="78%"
          y2="100%"
        >
          <stop offset="0%" style="stop-color: var(--cloud-mid)" stop-opacity="0" />
          <stop offset="48%" style="stop-color: var(--cloud-deep)" stop-opacity="0.40" />
          <stop offset="100%" style="stop-color: var(--belly-tint)" stop-opacity="0.68" />
        </linearGradient>

        <!-- 5. Reflected Sky Bounce Light along the lower edge (fine-art bounce highlight) -->
        <linearGradient
          :id="ids.bounceLight"
          x1="12%"
          y1="0%"
          x2="88%"
          y2="0%"
        >
          <stop offset="0%" style="stop-color: var(--bounce-tint)" stop-opacity="0" />
          <stop offset="32%" style="stop-color: var(--bounce-tint)" stop-opacity="0.52" />
          <stop offset="68%" style="stop-color: var(--bounce-tint)" stop-opacity="0.46" />
          <stop offset="100%" style="stop-color: var(--bounce-tint)" stop-opacity="0" />
        </linearGradient>

        <!-- 6. Delicate Luminous Glass Rim Contour (keeps translucent cloud crisp on light & dark) -->
        <linearGradient
          :id="ids.rimStroke"
          x1="14%"
          y1="8%"
          x2="86%"
          y2="96%"
        >
          <stop offset="0%" style="stop-color: var(--rim-top)" stop-opacity="0.86" />
          <stop offset="48%" style="stop-color: var(--rim-mid)" stop-opacity="0.78" />
          <stop offset="100%" style="stop-color: var(--rim-bottom)" stop-opacity="0.88" />
        </linearGradient>

        <!-- 7. Hand-Blended Watercolor Blush Gradients (Warm peach-coral core -> dreamy rose halo) -->
        <radialGradient :id="ids.blushOuter" cx="50%" cy="50%" r="50%">
          <stop offset="0%" style="stop-color: var(--blush-mid)" stop-opacity="0.72" />
          <stop offset="52%" style="stop-color: var(--blush-soft)" stop-opacity="0.34" />
          <stop offset="100%" style="stop-color: var(--blush-soft)" stop-opacity="0" />
        </radialGradient>

        <radialGradient :id="ids.blushCore" cx="48%" cy="45%" r="52%">
          <stop offset="0%" style="stop-color: var(--blush-core)" stop-opacity="0.90" />
          <stop offset="56%" style="stop-color: var(--blush-mid)" stop-opacity="0.46" />
          <stop offset="100%" style="stop-color: var(--blush-soft)" stop-opacity="0" />
        </radialGradient>

        <!-- 8. Atmospheric Ambient Aura Behind Cloud -->
        <radialGradient :id="ids.auraGrad" cx="50%" cy="52%" r="50%">
          <stop offset="0%" style="stop-color: var(--aura-inner)" stop-opacity="0.44" />
          <stop offset="52%" style="stop-color: var(--aura-outer)" stop-opacity="0.18" />
          <stop offset="100%" style="stop-color: var(--aura-outer)" stop-opacity="0" />
        </radialGradient>

        <!-- 9. Velvety Tinted Ground Shadow -->
        <radialGradient :id="ids.shadowGrad" cx="50%" cy="50%" r="50%">
          <stop offset="0%" style="stop-color: var(--shadow-tint)" stop-opacity="0.34" />
          <stop offset="58%" style="stop-color: var(--shadow-tint)" stop-opacity="0.14" />
          <stop offset="100%" style="stop-color: var(--shadow-tint)" stop-opacity="0" />
        </radialGradient>

        <!-- 10. Prayer Celestial Halo Gradient -->
        <radialGradient :id="ids.prayerHalo" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#E0F2FE" stop-opacity="0.58" />
          <stop offset="58%" stop-color="#93C5FD" stop-opacity="0.22" />
          <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0" />
        </radialGradient>

        <!-- 11. Glassy Painterly Raindrop & FX Gradients -->
        <linearGradient :id="ids.rainDrop" x1="20%" y1="0%" x2="80%" y2="100%">
          <stop offset="0%" stop-color="#E0F2FE" />
          <stop offset="45%" stop-color="#60A5FA" />
          <stop offset="100%" stop-color="#1D4ED8" />
        </linearGradient>

        <linearGradient :id="ids.sweatGrad" x1="20%" y1="0%" x2="80%" y2="100%">
          <stop offset="0%" stop-color="#E0F2FE" />
          <stop offset="55%" stop-color="#38BDF8" />
          <stop offset="100%" stop-color="#0284C7" />
        </linearGradient>

        <linearGradient :id="ids.boltGrad" x1="20%" y1="0%" x2="80%" y2="100%">
          <stop offset="0%" stop-color="#FEF9C3" />
          <stop offset="45%" stop-color="#FACC15" />
          <stop offset="100%" stop-color="#EA580C" />
        </linearGradient>

        <linearGradient :id="ids.moonGrad" x1="15%" y1="10%" x2="85%" y2="90%">
          <stop offset="0%" stop-color="#FEF3C7" />
          <stop offset="52%" stop-color="#FBBF24" />
          <stop offset="100%" stop-color="#D97706" />
        </linearGradient>

        <radialGradient :id="ids.thinkOrb" cx="35%" cy="30%" r="65%">
          <stop offset="0%" stop-color="#FFFFFF" />
          <stop offset="45%" stop-color="#93C5FD" />
          <stop offset="100%" stop-color="#2563EB" />
        </radialGradient>
      </defs>

      <!-- Layer 1: Soft Atmospheric Aura (only on full-size mascot) -->
      <ellipse
        v-if="!mini"
        class="rainy-aura"
        cx="70"
        cy="68"
        rx="58"
        ry="48"
        :fill="`url(#${ids.auraGrad})`"
      />

      <!-- Layer 2: Prayer Celestial Halo (behind cloud) -->
      <g v-if="!mini" class="fx-prayer-halo">
        <circle
          cx="70"
          cy="66"
          r="53"
          :fill="`url(#${ids.prayerHalo})`"
        />
        <circle
          cx="70"
          cy="66"
          r="49"
          fill="none"
          stroke="#93C5FD"
          stroke-opacity="0.52"
          stroke-width="1.2"
          stroke-dasharray="3 5"
          stroke-linecap="round"
        />
      </g>

      <!-- Layer 3: Velvety Floating Ground Shadow -->
      <ellipse
        v-if="!mini"
        class="rainy-shadow"
        cx="70"
        cy="117"
        rx="32"
        ry="6.5"
        :fill="`url(#${ids.shadowGrad})`"
      />

      <!-- Layer 4: Glassy Falling Raindrops (under cloud body) -->
      <g v-if="!mini" class="fx-rain">
        <g class="rain-drop drop-1">
          <path
            d="M 51 96.5 C 51 96.5 46.8 103.2 46.8 106.2 C 46.8 108.6 48.7 110.5 51 110.5 C 53.3 110.5 55.2 108.6 55.2 106.2 C 55.2 103.2 51 96.5 51 96.5 Z"
            :fill="`url(#${ids.rainDrop})`"
          />
          <ellipse cx="49.7" cy="105.4" rx="1.1" ry="2.1" fill="#FFFFFF" opacity="0.62" transform="rotate(-12 49.7 105.4)" />
        </g>
        <g class="rain-drop drop-2">
          <path
            d="M 70 98.5 C 70 98.5 65.8 105.2 65.8 108.2 C 65.8 110.6 67.7 112.5 70 112.5 C 72.3 112.5 74.2 110.6 74.2 108.2 C 74.2 105.2 70 98.5 70 98.5 Z"
            :fill="`url(#${ids.rainDrop})`"
          />
          <ellipse cx="68.7" cy="107.4" rx="1.1" ry="2.1" fill="#FFFFFF" opacity="0.62" transform="rotate(-12 68.7 107.4)" />
        </g>
        <g class="rain-drop drop-3">
          <path
            d="M 89 96.5 C 89 96.5 84.8 103.2 84.8 106.2 C 84.8 108.6 86.7 110.5 89 110.5 C 91.3 110.5 93.2 108.6 93.2 106.2 C 93.2 103.2 89 96.5 89 96.5 Z"
            :fill="`url(#${ids.rainDrop})`"
          />
          <ellipse cx="87.7" cy="105.4" rx="1.1" ry="2.1" fill="#FFFFFF" opacity="0.62" transform="rotate(-12 87.7 105.4)" />
        </g>
      </g>

      <!-- Layer 5: Sculpted Painterly Cloud Body + Airbrush Blush Only (No Eyes, No Mouth) -->
      <g class="rainy-body">
        <!-- Clipped Multi-Layer Volumetric Painting -->
        <g :clip-path="`url(#${ids.cloudClip})`">
          <!-- 5a. Rich 5-stop atmospheric base gradient -->
          <path :d="CLOUD_PATH" :fill="`url(#${ids.baseGrad})`" />

          <!-- 5b. Sculpted 3D cumulus puff lighting (painterly radial washes) -->
          <!-- Primary sunlit crown puff -->
          <ellipse
            cx="65"
            cy="48"
            rx="32"
            ry="25"
            :fill="`url(#${ids.sunBloom})`"
          />
          <!-- Left marshmallow shoulder puff -->
          <ellipse
            cx="36"
            cy="71"
            rx="21"
            ry="18"
            :fill="`url(#${ids.puffLight})`"
            opacity="0.64"
          />
          <!-- Right buoyant cloud puff -->
          <ellipse
            cx="101"
            cy="67"
            rx="22"
            ry="19"
            :fill="`url(#${ids.puffLight})`"
            opacity="0.56"
          />

          <!-- 5c. Organic curved cumulus crease wash (softly sculpts the right lobe valley) -->
          <path
            d="M 87 48 C 94 52, 96 60, 91 66"
            fill="none"
            style="stroke: var(--crease-tint)"
            stroke-width="6.5"
            stroke-linecap="round"
            opacity="0.22"
            :filter="`url(#${ids.softWash})`"
          />

          <!-- 5d. Painterly watercolor underbelly shadow -->
          <path
            d="M 14 78 C 34 86, 56 89, 76 86 C 95 83, 110 79, 126 74 L 126 104 L 14 104 Z"
            :fill="`url(#${ids.bellyShadow})`"
            :filter="`url(#${ids.softWash})`"
          />

          <!-- 5e. Fine-art reflected sky bounce light along the pillowy lower curve -->
          <path
            d="M 30 92.5 C 52 95.8, 88 95.8, 108 91.5"
            fill="none"
            :stroke="`url(#${ids.bounceLight})`"
            stroke-width="3.6"
            stroke-linecap="round"
            :filter="`url(#${ids.rimBlur})`"
          />

          <!-- 5f. Sunlit silk crown rim highlights (feathered luminous brush strokes) -->
          <path
            d="M 43 49 C 48 37, 61 32, 76 34.5"
            fill="none"
            style="stroke: var(--puff-sun)"
            stroke-width="4.4"
            stroke-linecap="round"
            opacity="0.90"
            :filter="`url(#${ids.rimBlur})`"
          />
          <path
            d="M 24 72 C 25 63.5, 31 58.5, 39 58.5"
            fill="none"
            style="stroke: var(--puff-sun)"
            stroke-width="3.4"
            stroke-linecap="round"
            opacity="0.74"
            :filter="`url(#${ids.rimBlur})`"
          />
          <path
            d="M 97 52.5 C 105.5 52.5, 113.5 57.5, 116.5 65.5"
            fill="none"
            style="stroke: var(--puff-highlight)"
            stroke-width="2.8"
            stroke-linecap="round"
            opacity="0.58"
            :filter="`url(#${ids.rimBlur})`"
          />

          <!-- 5g. Hand-Blended Watercolor Blush-On Cheeks (Soft dual-pass airbrush, warm on cool) -->
          <g class="rainy-blush-group">
            <!-- Left Cheek: Wide pastel watercolor diffusion + warm peach-rose core -->
            <ellipse
              class="blush-outer"
              cx="45.5"
              cy="74.5"
              rx="15.5"
              ry="9.4"
              :fill="`url(#${ids.blushOuter})`"
              :filter="`url(#${ids.blushBlur})`"
              transform="rotate(-5 45.5 74.5)"
            />
            <ellipse
              class="blush-core"
              cx="45.5"
              cy="74.5"
              rx="8.6"
              ry="5.1"
              :fill="`url(#${ids.blushCore})`"
              :filter="`url(#${ids.rimBlur})`"
              transform="rotate(-5 45.5 74.5)"
            />

            <!-- Right Cheek: Wide pastel watercolor diffusion + warm peach-rose core -->
            <ellipse
              class="blush-outer"
              cx="94.5"
              cy="74.5"
              rx="15.5"
              ry="9.4"
              :fill="`url(#${ids.blushOuter})`"
              :filter="`url(#${ids.blushBlur})`"
              transform="rotate(5 94.5 74.5)"
            />
            <ellipse
              class="blush-core"
              cx="94.5"
              cy="74.5"
              rx="8.6"
              ry="5.1"
              :fill="`url(#${ids.blushCore})`"
              :filter="`url(#${ids.rimBlur})`"
              transform="rotate(5 94.5 74.5)"
            />
          </g>
        </g>

        <!-- 5h. Delicate Luminous Painterly Rim Contour (replaces harsh cartoon border) -->
        <path
          class="cloud-rim"
          :d="CLOUD_PATH"
          fill="none"
          :stroke="`url(#${ids.rimStroke})`"
          stroke-width="1.45"
          stroke-linejoin="round"
        />

        <!-- Layer 6: Refined Artistic State Accents (no facial features) -->
        <g v-if="!mini" class="fx-group">
          <!-- Hot: Glassy sweat bead -->
          <g class="fx-layer fx-sweat">
            <path
              d="M 105.5 46 C 105.5 46 101.2 52 101.2 55 C 101.2 57.5 103.1 59.4 105.5 59.4 C 107.9 59.4 109.8 57.5 109.8 55 C 109.8 52 105.5 46 105.5 46 Z"
              :fill="`url(#${ids.sweatGrad})`"
              stroke="#FFFFFF"
              stroke-opacity="0.7"
              stroke-width="0.9"
            />
            <ellipse cx="104.2" cy="54.2" rx="1.15" ry="2.1" fill="#FFFFFF" opacity="0.82" transform="rotate(-14 104.2 54.2)" />
          </g>

          <!-- Charging: Sculpted sunlit golden spark bolt -->
          <g class="fx-layer fx-bolt">
            <path
              d="M 109 22 L 99.5 37.5 H 106 L 102 51 L 115 34 H 108 Z"
              :fill="`url(#${ids.boltGrad})`"
              stroke="#FFFFFF"
              stroke-opacity="0.78"
              stroke-width="1.1"
              stroke-linejoin="round"
            />
          </g>

          <!-- Low Battery: Sleek frosted minimalist indicator -->
          <g class="fx-layer fx-low-batt">
            <rect
              x="93"
              y="25"
              width="22.5"
              height="12.5"
              rx="3.2"
              fill="#FFFFFF"
              fill-opacity="0.92"
              stroke="#FB7185"
              stroke-width="1.5"
            />
            <rect x="116" y="28.6" width="2.8" height="5.2" rx="1.1" fill="#FB7185" />
            <rect x="95.8" y="27.8" width="5.4" height="6.8" rx="1.3" fill="#F43F5E" />
          </g>

          <!-- Prayer: Artisanal gold crescent moon & twinkling stars -->
          <g class="fx-layer fx-prayer">
            <path
              class="prayer-moon"
              d="M 108 21.5 A 10 10 0 1 0 118 35 A 7.6 7.6 0 1 1 108 21.5 Z"
              :fill="`url(#${ids.moonGrad})`"
              stroke="#FFFBEB"
              stroke-opacity="0.72"
              stroke-width="0.9"
              stroke-linejoin="round"
            />
            <path
              class="prayer-star star-1"
              d="M 93.5 24 L 94.8 27.3 L 98.1 28.6 L 94.8 29.9 L 93.5 33.2 L 92.2 29.9 L 88.9 28.6 L 92.2 27.3 Z"
              fill="#FDE68A"
            />
            <path
              class="prayer-star star-2"
              d="M 119 39.5 L 119.9 41.7 L 122.1 42.6 L 119.9 43.5 L 119 45.7 L 118.1 43.5 L 115.9 42.6 L 118.1 41.7 Z"
              fill="#FEF3C7"
            />
          </g>

          <!-- Thinking: 3 Luminous Floating Water-Pearl Orbs -->
          <g class="fx-layer fx-thinking">
            <circle class="think-dot dot-1" cx="96" cy="31" r="3.4" :fill="`url(#${ids.thinkOrb})`" />
            <circle class="think-dot dot-2" cx="106" cy="27.5" r="4.1" :fill="`url(#${ids.thinkOrb})`" />
            <circle class="think-dot dot-3" cx="116.5" cy="31.5" r="3.1" :fill="`url(#${ids.thinkOrb})`" />
          </g>
        </g>
      </g>
    </svg>
  </div>
</template>

<script setup>
import { computed, useId } from 'vue'

// Sculpted organic cumulus cloud silhouette (plush crown, balanced lobes, pillowy base)
const CLOUD_PATH =
  'M 37 95 C 23 95, 16 85.5, 18.5 73.5 C 20 63.5, 28 56.5, 37.5 56 C 39.5 40, 52.5 29.5, 68.5 29.5 C 82 29.5, 92.5 37.5, 96.5 48.5 C 109.5 48.5, 121 58.5, 121.5 72 C 122 85, 112 95, 98.5 95 C 88.5 96.6, 51.5 96.6, 37 95 Z'

const VALID_STATES = new Set([
  'normal',
  'rain',
  'hot',
  'low-battery',
  'charging',
  'prayer',
  'thinking',
])

const props = defineProps({
  state: {
    type: String,
    default: 'normal',
  },
  size: {
    type: [Number, String],
    default: 112,
  },
  interactive: {
    type: Boolean,
    default: true,
  },
  mini: {
    type: Boolean,
    default: false,
  },
})

const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '')

const ids = {
  cloudClip: `rc-clip-${uid}`,
  softWash: `rc-wash-${uid}`,
  blushBlur: `rc-blush-f-${uid}`,
  rimBlur: `rc-rim-f-${uid}`,
  baseGrad: `rc-base-${uid}`,
  sunBloom: `rc-sun-${uid}`,
  puffLight: `rc-puff-${uid}`,
  bellyShadow: `rc-belly-${uid}`,
  bounceLight: `rc-bounce-${uid}`,
  rimStroke: `rc-rim-${uid}`,
  blushOuter: `rc-blush-o-${uid}`,
  blushCore: `rc-blush-c-${uid}`,
  auraGrad: `rc-aura-${uid}`,
  shadowGrad: `rc-shd-${uid}`,
  prayerHalo: `rc-halo-${uid}`,
  rainDrop: `rc-drop-${uid}`,
  sweatGrad: `rc-sweat-${uid}`,
  boltGrad: `rc-bolt-${uid}`,
  moonGrad: `rc-moon-${uid}`,
  thinkOrb: `rc-orb-${uid}`,
}

const normalizedState = computed(() => {
  const s = (props.state || 'normal').toLowerCase()
  return VALID_STATES.has(s) ? s : 'normal'
})

const wrapperStyle = computed(() => {
  const px = typeof props.size === 'number' ? `${props.size}px` : props.size
  return {
    width: px,
    height: px,
  }
})
</script>

<style scoped>
.rainy-mascot {
  /* Default Artist Palette (Normal — Sunlit Morning Cumulus with Warm->Cool Shift) */
  --cloud-lit: #fffdf8;
  --cloud-top: #f2f9ff;
  --cloud-mid: #c6e6fd;
  --cloud-deep: #7fc3f7;
  --cloud-shadow: #5b9be4;
  --puff-sun: #fffef9;
  --puff-highlight: #f7fbff;
  --crease-tint: #6aa7e6;
  --belly-tint: #5692db;
  --bounce-tint: #eef7ff;
  --rim-top: #bae2fc;
  --rim-mid: #6ec4f8;
  --rim-bottom: #387ec4;
  --aura-inner: #bae6fd;
  --aura-outer: #7dd3fc;
  --shadow-tint: #254b7a;

  /* Hand-blended Warm Peach-Coral Blush */
  --blush-core: #ff7b98;
  --blush-mid: #ff9eb2;
  --blush-soft: #ffd1dc;
  --blush-opacity: 0.94;

  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  user-select: none;
  -webkit-user-drag: none;
}

.rainy-mascot.is-interactive {
  cursor: pointer;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.rainy-mascot.is-interactive:hover {
  transform: scale(1.055) translateY(-1px);
}

.rainy-mascot.is-interactive:active {
  cursor: grabbing;
  transform: scale(0.965);
}

.rainy-svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  display: block;
}

.rainy-blush-group {
  opacity: var(--blush-opacity);
  transition: opacity 0.32s ease;
}

/* ==========================================================================
   Painterly State Palette Matrix (7 Hand-Crafted Atmospheric Harmonies)
   ========================================================================== */

.rainy-mascot[data-state='normal'] {
  --cloud-lit: #fffdf8;
  --cloud-top: #f2f9ff;
  --cloud-mid: #c6e6fd;
  --cloud-deep: #7fc3f7;
  --cloud-shadow: #5b9be4;
  --puff-sun: #fffef9;
  --puff-highlight: #f7fbff;
  --crease-tint: #6aa7e6;
  --belly-tint: #5692db;
  --bounce-tint: #eef7ff;
  --rim-top: #bae2fc;
  --rim-mid: #6ec4f8;
  --rim-bottom: #387ec4;
  --aura-inner: #bae6fd;
  --aura-outer: #7dd3fc;
  --shadow-tint: #254b7a;
  --blush-core: #ff7b98;
  --blush-mid: #ff9eb2;
  --blush-soft: #ffd1dc;
  --blush-opacity: 0.94;
}

.rainy-mascot[data-state='rain'] {
  --cloud-lit: #f4f8fc;
  --cloud-top: #dce9f7;
  --cloud-mid: #a3c8ec;
  --cloud-deep: #6298d4;
  --cloud-shadow: #4271b3;
  --puff-sun: #f8fbff;
  --puff-highlight: #e3f0fc;
  --crease-tint: #4e7ebd;
  --belly-tint: #3962a1;
  --bounce-tint: #bfdbfe;
  --rim-top: #eff6ff;
  --rim-mid: #60a5fa;
  --rim-bottom: #2b5797;
  --aura-inner: #93c5fd;
  --aura-outer: #3b82f6;
  --shadow-tint: #1e3a6e;
  --blush-core: #f48ca6;
  --blush-mid: #f9a8bd;
  --blush-soft: #fbcfe8;
  --blush-opacity: 0.78;
}

.rainy-mascot[data-state='hot'] {
  --cloud-lit: #fff6ed;
  --cloud-top: #f5e2d6;
  --cloud-mid: #d3b2b8;
  --cloud-deep: #9c88a1;
  --cloud-shadow: #726a87;
  --puff-sun: #fff7ed;
  --puff-highlight: #ffedd5;
  --crease-tint: #9d7b8c;
  --belly-tint: #b86b5e;
  --bounce-tint: #fed7aa;
  --rim-top: #ffedd5;
  --rim-mid: #fb923c;
  --rim-bottom: #ea580c;
  --aura-inner: #fdba74;
  --aura-outer: #fb7185;
  --shadow-tint: #6b342b;
  --blush-core: #f43f5e;
  --blush-mid: #fb7185;
  --blush-soft: #fda4af;
  --blush-opacity: 1;
}

.rainy-mascot[data-state='low-battery'] {
  --cloud-lit: #fafbfc;
  --cloud-top: #e8edf4;
  --cloud-mid: #c5cfde;
  --cloud-deep: #99a7bd;
  --cloud-shadow: #75849c;
  --puff-sun: #ffffff;
  --puff-highlight: #eef2f7;
  --crease-tint: #8291a8;
  --belly-tint: #6b7a91;
  --bounce-tint: #e2e8f0;
  --rim-top: #f8fafc;
  --rim-mid: #fca5a5;
  --rim-bottom: #ef4444;
  --aura-inner: #fecaca;
  --aura-outer: #cbd5e1;
  --shadow-tint: #334155;
  --blush-core: #f59ead;
  --blush-mid: #fbc1cb;
  --blush-soft: #ffe4e6;
  --blush-opacity: 0.48;
}

.rainy-mascot[data-state='charging'] {
  --cloud-lit: #fffef5;
  --cloud-top: #f2fbff;
  --cloud-mid: #bae6fd;
  --cloud-deep: #6cc5f5;
  --cloud-shadow: #429de0;
  --puff-sun: #fffbeb;
  --puff-highlight: #fef9c3;
  --crease-tint: #5eaee3;
  --belly-tint: #3c8fd1;
  --bounce-tint: #fef08a;
  --rim-top: #fef9c3;
  --rim-mid: #facc15;
  --rim-bottom: #38bdf8;
  --aura-inner: #fde68a;
  --aura-outer: #7dd3fc;
  --shadow-tint: #23557a;
  --blush-core: #ff7597;
  --blush-mid: #fda4af;
  --blush-soft: #fecdd3;
  --blush-opacity: 0.96;
}

.rainy-mascot[data-state='prayer'] {
  --cloud-lit: #fffefc;
  --cloud-top: #f4f9ff;
  --cloud-mid: #d3e7fe;
  --cloud-deep: #95bef7;
  --cloud-shadow: #7299df;
  --puff-sun: #fffdf7;
  --puff-highlight: #eef6ff;
  --crease-tint: #7ea3e0;
  --belly-tint: #6688cf;
  --bounce-tint: #fef3c7;
  --rim-top: #fefce8;
  --rim-mid: #93c5fd;
  --rim-bottom: #6384d1;
  --aura-inner: #dbeafe;
  --aura-outer: #93c5fd;
  --shadow-tint: #2c4678;
  --blush-core: #ff85a2;
  --blush-mid: #fda4af;
  --blush-soft: #ffe4e6;
  --blush-opacity: 0.94;
}

.rainy-mascot[data-state='thinking'] {
  --cloud-lit: #ffffff;
  --cloud-top: #eff6ff;
  --cloud-mid: #bfdbfe;
  --cloud-deep: #76aef9;
  --cloud-shadow: #477ee0;
  --puff-sun: #ffffff;
  --puff-highlight: #e8f2ff;
  --crease-tint: #5d92e6;
  --belly-tint: #3c6fcf;
  --bounce-tint: #dbeafe;
  --rim-top: #ffffff;
  --rim-mid: #60a5fa;
  --rim-bottom: #2563eb;
  --aura-inner: #93c5fd;
  --aura-outer: #60a5fa;
  --shadow-tint: #1e3a8a;
  --blush-core: #f47fa6;
  --blush-mid: #f9a8c4;
  --blush-soft: #fce7f3;
  --blush-opacity: 0.88;
}

/* ==========================================================================
   Body, Aura & Shadow Animations
   ========================================================================== */

.rainy-body {
  transform-origin: 70px 68px;
  animation: floatBob 3.6s ease-in-out infinite;
}

.rainy-aura {
  transform-origin: 70px 68px;
  animation: auraBreath 3.6s ease-in-out infinite;
}

.rainy-shadow {
  transform-origin: 70px 117px;
  animation: shadowPulse 3.6s ease-in-out infinite;
}

.rainy-mascot[data-state='hot'] .rainy-body {
  animation: overheatShake 0.48s ease-in-out infinite;
}

.rainy-mascot[data-state='hot'] .rainy-shadow {
  animation: shadowPulse 0.95s ease-in-out infinite;
}

.rainy-mascot[data-state='low-battery'] .rainy-body {
  animation: floatBob 5.6s ease-in-out infinite;
}

.rainy-mascot[data-state='low-battery'] .rainy-shadow {
  animation: shadowPulse 5.6s ease-in-out infinite;
}

.rainy-mascot[data-state='thinking'] .rainy-body {
  animation: thinkBreath 1.6s ease-in-out infinite;
}

.rainy-mascot[data-state='thinking'] .rainy-shadow {
  animation: shadowPulse 1.6s ease-in-out infinite;
}

.rainy-mascot.is-mini .rainy-body {
  animation: none;
}

.rainy-mascot:not(.is-mini) .rainy-body {
  /* Ethereal airy translucency on desktop mascot while staying bright on hover */
  opacity: 0.90;
  transition: opacity 0.24s ease;
}

.rainy-mascot.is-interactive:not(.is-mini):hover .rainy-body {
  opacity: 0.98;
}

/* ==========================================================================
   FX Layers Visibility & Keyframes
   ========================================================================== */

.fx-prayer-halo,
.fx-rain,
.fx-layer {
  opacity: 0;
  transition: opacity 0.3s ease;
  pointer-events: none;
}

.rainy-mascot[data-state='prayer'] .fx-prayer-halo {
  opacity: 1;
  transform-origin: 70px 66px;
  animation: haloPulse 3.4s ease-in-out infinite;
}

.rainy-mascot[data-state='rain'] .fx-rain {
  opacity: 1;
}

.rain-drop {
  opacity: 0;
}

.rainy-mascot[data-state='rain'] .rain-drop {
  animation: rainFall 1.1s linear infinite;
}

.rainy-mascot[data-state='rain'] .drop-1 {
  animation-delay: 0s;
}

.rainy-mascot[data-state='rain'] .drop-2 {
  animation-delay: 0.36s;
}

.rainy-mascot[data-state='rain'] .drop-3 {
  animation-delay: 0.72s;
}

.rainy-mascot[data-state='hot'] .fx-sweat {
  opacity: 1;
  animation: sweatDrop 1.3s ease-in infinite;
}

.rainy-mascot[data-state='charging'] .fx-bolt {
  opacity: 1;
  transform-origin: 107px 36px;
  animation: boltBounce 1.6s ease-in-out infinite;
}

.rainy-mascot[data-state='low-battery'] .fx-low-batt {
  opacity: 1;
  animation: lowBattBlink 1.25s ease-in-out infinite;
}

.rainy-mascot[data-state='prayer'] .fx-prayer {
  opacity: 1;
}

.rainy-mascot[data-state='prayer'] .prayer-star {
  transform-box: fill-box;
  transform-origin: center;
  animation: starTwinkle 2.4s ease-in-out infinite;
}

.rainy-mascot[data-state='prayer'] .star-2 {
  animation-delay: 0.95s;
}

.rainy-mascot[data-state='thinking'] .fx-thinking {
  opacity: 1;
}

.rainy-mascot[data-state='thinking'] .think-dot {
  animation: thinkBounce 1.2s ease-in-out infinite;
}

.rainy-mascot[data-state='thinking'] .dot-1 {
  animation-delay: 0s;
}

.rainy-mascot[data-state='thinking'] .dot-2 {
  animation-delay: 0.2s;
}

.rainy-mascot[data-state='thinking'] .dot-3 {
  animation-delay: 0.4s;
}

/* ==========================================================================
   Keyframes
   ========================================================================== */

@keyframes floatBob {
  0%,
  100% {
    transform: translateY(0px);
  }
  50% {
    transform: translateY(-5.5px);
  }
}

@keyframes auraBreath {
  0%,
  100% {
    transform: scale(0.98);
    opacity: 0.85;
  }
  50% {
    transform: scale(1.04);
    opacity: 1;
  }
}

@keyframes shadowPulse {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.92;
  }
  50% {
    transform: scale(0.84);
    opacity: 0.56;
  }
}

@keyframes overheatShake {
  0%,
  100% {
    transform: translate(0px, 0px);
  }
  25% {
    transform: translate(-1.6px, -0.9px);
  }
  50% {
    transform: translate(1.6px, 0.7px);
  }
  75% {
    transform: translate(-1.1px, 0.9px);
  }
}

@keyframes thinkBreath {
  0%,
  100% {
    transform: translateY(0px) scale(1);
  }
  50% {
    transform: translateY(-3px) scale(1.035);
  }
}

@keyframes rainFall {
  0% {
    transform: translateY(-4px);
    opacity: 0;
  }
  20% {
    opacity: 0.95;
  }
  80% {
    opacity: 0.85;
  }
  100% {
    transform: translateY(15px);
    opacity: 0;
  }
}

@keyframes sweatDrop {
  0% {
    transform: translateY(-3px);
    opacity: 0;
  }
  25% {
    opacity: 1;
  }
  85% {
    opacity: 0.9;
  }
  100% {
    transform: translateY(10px);
    opacity: 0;
  }
}

@keyframes boltBounce {
  0%,
  100% {
    transform: translateY(0px) scale(1);
  }
  50% {
    transform: translateY(-3.5px) scale(1.07);
  }
}

@keyframes lowBattBlink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.32;
  }
}

@keyframes haloPulse {
  0%,
  100% {
    transform: scale(0.96);
    opacity: 0.76;
  }
  50% {
    transform: scale(1.05);
    opacity: 1;
  }
}

@keyframes starTwinkle {
  0%,
  100% {
    transform: scale(0.84) rotate(0deg);
    opacity: 0.65;
  }
  50% {
    transform: scale(1.16) rotate(16deg);
    opacity: 1;
  }
}

@keyframes thinkBounce {
  0%,
  100% {
    transform: translateY(0px);
    opacity: 0.72;
  }
  50% {
    transform: translateY(-4.5px);
    opacity: 1;
  }
}
</style>
