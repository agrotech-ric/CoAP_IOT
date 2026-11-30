// auth.js — meta[name="app-base"] задаётся в шаблонах (пусто при доступе по :5000)

(function requireAuth() {
  const base = document.querySelector('meta[name="app-base"]')?.content || '';

  const token = localStorage.getItem('jwtToken');
  if (!token) {
    sessionStorage.setItem('authReturnUrl', window.location.pathname + window.location.search);
    return window.location.replace(base + '/login');
  }

  try {
    const parts = token.split('.');
    if (parts.length !== 3) throw new Error('Malformed token');
    const encoded = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(atob(encoded + '='.repeat((4 - encoded.length % 4) % 4)));
    if (typeof payload.exp !== 'number' || Date.now() / 1000 >= payload.exp) {
      localStorage.removeItem('jwtToken');
      sessionStorage.setItem('authReturnUrl', window.location.pathname + window.location.search);
      return window.location.replace(base + '/login');
    }
  } catch (e) {
    localStorage.removeItem('jwtToken');
    sessionStorage.setItem('authReturnUrl', window.location.pathname + window.location.search);
    return window.location.replace(base + '/login');
  }
})();
