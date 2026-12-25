import { nextTick, onBeforeUnmount, unref, watch } from 'vue'

export const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), details > summary:first-of-type, [tabindex]:not([tabindex="-1"])'

// Shared LIFO stack across all active modals, drawers, and alert dialogs
const focusTrapStack = []
let globalListenerAttached = false

export function isElementVisible(el) {
  if (!(el instanceof HTMLElement)) return false
  if (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true') return false
  if (el.matches(':disabled')) return false
  if (el.closest('[hidden], [inert], [aria-hidden="true"]')) return false
  const style = window.getComputedStyle(el)
  if (style.display === 'none' || style.visibility === 'hidden' || style.visibility === 'collapse') {
    return false
  }
  return el.getClientRects().length > 0
}

export function getFocusableElements(container) {
  if (!container) return []
  return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(isElementVisible)
}

export function trapTabKey(event, container) {
  if (!container || typeof document === 'undefined') return
  const focusables = getFocusableElements(container)
  if (focusables.length === 0) {
    event.preventDefault()
    container.focus({ preventScroll: true })
    return
  }

  const first = focusables[0]
  const last = focusables[focusables.length - 1]
  const active = document.activeElement
  const isInside = active instanceof Node && container.contains(active)

  if (event.shiftKey) {
    const isBeforeFirst =
      isInside &&
      active !== container &&
      !focusables.includes(active) &&
      Boolean(first.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_PRECEDING)
    if (!isInside || active === container || active === first || isBeforeFirst) {
      event.preventDefault()
      last.focus({ preventScroll: true })
    }
    return
  }

  const isAfterLast =
    isInside &&
    active !== container &&
    !focusables.includes(active) &&
    Boolean(last.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_FOLLOWING)
  if (!isInside || active === container || active === last || isAfterLast) {
    event.preventDefault()
    first.focus({ preventScroll: true })
  }
}

function isManagedContainer(el) {
  return focusTrapStack.some((item) => item.getContainer() === el)
}

function handleGlobalKeydown(event) {
  if (focusTrapStack.length === 0) return
  if (event.key !== 'Escape' && event.key !== 'Tab') return

  const topEntry = focusTrapStack[focusTrapStack.length - 1]
  if (!topEntry || !topEntry.isActive()) return

  const container = topEntry.getContainer()

  // Respect any unmanaged third-party aria-modal currently holding focus above our stack
  if (typeof document !== 'undefined') {
    const active = document.activeElement
    const activeModal = active instanceof Element ? active.closest('[aria-modal="true"]') : null
    if (activeModal && activeModal !== container && !isManagedContainer(activeModal)) {
      return
    }
  }

  if (event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    event.stopImmediatePropagation()
    topEntry.onEscape?.(event)
    return
  }

  if (event.key === 'Tab') {
    trapTabKey(event, container)
  }
}

function syncGlobalListener() {
  if (typeof window === 'undefined') return
  if (focusTrapStack.length > 0 && !globalListenerAttached) {
    window.addEventListener('keydown', handleGlobalKeydown, true)
    globalListenerAttached = true
  } else if (focusTrapStack.length === 0 && globalListenerAttached) {
    window.removeEventListener('keydown', handleGlobalKeydown, true)
    globalListenerAttached = false
  }
}

/**
 * Shared accessible focus trap & LIFO Escape stack manager for modals and drawers.
 *
 * @param {object} options
 * @param {import('vue').Ref<boolean> | (() => boolean)} options.activeRef
 * @param {import('vue').Ref<HTMLElement | null>} options.containerRef
 * @param {(event: KeyboardEvent) => void} [options.onEscape]
 */
export function useFocusTrap({ activeRef, containerRef, onEscape }) {
  let previouslyFocusedEl = null
  let isRegistered = false

  const isActive = () => Boolean(typeof activeRef === 'function' ? activeRef() : unref(activeRef))
  const getContainer = () => unref(containerRef) || null

  const entry = {
    isActive,
    getContainer,
    onEscape,
  }

  function restoreFocus() {
    const target = previouslyFocusedEl
    previouslyFocusedEl = null
    if (target instanceof HTMLElement && typeof document !== 'undefined' && document.contains(target)) {
      target.focus({ preventScroll: true })
    }
  }

  function focusContainer() {
    const container = getContainer()
    if (!container || typeof document === 'undefined') return
    const active = document.activeElement
    if (!(active instanceof Node && container.contains(active))) {
      container.focus({ preventScroll: true })
    }
  }

  async function activate() {
    if (!isRegistered) {
      previouslyFocusedEl = typeof document !== 'undefined' ? document.activeElement : null
      focusTrapStack.push(entry)
      isRegistered = true
      syncGlobalListener()
    }
    await nextTick()
    if (!isActive() || !isRegistered) return
    focusContainer()
  }

  function deactivate() {
    if (!isRegistered) return
    const idx = focusTrapStack.lastIndexOf(entry)
    const wasTop = idx === focusTrapStack.length - 1
    if (idx !== -1) {
      focusTrapStack.splice(idx, 1)
    }
    isRegistered = false
    syncGlobalListener()
    if (wasTop) {
      restoreFocus()
    } else {
      previouslyFocusedEl = null
    }
  }

  watch(
    isActive,
    (open) => {
      if (open) {
        activate()
      } else {
        deactivate()
      }
    },
    { immediate: true },
  )

  watch(
    getContainer,
    (container, prevContainer) => {
      if (container && container !== prevContainer && isActive() && isRegistered) {
        focusContainer()
      }
    },
  )

  onBeforeUnmount(() => {
    deactivate()
  })

  return {
    focusContainer,
    restoreFocus,
  }
}
