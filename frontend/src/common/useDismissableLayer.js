import { useEffect, useRef } from 'react'

// Stack of active dismissable layer entries so only the topmost layer closes on Escape / outside pointerdown (Sec. 7.1)
const layerStack = []

function isEventInsideRef(event, ref) {
  const el = ref?.current
  if (!el) return false
  if (typeof event.composedPath === 'function') {
    const path = event.composedPath()
    if (Array.isArray(path) && path.includes(el)) {
      return true
    }
  }
  return Boolean(event.target && el.contains(event.target))
}

function onGlobalPointerDown(event) {
  if (layerStack.length === 0) return
  const topLayer = layerStack[layerStack.length - 1]

  // If the layer ref is not mounted at event time, do nothing and do not close.
  if (!topLayer.layerRef?.current) {
    return
  }

  if (isEventInsideRef(event, topLayer.layerRef)) {
    return
  }

  if (isEventInsideRef(event, topLayer.triggerRef)) {
    return
  }

  topLayer.onDismiss?.('outside')
}

function onGlobalKeyDown(event) {
  if (event.key !== 'Escape' || layerStack.length === 0) return
  const topLayer = layerStack[layerStack.length - 1]
  if (!topLayer.layerRef?.current) {
    return
  }
  event.stopPropagation()
  topLayer.onDismiss?.('escape')
  if (
    topLayer.triggerRef?.current &&
    typeof topLayer.triggerRef.current.focus === 'function'
  ) {
    topLayer.triggerRef.current.focus()
  }
}

let listenersAttached = false

function ensureListeners() {
  if (listenersAttached || typeof document === 'undefined') return
  document.addEventListener('pointerdown', onGlobalPointerDown, true)
  document.addEventListener('keydown', onGlobalKeyDown, true)
  listenersAttached = true
}

// @feature F6.1  useDismissableLayer - closes topmost floating layer on outside pointerdown (via composedPath), Escape, or route change (Sec. 7.1)
// @tests   tools/smoke.py
// @demo    npm run dev
export function useDismissableLayer({
  open,
  onDismiss,
  layerRef,
  triggerRef,
  routeKey,
}) {
  /**
   * Manages dismissal for a single floating UI layer (popover, menu, modal, or drawer).
   * Closes only when a pointerdown event occurs outside both `layerRef` and `triggerRef`
   * (checked via `event.composedPath()`), when Escape is pressed, or when `routeKey` changes.
   *
   * @param {object} options
   * @param {boolean} options.open - Whether the layer is currently open.
   * @param {function} options.onDismiss - Callback invoked with reason ('outside' | 'escape' | 'route').
   * @param {React.RefObject} options.layerRef - Ref attached to the floating layer container.
   * @param {React.RefObject} [options.triggerRef] - Optional ref attached to the trigger button/input.
   * @param {string} [options.routeKey] - Optional route key to auto-dismiss on navigation.
   *
   * Example:
   *   useDismissableLayer({ open: isOpen, onDismiss: () => setIsOpen(false), layerRef, triggerRef })
   */
  const prevRouteRef = useRef(routeKey)

  useEffect(() => {
    if (prevRouteRef.current !== routeKey && open) {
      onDismiss?.('route')
    }
    prevRouteRef.current = routeKey
  }, [routeKey, open, onDismiss])

  useEffect(() => {
    if (!open) return undefined
    ensureListeners()
    const entry = { layerRef, triggerRef, onDismiss }
    layerStack.push(entry)
    return () => {
      const idx = layerStack.lastIndexOf(entry)
      if (idx !== -1) {
        layerStack.splice(idx, 1)
      }
    }
  }, [open, layerRef, triggerRef, onDismiss])
}
