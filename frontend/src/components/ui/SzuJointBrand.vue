<script setup>
import { computed } from 'vue'
import { LOGO_PATHS, SZU_BRAND } from '../../utils/brandMeta'

const props = defineProps({
  variant: { type: String, default: 'light' },
  size: { type: String, default: 'md' },
  showText: { type: Boolean, default: true },
  fullUniversityLogo: { type: Boolean, default: false },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
})

const isOnDark = computed(() => props.variant === 'on-dark')

const szuSrc = computed(() => {
  if (props.fullUniversityLogo) {
    return isOnDark.value ? LOGO_PATHS.szuLogoWhite : LOGO_PATHS.szuLogo
  }
  return isOnDark.value ? LOGO_PATHS.szuEmblemWhite : LOGO_PATHS.szuEmblem
})

const aiSrc = computed(() => LOGO_PATHS.aiEmblem)
const bdscSrc = computed(() => LOGO_PATHS.bdscEmblem)

const mainTitleText = computed(() => {
  if (props.title) return props.title
  if (props.fullUniversityLogo) return SZU_BRAND.school
  return `${SZU_BRAND.university} · ${SZU_BRAND.school}`
})

const subTitleText = computed(() => props.subtitle || SZU_BRAND.lab)
</script>

<template>
  <div
    class="szu-joint-brand"
    :class="[`is-${variant}`, `is-${size}`, { 'has-full-szu': fullUniversityLogo }]"
  >
    <div
      class="crest-trio"
      aria-label="深圳大学、人工智能学院与大数据系统计算技术国家工程实验室联合徽标"
    >
      <span
        class="crest-slot is-szu"
        :class="{ 'is-wordmark': fullUniversityLogo }"
        :title="fullUniversityLogo ? `${SZU_BRAND.university}校徽与校名` : SZU_BRAND.university"
      >
        <img
          :src="szuSrc"
          :alt="fullUniversityLogo ? '深圳大学校徽与校名' : '深圳大学校徽'"
          class="crest-img"
          decoding="async"
        />
      </span>
      <span class="crest-sep" aria-hidden="true" />
      <span class="crest-slot is-ai" title="深圳大学人工智能学院">
        <img
          :src="aiSrc"
          alt="深圳大学人工智能学院院徽"
          class="crest-img is-round-emblem"
          decoding="async"
        />
      </span>
      <span class="crest-slot is-bdsc" title="大数据系统计算技术国家工程实验室">
        <img
          :src="bdscSrc"
          alt="大数据系统计算技术国家工程实验室徽标"
          class="crest-img is-round-emblem"
          decoding="async"
        />
      </span>
    </div>

    <div v-if="showText" class="brand-copy">
      <span class="brand-line-main" :title="mainTitleText">{{ mainTitleText }}</span>
      <span class="brand-line-sub" :title="subTitleText">{{ subTitleText }}</span>
    </div>
  </div>
</template>

<style scoped>
.szu-joint-brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  max-width: 100%;
  border-radius: var(--radius-none);
}

.crest-trio {
  display: inline-flex;
  align-items: center;
  gap: var(--crest-gap, 8px);
  flex-shrink: 0;
}

.is-xl .crest-trio {
  gap: var(--crest-gap, 10px);
}

.crest-slot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background-color: transparent;
}

.crest-slot.is-ai,
.crest-slot.is-bdsc {
  border-radius: 50%;
  overflow: hidden;
  padding: 0;
  border: none;
}

.crest-img {
  display: block;
  width: auto;
  height: var(--crest-h, 34px);
  object-fit: contain;
}

.crest-img.is-round-emblem {
  width: var(--crest-h, 34px);
  height: var(--crest-h, 34px);
  border-radius: 50%;
}

.is-sm .crest-img { height: var(--crest-h, 28px); }
.is-sm .crest-img.is-round-emblem { width: var(--crest-h, 28px); height: var(--crest-h, 28px); }
.is-sm .crest-slot.is-wordmark .crest-img { height: var(--crest-word-h, 30px); }

.is-md .crest-img { height: var(--crest-h, 36px); }
.is-md .crest-img.is-round-emblem { width: var(--crest-h, 36px); height: var(--crest-h, 36px); }
.is-md .crest-slot.is-wordmark .crest-img { height: var(--crest-word-h, 38px); }

.is-lg .crest-img { height: var(--crest-h, 40px); }
.is-lg .crest-img.is-round-emblem { width: var(--crest-h, 40px); height: var(--crest-h, 40px); }
.is-lg .crest-slot.is-wordmark .crest-img { height: var(--crest-word-h, 42px); }

.is-xl { gap: 12px; }
.is-xl .crest-img { height: var(--crest-h, 44px); }
.is-xl .crest-img.is-round-emblem { width: var(--crest-h, 44px); height: var(--crest-h, 44px); }
.is-xl .crest-slot.is-wordmark .crest-img { height: var(--crest-word-h, 45px); }

.is-on-dark .crest-slot.is-ai,
.is-on-dark .crest-slot.is-bdsc {
  background-color: transparent;
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.34);
}

.crest-sep {
  width: 1px;
  height: var(--crest-sep-h, 22px);
  background-color: var(--tech-blue-border);
  flex-shrink: 0;
}

.is-xl .crest-sep {
  height: var(--crest-sep-h, 28px);
  margin: 0 1px;
}

.is-on-dark .crest-sep {
  background-color: rgba(255, 255, 255, 0.28);
}

.is-print .crest-sep {
  background-color: var(--ink-primary);
}

.brand-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1 1 auto;
  min-width: 0;
  line-height: 1.24;
}

.brand-line-main {
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.01em;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-line-sub {
  font-size: 12px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.is-sm .brand-line-main { font-size: 13px; }
.is-sm .brand-line-sub { font-size: 11.5px; }

.is-lg .brand-line-main,
.is-xl .brand-line-main {
  font-size: 14.5px;
  letter-spacing: 0.02em;
}

.is-lg .brand-line-sub,
.is-xl .brand-line-sub {
  font-size: 12px;
}

.is-on-dark .brand-line-main { color: #FFFFFF; }
.is-on-dark .brand-line-sub { color: #E8CFA0; }

.is-print .brand-line-main { color: #000000; }
.is-print .brand-line-sub { color: #222222; }
</style>
