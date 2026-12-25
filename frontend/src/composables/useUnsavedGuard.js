import { onBeforeUnmount, ref, unref, watch } from 'vue'

/**
 * Unsaved-changes guardrail for long forms in modals, drawers, and pages.
 * - Registers `window.beforeunload` only while `dirtyRef` is truthy.
 * - Guarantees zero listener leaks when `dirtyRef` clears or component unmounts.
 * - Provides a lightweight discard-confirmation state machine.
 *
 * @param {import('vue').Ref<boolean> | (() => boolean)} dirtyRef
 */
export function useUnsavedGuard(dirtyRef) {
  const showDiscardConfirm = ref(false)
  let listenerAttached = false
  let pendingClose = null

  const isDirty = () => Boolean(typeof dirtyRef === 'function' ? dirtyRef() : unref(dirtyRef))

  function handleBeforeUnload(event) {
    if (!isDirty()) return
    event.preventDefault()
    event.returnValue = ''
    return ''
  }

  function attachBeforeUnload() {
    if (typeof window === 'undefined' || listenerAttached) return
    window.addEventListener('beforeunload', handleBeforeUnload)
    listenerAttached = true
  }

  function detachBeforeUnload() {
    if (typeof window === 'undefined' || !listenerAttached) return
    window.removeEventListener('beforeunload', handleBeforeUnload)
    listenerAttached = false
  }

  function requestClose(doClose) {
    if (!isDirty()) {
      showDiscardConfirm.value = false
      pendingClose = null
      if (typeof doClose === 'function') {
        doClose()
      }
      return true
    }
    pendingClose = typeof doClose === 'function' ? doClose : null
    showDiscardConfirm.value = true
    return false
  }

  function confirmDiscard(doClose) {
    showDiscardConfirm.value = false
    detachBeforeUnload()
    const closeFn = typeof doClose === 'function' ? doClose : pendingClose
    pendingClose = null
    if (typeof closeFn === 'function') {
      closeFn()
    }
  }

  function cancelDiscard() {
    showDiscardConfirm.value = false
    pendingClose = null
  }

  watch(
    isDirty,
    (dirty) => {
      if (dirty) {
        attachBeforeUnload()
      } else {
        detachBeforeUnload()
        showDiscardConfirm.value = false
        pendingClose = null
      }
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    detachBeforeUnload()
    showDiscardConfirm.value = false
    pendingClose = null
  })

  return {
    showDiscardConfirm,
    requestClose,
    confirmDiscard,
    cancelDiscard,
  }
}
