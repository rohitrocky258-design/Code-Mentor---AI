export function applyTheme(theme) {
  const t = theme === 'light' ? 'light' : 'dark'
  document.documentElement.dataset.theme = t
  try { localStorage.setItem('cm-theme', t) } catch { /* ignore */ }
}

export const currentTheme = () => document.documentElement.dataset.theme || 'dark'
