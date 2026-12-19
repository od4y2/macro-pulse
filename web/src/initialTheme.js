// Loaded before the application stylesheet under the workspace's self-only script policy.
try {
  if (localStorage.getItem('macropulse.theme.v1') === 'dark') {
    document.documentElement.dataset.theme = 'dark'
    document.documentElement.style.colorScheme = 'dark'
  }
} catch { /* Keep the light default when site storage is unavailable. */ }
