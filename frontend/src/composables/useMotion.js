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

export function getCappedStaggerMs(index, stepMs = 36, maxMs = 320) {
  if (prefersReducedMotion()) return 0
  const idx = Math.max(0, Math.floor(Number(index) || 0))
  const parsedStep = Number(stepMs)
  const step = Number.isFinite(parsedStep) ? Math.max(0, parsedStep) : 36
  const parsedMax = Number(maxMs)
  const cap = Number.isFinite(parsedMax) ? Math.max(0, parsedMax) : 320
  if (cap <= 0 || step <= 0) return 0
  return Math.min(idx * step, cap)
}

function easeOutQuint(progress) {
  if (progress >= 1) return 1
  if (progress <= 0) return 0
  return 1 - Math.pow(1 - progress, 5)
}

export function useCountUp(getterFn, options = {}) {
  const { duration = 460, decimals = 0 } = options
  const safeDecimals = Math.max(0, Math.min(8, Math.floor(Number(decimals) || 0)))
  const scaleFactor = safeDecimals > 0 ? Math.pow(10, safeDecimals) : 1
  const safeDuration = Math.max(0, Number(duration) || 0)

  const readTarget = () => {
    const raw = typeof getterFn === 'function' ? getterFn() : unref(getterFn)
    const num = Number(raw)
    return Number.isFinite(num) ? num : 0
  }

  const formatValue = (val) => {
    if (!Number.isFinite(val)) return 0
    const scaled = val * scaleFactor
    const rounded =
      scaled >= 0
        ? Math.round(scaled + Number.EPSILON * scaleFactor) / scaleFactor
        : -Math.round(-scaled + Number.EPSILON * scaleFactor) / scaleFactor
    const formatted =
      safeDecimals <= 0 ? Math.round(rounded) : Number(rounded.toFixed(safeDecimals))
    return Object.is(formatted, -0) ? 0 : formatted
  }

  const commitDisplay = (val) => {
    const nextFormatted = formatValue(val)
    if (!Object.is(displayValue.value, nextFormatted)) {
      displayValue.value = nextFormatted
    }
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

    if (prefersReducedMotion() || typeof window === 'undefined' || safeDuration <= 0) {
      currentRaw = target
      commitDisplay(target)
      return
    }

    const from = currentRaw
    const delta = target - from
    if (Math.abs(delta) < 1e-6) {
      currentRaw = target
      commitDisplay(target)
      return
    }

    let startTime = null
    const step = (timestamp) => {
      if (isUnmounted) {
        rafId = 0
        return
      }
      if (prefersReducedMotion()) {
        currentRaw = target
        commitDisplay(target)
        rafId = 0
        return
      }

      if (startTime === null) {
        startTime = timestamp
      }

      const elapsed = Math.max(0, timestamp - startTime)
      const progress = Math.min(1, elapsed / safeDuration)
      currentRaw = from + delta * easeOutQuint(progress)
      commitDisplay(currentRaw)

      if (progress < 1) {
        rafId = window.requestAnimationFrame(step)
      } else {
        currentRaw = target
        commitDisplay(target)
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
        commitDisplay(0)
        animateTo(target, true)
      } else {
        currentRaw = target
        pendingTarget = target
        commitDisplay(target)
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
  let revealRafId1 = 0
  let revealRafId2 = 0
  let revealTimerId = null
  let lastContainerW = 0
  let hasMeasuredOnce = false
  let isUnmounted = false

  const clearRevealSchedule = () => {
    if (typeof window !== 'undefined') {
      if (revealRafId1) window.cancelAnimationFrame(revealRafId1)
      if (revealRafId2) window.cancelAnimationFrame(revealRafId2)
    }
    revealRafId1 = 0
    revealRafId2 = 0
    if (revealTimerId !== null) {
      clearTimeout(revealTimerId)
      revealTimerId = null
    }
  }

  const findActiveElement = (container) => {
    if (options.selector) return container.querySelector(options.selector)
    for (const sel of DEFAULT_ACTIVE_SELECTORS) {
      const matched = container.querySelector(sel)
      if (matched) return matched
    }
    return null
  }

  const measure = async (measureOptions = {}) => {
    const snap = measureOptions?.snap === true
    await nextTick()
    if (isUnmounted) return

    const container = containerRef?.value
    if (!container) return

    if (settleRafId && typeof window !== 'undefined') {
      window.cancelAnimationFrame(settleRafId)
      settleRafId = 0
    }

    const containerW = container.getBoundingClientRect().width
    if (containerW <= 0) {
      lastContainerW = 0
      hasMeasuredOnce = false
      thumbStyle.value = { transform: 'translateX(0px)', width: '0px', opacity: 0, transition: 'none' }
      return
    }
    lastContainerW = containerW

    const activeEl = findActiveElement(container)
    if (!activeEl) {
      hasMeasuredOnce = false
      thumbStyle.value = { transform: 'translateX(0px)', width: '0px', opacity: 0, transition: 'none' }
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

    if (roundedWidth <= 0) {
      hasMeasuredOnce = false
      thumbStyle.value = { transform: 'translateX(0px)', width: '0px', opacity: 0, transition: 'none' }
      return
    }

    const shouldSnap = reduce || !hasMeasuredOnce || snap

    thumbStyle.value = {
      transform: `translateX(${roundedLeft}px)`,
      width: `${roundedWidth}px`,
      opacity: 1,
      ...(shouldSnap ? { transition: 'none' } : {}),
    }

    if (shouldSnap) {
      hasMeasuredOnce = true
      if (!reduce && typeof window !== 'undefined') {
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

  const scheduleRevealRemeasure = () => {
    clearRevealSchedule()
    if (isUnmounted) return
    if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      revealRafId1 = window.requestAnimationFrame(() => {
        revealRafId1 = 0
        if (isUnmounted) return
        measure({ snap: true })
        revealRafId2 = window.requestAnimationFrame(() => {
          revealRafId2 = 0
          if (!isUnmounted) measure({ snap: true })
        })
      })
    }
    revealTimerId = setTimeout(() => {
      revealTimerId = null
      if (!isUnmounted) measure({ snap: true })
    }, 60)
  }

  const bindResizeObserver = (el) => {
    if (observedEl === el) return
    resizeObserver?.disconnect()
    resizeObserver = null
    observedEl = el || null
    lastContainerW = el ? el.getBoundingClientRect().width : 0

    if (el && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver((entries) => {
        if (isUnmounted) return
        const entry = entries[entries.length - 1]
        const nextW =
          entry && entry.contentRect
            ? entry.contentRect.width
            : el.getBoundingClientRect().width
        const recoveredFromHidden = lastContainerW <= 0 && nextW > 0
        lastContainerW = nextW
        if (recoveredFromHidden) {
          hasMeasuredOnce = false
          measure({ snap: true })
          scheduleRevealRemeasure()
        } else {
          measure()
        }
      })
      resizeObserver.observe(el)
    }
  }

  const handleWindowResize = () => {
    if (isUnmounted || typeof window === 'undefined') return
    if (resizeRafId) window.cancelAnimationFrame(resizeRafId)
    resizeRafId = window.requestAnimationFrame(() => {
      resizeRafId = 0
      if (isUnmounted) return
      const container = containerRef?.value
      const nextW = container ? container.getBoundingClientRect().width : 0
      const recoveredFromHidden = lastContainerW <= 0 && nextW > 0
      lastContainerW = nextW
      if (recoveredFromHidden) {
        hasMeasuredOnce = false
        measure({ snap: true })
        scheduleRevealRemeasure()
      } else {
        measure()
      }
    })
  }

  watch(activeKeyRef, () => {
    clearRevealSchedule()
    measure()
  })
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
    clearRevealSchedule()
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
