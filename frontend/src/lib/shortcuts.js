// Single-key shortcuts (j, k, x, f, l, /) can be turned off in Account (WCAG 2.1.4 Character Key Shortcuts).
// Modifier shortcuts such as Ctrl or Cmd + K stay on: they cannot fire from speech input by accident.
const KEY = 'smarthire_shortcuts'
const listeners = new Set()

export function shortcutsOn() {
  try { return localStorage.getItem(KEY) !== '0' } catch { return true }
}

export function setShortcuts(on) {
  try { localStorage.setItem(KEY, on ? '1' : '0') } catch { /* storage unavailable */ }
  listeners.forEach((f) => f(on))
}

export function onShortcutsChange(f) { listeners.add(f); return () => listeners.delete(f) }

// True when a key press should be ignored by single-key handlers: typing in a field, a modifier held, or switched off.
export function ignoreKey(e) {
  const t = e.target
  if (e.metaKey || e.ctrlKey || e.altKey) return true
  if (t && (['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName) || t.isContentEditable)) return true
  return !shortcutsOn()
}
