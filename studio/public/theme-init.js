// Apply the fixed dark palette before the first render, regardless of old preferences.
document.documentElement.dataset.theme = 'dark';
document.documentElement.style.colorScheme = 'dark';
document.querySelector('meta[name="theme-color"]')?.setAttribute('content', '#0a0a1a');
try { localStorage.removeItem('aden.appearance'); } catch { /* Private storage may be unavailable. */ }
