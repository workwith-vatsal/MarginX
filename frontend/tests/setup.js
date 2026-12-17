import { afterEach, vi } from 'vitest'
import { cleanup } from '@testing-library/react'
import { invalidate } from '../src/api/client'

window.scrollTo = () => {}
HTMLDialogElement.prototype.showModal = function () {
  this.open = true
}
HTMLDialogElement.prototype.close = function () {
  this.open = false
}
globalThis.ResizeObserver = class {
  observe() {}
  disconnect() {}
  unobserve() {}
}
afterEach(() => {
  cleanup()
  invalidate()
  localStorage.clear()
  vi.unstubAllGlobals()
})
