// Loaded before the application stylesheet under the workspace's self-only script policy.
{
  let theme
  try { theme = localStorage.getItem('macropulse.theme.v1') } catch { /* Follow the system. */ }
  if (theme !== 'dark' && theme !== 'light') {
    theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  document.documentElement.dataset.theme = theme
  document.documentElement.style.colorScheme = theme
}
