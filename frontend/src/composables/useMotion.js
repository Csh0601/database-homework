import {
  ref,
  unref,
  computed,
  watch,
  nextTick,
  onMounted,
  onBeforeUnmount,
  onScopeDispose,
  getCurrentInstance,
  getCurrentScope,
} from 'vue'

export const MOTION_EASE = Object.freeze({
  enter: 'cubic-bezier(0.22, 1, 0.36, 1)',
  glide: 'cubic-bezier(0.16, 1, 0.3, 1)',
  leave: 'cubic-bezier(0.4, 0, 1, 1)',
})

export const MOTION_DURATION = Object.freeze({
  enter: 200,
  leave: 150,
  glide: 200,
  countUp: 420,
})

export function prefersReducedMotion() {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export function getMotionDuration(durationMs) {
  return prefersReducedMotion() ? 0 : Math.max(0, Number(durationMs) || 0)
}

function easeOutQuint(progress) {
  if (progress >= 1) return 1
  if (progress <= 0) return 0
  return 1 - Math.pow(1 - progress, 5)
}

function getNow() {
  return typeof performance !== 'undefined' && typeof performance.now === 'function'
    ? performance.now()
    : Date.now()
}

export function useCountUp(getterFn, options = {}) {
  const { duration = 460, decimals = 0 } = options

  const readTarget = () => {
    const raw = typeof getterFn === 'function' ? getterFn() : unref(getterFn)
    const num = Number(raw)
    return Number.isFinite(num) ? num : 0
  }

  const formatValue = (val) => {
    const formatted = decimals <= 0 ? Math.round(val) : Number(val.toFixed(decimals))
    return Object.is(formatted, -0) ? 0 : formatted
  }

  const initial = readTarget()
  const displayValue = ref(formatValue(initial))

  let rafId = 0
  let currentRaw = initial
  let pendingTarget = initial
  let isUnmounted = false

  const cancelAnim = () => {
    if (rafId && typeof window !== 'undefined') {
      window.cancelAnimationFrame(rafId)
      rafId = 0
    }
  }

  const animateTo = (target, forceRestart = false) => {
    if (isUnmounted) return
    if (!forceRestart && rafId && Math.abs(target - pendingTarget) < 1e-6) return

    cancelAnim()
    pendingTarget = target

    if (prefersReducedMotion() || typeof window === 'undefined' || duration <= 0) {
      currentRaw = target
      displayValue.value = formatValue(target)
      return
    }

    const from = currentRaw
    const delta = target - from
    if (Math.abs(delta) < 1e-6) {
      currentRaw = target
      displayValue.value = formatValue(target)
      return
    }

    const startTime = getNow()
    const step = (now) => {
      if (isUnmounted) {
        rafId = 0
        return
      }
      if (prefersReducedMotion()) {
        currentRaw = target
        displayValue.value = formatValue(target)
        rafId = 0
        return
      }
      const progress = Math.min(1, Math.max(0, now - startTime) / duration)
      currentRaw = from + delta * easeOutQuint(progress)
      displayValue.value = formatValue(currentRaw)

      if (progress < 1) {
        rafId = window.requestAnimationFrame(step)
      } else {
        currentRaw = target
        displayValue.value = formatValue(target)
        rafId = 0
      }
    }

    rafId = window.requestAnimationFrame(step)
  }

  const cleanup = () => {
    if (isUnmounted) return
    isUnmounted = true
    cancelAnim()
  }

  watch(readTarget, (nextVal) => animateTo(nextVal), { immediate: false })

  if (getCurrentInstance()) {
    onMounted(() => {
      const target = readTarget()
      if (!prefersReducedMotion() && target !== 0) {
        currentRaw = 0
        displayValue.value = formatValue(0)
        animateTo(target, true)
      } else {
        currentRaw = target
        pendingTarget = target
        displayValue.value = formatValue(target)
      }
    })
    onBeforeUnmount(cleanup)
  }
  if (getCurrentScope()) onScopeDispose(cleanup)

  return displayValue
}

export function useStaggerReveal(count, baseDelay = 45) {
  const isConfig = typeof baseDelay === 'object' && baseDelay !== null
  const stepMs = Math.max(0, Number(isConfig ? (baseDelay.baseDelay ?? 45) : baseDelay) || 0)
  const initialDelay = Math.max(0, Number(isConfig ? (baseDelay.initialDelay ?? 0) : 0) || 0)
  const maxDelay = Math.max(0, Number(isConfig ? (baseDelay.maxDelay ?? 540) : 540) || 0)

  const readCount = () => {
    const raw = typeof count === 'function' ? count() : unref(count)
    const num = Math.floor(Number(raw))
    return Number.isFinite(num) && num > 0 ? num : 0
  }

  const getDelay = (index) => {
    if (prefersReducedMotion()) return 0
    const idx = Math.max(0, Math.floor(Number(index) || 0))
    const rawDelay = initialDelay + idx * stepMs
    return maxDelay > 0 ? Math.min(rawDelay, maxDelay) : rawDelay
  }

  const getItemStyle = (index) => {
    const idx = Math.max(0, Math.floor(Number(index) || 0))
    const delayMs = getDelay(idx)
    return {
      '--stagger-index': idx,
      '--stagger-delay': `${delayMs}ms`,
      animationDelay: `${delayMs}ms`,
      transitionDelay: `${delayMs}ms`,
    }
  }

  const itemStyles = computed(() => {
    const total = readCount()
    const styles = new Array(total)
    for (let i = 0; i < total; i += 1) {
      styles[i] = getItemStyle(i)
    }
    return styles
  })

  return { itemStyles, getItemStyle, getDelay }
}

const DEFAULT_ACTIVE_SELECTORS = [
  '[data-seg-active="true"]',
  '[data-tab-active="true"]',
  '[aria-selected="true"]',
  '[aria-current="page"]',
  '.segmented-btn.is-active',
  '.editorial-tab.is-active',
  '.is-active',
]

export function useSlidingThumb(containerRef, activeKeyRef, options = {}) {
  const thumbStyle = ref({ transform: 'translateX(0px)', width: '0px', opacity: 0 })

  let resizeObserver = null
  let observedEl = null
  let settleRafId = 0
  let resizeRafId = 0
  let hasMeasuredOnce = false
  let isUnmounted = false

  const findActiveElement = (container) => {
    if (options.selector) return container.querySelector(options.selector)
    for (const sel of DEFAULT_ACTIVE_SELECTORS) {
      const matched = container.querySelector(sel)
      if (matched) return matched
    }
    return null
  }

  const measure = async () => {
    await nextTick()
    if (isUnmounted) return

    const container = containerRef?.value
    if (!container) return

    const activeEl = findActiveElement(container)
    if (!activeEl) {
      thumbStyle.value = { transform: 'translateX(0px)', width: '0px', opacity: 0 }
      return
    }

    let left = activeEl.offsetLeft
    if (activeEl.offsetParent && activeEl.offsetParent !== container) {
      left =
        activeEl.getBoundingClientRect().left -
        container.getBoundingClientRect().left +
        container.scrollLeft
    }
    const roundedLeft = Math.round(left * 100) / 100
    const roundedWidth = Math.round(activeEl.offsetWidth * 100) / 100
    const reduce = prefersReducedMotion()

    thumbStyle.value = {
      transform: `translateX(${roundedLeft}px)`,
      width: `${roundedWidth}px`,
      opacity: roundedWidth > 0 ? 1 : 0,
      ...(reduce || !hasMeasuredOnce ? { transition: 'none' } : {}),
    }

    if (!hasMeasuredOnce && roundedWidth > 0) {
      hasMeasuredOnce = true
      if (!reduce && typeof window !== 'undefined') {
        if (settleRafId) window.cancelAnimationFrame(settleRafId)
        settleRafId = window.requestAnimationFrame(() => {
          settleRafId = 0
          if (!isUnmounted) {
            thumbStyle.value = {
              transform: `translateX(${roundedLeft}px)`,
              width: `${roundedWidth}px`,
              opacity: 1,
            }
          }
        })
      }
    }
  }

  const bindResizeObserver = (el) => {
    if (observedEl === el) return
    resizeObserver?.disconnect()
    resizeObserver = null
    observedEl = el || null

    if (el && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => measure())
      resizeObserver.observe(el)
    }
  }

  const handleWindowResize = () => {
    if (isUnmounted || typeof window === 'undefined') return
    if (resizeRafId) window.cancelAnimationFrame(resizeRafId)
    resizeRafId = window.requestAnimationFrame(() => {
      resizeRafId = 0
      if (!isUnmounted) measure()
    })
  }

  watch(activeKeyRef, () => measure())
  watch(containerRef, (nextEl) => {
    bindResizeObserver(nextEl)
    if (nextEl) measure()
  })

  onMounted(() => {
    bindResizeObserver(containerRef?.value)
    measure()
    if (typeof window !== 'undefined') {
      window.addEventListener('resize', handleWindowResize, { passive: true })
    }
    document?.fonts?.ready?.then(() => {
      if (!isUnmounted) measure()
    })
  })

  onBeforeUnmount(() => {
    isUnmounted = true
    resizeObserver?.disconnect()
    resizeObserver = null
    observedEl = null
    if (typeof window !== 'undefined') {
      window.removeEventListener('resize', handleWindowResize)
      if (settleRafId) window.cancelAnimationFrame(settleRafId)
      if (resizeRafId) window.cancelAnimationFrame(resizeRafId)
      settleRafId = 0
      resizeRafId = 0
    }
  })

  return { thumbStyle, indicatorStyle: thumbStyle, remeasure: measure }
}

export const useUnderlineIndicator = useSlidingThumb

export function useEscapeKey(isActiveRef, onClose) {
  let isListening = false
  let isUnmounted = false

  const readActive = () =>
    Boolean(typeof isActiveRef === 'function' ? isActiveRef() : unref(isActiveRef))

  const handleKeydown = (event) => {
    if (event.key !== 'Escape' || event.defaultPrevented || event.isComposing || !readActive()) return
    if (typeof onClose === 'function') onClose(event)
  }

  const attach = () => {
    if (isUnmounted || isListening || typeof window === 'undefined') return
    window.addEventListener('keydown', handleKeydown)
    isListening = true
  }

  const detach = () => {
    if (!isListening || typeof window === 'undefined') return
    window.removeEventListener('keydown', handleKeydown)
    isListening = false
  }

  const stopWatch = watch(readActive, (active) => (active ? attach() : detach()), { immediate: true })

  const stop = () => {
    isUnmounted = true
    detach()
    stopWatch()
  }

  onBeforeUnmount(stop)
  return { stop }
}

function extractUserSignature(value) {
  if (value == null) return ''
  if (Array.isArray(value)) return value.map((item) => String(item ?? '')).join('|')
  if (typeof value === 'object') {
    const user = value.user && typeof value.user === 'object' ? value.user : value
    return [
      user.account ?? user.account_no ?? '',
      user.role ?? '',
      user.role_key ?? '',
      user.student_id ?? user.teacher_id ?? user.user_id ?? '',
      user.active_class_id ?? user.class_id ?? '',
    ].join('|')
  }
  return String(value)
}

export function useRoleRefresh(currentUserGetter, callback, options = {}) {
  const { delay = 80, immediate = false, eventName = 'ieee:role-changed' } = options

  let timerId = null
  let isUnmounted = false

  const cancel = () => {
    if (timerId !== null) {
      clearTimeout(timerId)
      timerId = null
    }
  }

  const trigger = () => {
    cancel()
    if (isUnmounted || typeof callback !== 'function') return
    if (delay <= 0) {
      callback()
      return
    }
    timerId = setTimeout(() => {
      timerId = null
      if (!isUnmounted) callback()
    }, delay)
  }

  if (currentUserGetter != null) {
    const readSignature = () =>
      extractUserSignature(
        typeof currentUserGetter === 'function' ? currentUserGetter() : unref(currentUserGetter),
      )

    watch(readSignature, (nextSig, prevSig) => {
      if (nextSig !== prevSig) trigger()
    })
  }

  onMounted(() => {
    if (typeof window !== 'undefined' && eventName) {
      window.addEventListener(eventName, trigger)
    }
    if (immediate && typeof callback === 'function') callback()
  })

  onBeforeUnmount(() => {
    isUnmounted = true
    cancel()
    if (typeof window !== 'undefined' && eventName) {
      window.removeEventListener(eventName, trigger)
    }
  })

  return { trigger, cancel }
}

export function useValuePulse(sourceGetter, duration = 300) {
  const isPulsing = ref(false)
  let timerId = null
  let isUnmounted = false

  const readSource = () =>
    typeof sourceGetter === 'function' ? sourceGetter() : unref(sourceGetter)

  const clearTimer = () => {
    if (timerId !== null) {
      clearTimeout(timerId)
      timerId = null
    }
  }

  watch(
    readSource,
    (nextVal, prevVal) => {
      if (isUnmounted || Object.is(nextVal, prevVal)) return
      clearTimer()
      if (prefersReducedMotion() || duration <= 0) {
        isPulsing.value = false
        return
      }
      isPulsing.value = true
      timerId = setTimeout(() => {
        timerId = null
        if (!isUnmounted) isPulsing.value = false
      }, duration)
    },
    { immediate: false },
  )

  onBeforeUnmount(() => {
    isUnmounted = true
    clearTimer()
    isPulsing.value = false
  })

  return isPulsing
}
