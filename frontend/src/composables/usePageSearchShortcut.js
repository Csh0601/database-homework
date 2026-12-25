import { onMounted, onBeforeUnmount, unref } from 'vue'
import { isElementVisible } from './useFocusTrap'
import { prefersReducedMotion } from './useMotion'

const EDITABLE_SELECTOR =
  'input, textarea, select, [contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]'

const ACTIVE_DIALOG_SELECTOR = '[role="dialog"], [role="alertdialog"], [aria-modal="true"]'

function isEditableElement(target) {
  if (!(target instanceof Element)) return false
  if (target instanceof HTMLElement && target.isContentEditable) return true
  const tag = target.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true
  return Boolean(target.closest(EDITABLE_SELECTOR))
}

function hasVisibleDialog() {
  if (typeof document === 'undefined') return false
  const dialogs = document.querySelectorAll(ACTIVE_DIALOG_SELECTOR)
  for (const dialog of dialogs) {
    if (isElementVisible(dialog)) return true
  }
  return false
}

function resolveOptionBool(opt, fallback) {
  if (opt === undefined) return fallback
  return Boolean(typeof opt === 'function' ? opt() : unref(opt))
}

function resolveInputEl(inputRef) {
  const target = typeof inputRef === 'function' ? inputRef() : unref(inputRef)
  if (!target) return null
  if (target instanceof HTMLElement) return target
  if (target.$el instanceof HTMLElement) {
    return target.$el.matches('input, textarea')
      ? target.$el
      : target.$el.querySelector('input, textarea')
  }
  return null
}

/**
 * 统一的页内 `/` 聚焦搜索框快捷键组合式函数。
 * 在捕获阶段拦截并阻止冒泡，避免与 App.vue 顶层 `/` 监听产生双重触发冲突。
 *
 * @param {import('vue').Ref<HTMLInputElement | null> | (() => HTMLInputElement | null)} inputRef
 * @param {object} [options]
 * @param {import('vue').Ref<boolean> | (() => boolean) | boolean} [options.enabled=true]
 * @param {import('vue').Ref<boolean> | (() => boolean) | boolean} [options.disabled=false]
 * @param {boolean} [options.select=true]
 * @param {boolean} [options.scrollIntoView=true]
 * @param {(el: HTMLElement, event: KeyboardEvent) => void} [options.onFocus]
 */
export function usePageSearchShortcut(inputRef, options = {}) {
  const {
    enabled = true,
    disabled = false,
    select = true,
    scrollIntoView = true,
    onFocus,
  } = options

  function focusAndSelect(inputEl) {
    if (scrollIntoView && typeof inputEl.scrollIntoView === 'function') {
      inputEl.scrollIntoView({
        behavior: prefersReducedMotion() ? 'auto' : 'smooth',
        block: 'nearest',
      })
    }
    inputEl.focus({ preventScroll: true })
    if (select && typeof inputEl.select === 'function') {
      inputEl.select()
    }
  }

  function handleKeydown(event) {
    if (event.defaultPrevented || event.isComposing || event.keyCode === 229) return
    if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey) return
    if (!resolveOptionBool(enabled, true) || resolveOptionBool(disabled, false)) return

    const activeEl = typeof document !== 'undefined' ? document.activeElement : null
    if (isEditableElement(event.target) || isEditableElement(activeEl)) return

    if (
      (event.target instanceof Element && event.target.closest(ACTIVE_DIALOG_SELECTOR)) ||
      hasVisibleDialog()
    ) {
      return
    }

    const inputEl = resolveInputEl(inputRef)
    if (!inputEl || !isElementVisible(inputEl)) return

    event.preventDefault()
    event.stopPropagation()
    event.stopImmediatePropagation()

    focusAndSelect(inputEl)
    onFocus?.(inputEl, event)
  }

  onMounted(() => {
    if (typeof window !== 'undefined') {
      window.addEventListener('keydown', handleKeydown, true)
    }
  })

  onBeforeUnmount(() => {
    if (typeof window !== 'undefined') {
      window.removeEventListener('keydown', handleKeydown, true)
    }
  })

  return {
    focusSearch() {
      const inputEl = resolveInputEl(inputRef)
      if (!inputEl || !isElementVisible(inputEl)) return false
      focusAndSelect(inputEl)
      return true
    },
  }
}
