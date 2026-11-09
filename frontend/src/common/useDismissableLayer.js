import { useEffect, useRef } from 'react'

// Stack of active dismissable layer handlers so only the topmost closes on Esc/outside click (Sec. 7.1)
const layerStack = []

function onGlobalPointerDown(event) {
  if (layerStack.length === 0) return
  const topLayer = layerStack[layerStack.length - 1]
  const target = event.target
  if (!target) return

  if (topLayer.layerRef?.current && topLayer.layerRef.current.contains(target)) {
    return
  }
  if (topLayer.triggerRef?.current && topLayer.triggerRef.current.contains(target)) {
    return
  }

  topLayer.onDismiss?.('outside')
}

function onGlobalKeyDown(event) {
  if (event.key !== 'Escape' || layerStack.length === 0) return
  event.stopPropagation()
  const topLayer = layerStack[layerStack.length - 1]
  topLayer.onDismiss?.('escape')
  if (topLayer.triggerRef?.current && typeof topLayer.triggerRef.current.focus === 'function') {
    topLayer.triggerRef.current.focus()
  }
}

let listenersAttached = false

function ensureListeners() {
  if (listenersAttached || typeof window === 'undefined') return
  window.addEventListener('pointerdown', onGlobalPointerDown, true)
  window.addEventListener('keydown', onGlobalKeyDown, true)
  listenersAttached = true
}

// @feature F6.1  useDismissableLayer - closes topmost floating layer on outside pointerdown, Escape, or route change (Sec. 7.1)
// @tests   frontend/tests/DismissableLayer.test.js
// @demo    npm run dev
export function useDismissableLayer({
  open,
  onDismiss,
  layerRef,
  triggerRef,
  routeKey,
}) {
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
