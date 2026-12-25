<script setup>
import { ref, onBeforeUnmount } from 'vue'
import { LOGO_PATHS } from '../utils/brandMeta'
import ConchSpiralGallery from '../components/welcome/ConchSpiralGallery.vue'
import WelcomeAuthPanel from '../components/welcome/WelcomeAuthPanel.vue'

const emit = defineEmits(['login-success'])

const stage = ref('welcome')
const enterLoginBtnRef = ref(null)
const authPanelRef = ref(null)

let isUnmounted = false
let pendingFocusTarget = ''

function goToLoginStage() {
  pendingFocusTarget = 'login'
  stage.value = 'login'
}

function backToWelcomeStage() {
  pendingFocusTarget = 'welcome'
  stage.value = 'welcome'
}

function handleStageEntered() {
  if (isUnmounted) return
  if (pendingFocusTarget === 'login') authPanelRef.value?.focusInitialInput()
  else if (pendingFocusTarget === 'welcome') enterLoginBtnRef.value?.focus({ preventScroll: true })
  pendingFocusTarget = ''
}

function handleLoginSuccess(user) {
  emit('login-success', user)
}

onBeforeUnmount(() => {
  isUnmounted = true
})
</script>

<template>
  <div class="welcome-portal">
    <Transition name="portal-stage" mode="out-in" @after-enter="handleStageEntered">
      <div v-if="stage === 'welcome'" key="stage-welcome" class="portal-welcome-view">
        <section class="welcome-fullred-stage" aria-labelledby="portal-welcome-heading">
          <div class="welcome-split-frame">
            <span class="corner-tick is-tl" aria-hidden="true" />
            <span class="corner-tick is-tr" aria-hidden="true" />
            <span class="corner-tick is-bl" aria-hidden="true" />
            <span class="corner-tick is-br" aria-hidden="true" />

            <div class="welcome-left-col">
              <header
                class="joint-logo-stack"
                aria-label="深圳大学、深圳大学人工智能学院与大数据系统计算技术国家工程实验室官方联合标识"
              >
                <div class="logo-primary-row">
                  <img
                    :src="LOGO_PATHS.szuLogoWhite"
                    alt="深圳大学校徽与校名"
                    class="hero-szu-wordmark"
                    decoding="async"
                  />
                </div>

                <div class="logo-partners-row">
                  <div class="partner-badge">
                    <img
                      :src="LOGO_PATHS.aiEmblem"
                      alt="深圳大学人工智能学院透明院徽"
                      class="partner-cutout-emblem is-ai"
                      decoding="async"
                    />
                    <div class="partner-text">
                      <span class="partner-cn">深圳大学人工智能学院</span>
                      <span class="partner-en">School of Artificial Intelligence</span>
                    </div>
                  </div>

                  <div class="partner-badge">
                    <img
                      :src="LOGO_PATHS.bdscEmblem"
                      alt="大数据系统计算技术国家工程实验室透明徽标"
                      class="partner-cutout-emblem is-bdsc"
                      decoding="async"
                    />
                    <div class="partner-text">
                      <span class="partner-cn">大数据系统计算技术国家工程实验室</span>
                      <span class="partner-en">
                        National Engineering Lab for Big Data System Computing
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              <div class="hero-copy-block">
                <h1 id="portal-welcome-heading" class="hero-main-title">
                  <span class="title-line">人工智能（IEEE荣誉班）</span>
                  <span class="title-line">班级事务与活动管理平台</span>
                </h1>
              </div>

              <div class="hero-action-bar">
                <button
                  ref="enterLoginBtnRef"
                  type="button"
                  class="hero-primary-cta"
                  @click="goToLoginStage"
                >
                  <span>进入统一身份登录</span>
                  <span class="hero-cta-arrow" aria-hidden="true">→</span>
                </button>
              </div>
            </div>

            <div class="welcome-right-col">
              <ConchSpiralGallery />
            </div>
          </div>
        </section>
      </div>

      <WelcomeAuthPanel
        v-else
        key="stage-login"
        ref="authPanelRef"
        @back="backToWelcomeStage"
        @login-success="handleLoginSuccess"
      />
    </Transition>
  </div>
</template>

<style scoped>
@keyframes heroStageReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 14px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

@keyframes cornerBracketReveal {
  from {
    opacity: 0;
    transform: scale(0.84);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

.welcome-portal {
  min-height: 100vh;
  min-height: 100dvh;
  background-color: #560825;
  color: var(--ink-primary);
  display: flex;
  flex-direction: column;
}

.portal-welcome-view {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
}

.portal-stage-enter-active {
  transition:
    opacity 380ms var(--ease-out-expo),
    transform 420ms var(--ease-out-expo);
}

.portal-stage-leave-active {
  transition:
    opacity 200ms var(--ease-in-fast),
    transform 220ms var(--ease-editorial);
}

.portal-stage-enter-from {
  opacity: 0;
  transform: translate3d(0, 10px, 0);
}

.portal-stage-leave-to {
  opacity: 0;
  transform: translate3d(0, -10px, 0);
}

.welcome-fullred-stage {
  position: relative;
  isolation: isolate;
  flex: 1;
  min-height: 100vh;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background-color: #520823;
  background-image: linear-gradient(142deg, #6B0B2F 0%, #520823 52%, #3B0519 100%);
  color: var(--ink-on-brand);
  padding: clamp(16px, 2.4vh, 28px) clamp(20px, 3vw, 44px);
  overflow: hidden;
}

.welcome-fullred-stage::before {
  content: '';
  position: absolute;
  inset: clamp(8px, 1.2vh, 14px) clamp(10px, 1.5vw, 22px);
  border: 1px solid rgba(216, 188, 134, 0.14);
  pointer-events: none;
  z-index: 0;
}

.welcome-split-frame {
  position: relative;
  z-index: 1;
  flex: 1;
  width: 100%;
  max-width: 1560px;
  margin: auto;
  padding: clamp(32px, 4.5vh, 56px) clamp(32px, 4.4vw, 72px);
  border: 1px solid rgba(216, 188, 134, 0.24);
  background-color: rgba(42, 4, 18, 0.28);
  box-shadow:
    inset 0 1px 0 rgba(232, 206, 158, 0.14),
    inset 0 -1px 0 rgba(216, 188, 134, 0.08),
    0 28px 64px -24px rgba(18, 2, 8, 0.56);
  display: grid;
  grid-template-columns: minmax(0, 0.92fr) minmax(0, 1.08fr);
  align-items: center;
  gap: clamp(28px, 4vw, 64px);
}

.corner-tick {
  position: absolute;
  width: 18px;
  height: 18px;
  pointer-events: none;
  animation: cornerBracketReveal 480ms var(--ease-out-expo) both;
}

.corner-tick::after {
  content: '';
  position: absolute;
  width: 6px;
  height: 6px;
}

.corner-tick.is-tl {
  top: -1px;
  left: -1px;
  transform-origin: top left;
  border-top: 1.5px solid rgba(216, 188, 134, 0.82);
  border-left: 1.5px solid rgba(216, 188, 134, 0.82);
}

.corner-tick.is-tl::after {
  top: 4px;
  left: 4px;
  border-top: 1px solid rgba(216, 188, 134, 0.36);
  border-left: 1px solid rgba(216, 188, 134, 0.36);
}

.corner-tick.is-tr {
  top: -1px;
  right: -1px;
  transform-origin: top right;
  border-top: 1.5px solid rgba(216, 188, 134, 0.82);
  border-right: 1.5px solid rgba(216, 188, 134, 0.82);
}

.corner-tick.is-tr::after {
  top: 4px;
  right: 4px;
  border-top: 1px solid rgba(216, 188, 134, 0.36);
  border-right: 1px solid rgba(216, 188, 134, 0.36);
}

.corner-tick.is-bl {
  bottom: -1px;
  left: -1px;
  transform-origin: bottom left;
  border-bottom: 1.5px solid rgba(216, 188, 134, 0.82);
  border-left: 1.5px solid rgba(216, 188, 134, 0.82);
}

.corner-tick.is-bl::after {
  bottom: 4px;
  left: 4px;
  border-bottom: 1px solid rgba(216, 188, 134, 0.36);
  border-left: 1px solid rgba(216, 188, 134, 0.36);
}

.corner-tick.is-br {
  bottom: -1px;
  right: -1px;
  transform-origin: bottom right;
  border-bottom: 1.5px solid rgba(216, 188, 134, 0.82);
  border-right: 1.5px solid rgba(216, 188, 134, 0.82);
}

.corner-tick.is-br::after {
  bottom: 4px;
  right: 4px;
  border-bottom: 1px solid rgba(216, 188, 134, 0.36);
  border-right: 1px solid rgba(216, 188, 134, 0.36);
}

.welcome-left-col {
  display: flex;
  flex-direction: column;
  gap: clamp(28px, 4vh, 44px);
  min-width: 0;
}

.joint-logo-stack {
  display: flex;
  flex-direction: column;
  gap: 22px;
  padding-bottom: clamp(22px, 3vh, 32px);
  border-bottom: 1px solid rgba(216, 188, 134, 0.24);
  animation: heroStageReveal 540ms var(--ease-out-expo) 50ms both;
}

.logo-primary-row {
  display: flex;
  align-items: center;
}

.hero-szu-wordmark {
  display: block;
  height: clamp(58px, 7vh, 78px);
  width: auto;
  object-fit: contain;
}

.logo-partners-row {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 16px;
}

.partner-badge {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.partner-cutout-emblem {
  display: block;
  width: clamp(56px, 6.2vh, 66px);
  height: clamp(56px, 6.2vh, 66px);
  object-fit: contain;
  flex-shrink: 0;
  background: transparent;
  border: none;
  padding: 0;
  filter: none;
}

.partner-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.partner-cn {
  font-size: clamp(16px, 1.35vw, 20px);
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--ink-on-brand);
  line-height: 1.25;
}

.partner-en {
  font-size: clamp(11.5px, 0.9vw, 13px);
  color: rgba(250, 251, 253, 0.76);
  line-height: 1.25;
}

.hero-copy-block {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-main-title {
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-family: var(--font-display);
  font-size: clamp(28px, 2.85vw, 44px);
  font-weight: 700;
  line-height: 1.22;
  letter-spacing: 0.01em;
  color: #FFFFFF;
}

.title-line {
  display: block;
  animation: heroStageReveal 540ms var(--ease-out-expo) 120ms both;
}

@media (min-width: 960px) {
  .title-line {
    white-space: nowrap;
  }
}

.title-line:nth-child(2) {
  animation-delay: 170ms;
}

.hero-action-bar {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  padding-top: 4px;
  animation: heroStageReveal 540ms var(--ease-out-expo) 220ms both;
}

.hero-primary-cta {
  position: relative;
  overflow: hidden;
  isolation: isolate;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  height: 56px;
  padding: 0 38px;
  background-color: #FFFFFF;
  color: var(--accent);
  border: 1px solid rgba(216, 188, 134, 0.58);
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.02em;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 8px 24px -6px rgba(24, 4, 12, 0.44);
  transition:
    background-color 220ms var(--ease-editorial),
    color 220ms var(--ease-editorial),
    border-color 220ms var(--ease-editorial),
    transform 240ms var(--ease-out-expo),
    box-shadow 260ms var(--ease-out-expo);
}

.hero-primary-cta::after {
  content: '';
  position: absolute;
  top: -20%;
  bottom: -20%;
  left: -48%;
  width: 44%;
  background: linear-gradient(
    108deg,
    rgba(255, 255, 255, 0) 0%,
    rgba(255, 252, 244, 0.56) 46%,
    rgba(216, 188, 134, 0.24) 64%,
    rgba(255, 255, 255, 0) 100%
  );
  transform: translate3d(-165%, 0, 0) skewX(-22deg);
  transition: transform 0ms linear;
  pointer-events: none;
}

.hero-primary-cta:hover {
  background-color: var(--brass-soft);
  color: #560825;
  border-color: var(--brass-bright);
  transform: translate3d(0, -2px, 0);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 14px 32px -8px rgba(20, 3, 10, 0.56),
    0 0 0 1px rgba(216, 188, 134, 0.36);
}

.hero-primary-cta:hover::after {
  transform: translate3d(420%, 0, 0) skewX(-22deg);
  transition: transform 640ms var(--ease-out-expo);
}

.hero-primary-cta:active {
  transform: translate3d(0, 0, 0) scale(0.976);
  box-shadow:
    inset 0 1px 2px rgba(24, 4, 12, 0.16),
    0 6px 16px -6px rgba(24, 4, 12, 0.44);
}

.hero-primary-cta:focus-visible {
  outline: 2px solid #D8BC86;
  outline-offset: 3px;
}

.hero-cta-arrow {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 18px;
  transition: transform 280ms var(--ease-out-expo);
}

.hero-primary-cta:hover .hero-cta-arrow {
  transform: translate3d(6px, 0, 0);
}

.hero-primary-cta:active .hero-cta-arrow {
  transform: translate3d(3px, 0, 0);
}

.welcome-right-col {
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  animation: heroStageReveal 620ms var(--ease-out-expo) 160ms both;
}

@media (max-width: 1280px) {
  .welcome-fullred-stage {
    padding: clamp(14px, 2vh, 22px) clamp(18px, 2.4vw, 32px);
  }

  .welcome-split-frame {
    padding: clamp(24px, 3.2vh, 36px) clamp(24px, 3vw, 40px);
    gap: clamp(24px, 3vw, 40px);
  }

  .welcome-left-col {
    gap: clamp(20px, 2.8vh, 30px);
  }

  .joint-logo-stack {
    gap: 16px;
    padding-bottom: clamp(16px, 2.2vh, 22px);
  }

  .hero-szu-wordmark {
    height: clamp(50px, 6.2vh, 64px);
  }

  .logo-partners-row,
  .partner-badge {
    gap: 12px;
  }

  .partner-cutout-emblem {
    width: clamp(48px, 5.4vh, 56px);
    height: clamp(48px, 5.4vh, 56px);
  }

  .partner-cn {
    font-size: clamp(15px, 1.3vw, 17px);
  }

  .partner-en {
    font-size: 11.5px;
  }

  .hero-main-title {
    font-size: clamp(28px, 2.85vw, 38px);
    gap: 8px;
  }

  .hero-primary-cta {
    height: 50px;
    padding: 0 32px;
    font-size: 16px;
    gap: 12px;
  }
}

@media (max-width: 1024px) {
  .welcome-fullred-stage {
    overflow: visible;
  }

  .welcome-split-frame {
    grid-template-columns: 1fr;
    padding: 28px 26px;
    gap: 28px;
  }

  .hero-main-title {
    font-size: clamp(28px, 4.4vw, 38px);
  }
}

@media (max-width: 600px) {
  .welcome-fullred-stage {
    padding: 12px 14px;
  }

  .welcome-split-frame {
    padding: 22px 18px;
    gap: 22px;
  }

  .hero-szu-wordmark {
    height: 46px;
  }

  .partner-cutout-emblem {
    width: 44px;
    height: 44px;
  }

  .partner-cn {
    font-size: 14.5px;
  }

  .partner-en {
    font-size: 11.5px;
  }

  .hero-main-title {
    font-size: 26px;
    gap: 6px;
  }

  .hero-primary-cta {
    width: 100%;
    height: 48px;
    padding: 0 24px;
    font-size: 15px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .corner-tick,
  .joint-logo-stack,
  .title-line,
  .hero-action-bar,
  .welcome-right-col {
    animation: none !important;
  }

  .portal-stage-enter-active,
  .portal-stage-leave-active,
  .hero-primary-cta,
  .hero-primary-cta::after,
  .hero-cta-arrow {
    transition: none !important;
  }

  .hero-primary-cta::after {
    display: none;
  }

  .hero-primary-cta:hover,
  .hero-primary-cta:active,
  .hero-primary-cta:hover .hero-cta-arrow,
  .hero-primary-cta:active .hero-cta-arrow {
    transform: none;
  }
}
</style>
