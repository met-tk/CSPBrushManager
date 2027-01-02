'use strict';
(() => {
  const LANGUAGES = Object.freeze(['zh-CN', 'ja', 'en', 'ko']);
  const NATIVE_NAMES = Object.freeze({
    'zh-CN': '简体中文',
    ja: '日本語',
    en: 'English',
    ko: '한국어'
  });

  const boot = (window.__I18N_BOOT__ && typeof window.__I18N_BOOT__ === 'object') ? window.__I18N_BOOT__ : {};
  const cache = new Map();
  const pending = new Map();
  const reverseBe = new Map();
  const listeners = new Set();

  function indexBackendCatalog(lang, dict) {
    if (!dict || typeof dict !== 'object') return;
    let map = reverseBe.get(lang);
    if (!map) {
      map = new Map();
      reverseBe.set(lang, map);
    }
    for (const [k, v] of Object.entries(dict)) {
      if (k.startsWith('be.') && typeof v === 'string' && !v.includes('{') && !map.has(v)) {
        map.set(v, k);
      }
    }
  }

  if (boot.zh && typeof boot.zh === 'object') {
    cache.set('zh-CN', boot.zh);
    indexBackendCatalog('zh-CN', boot.zh);
  }

  let currentLang = LANGUAGES.includes(boot.lang)
    ? boot.lang
    : (LANGUAGES.includes(document.documentElement.dataset.lang)
      ? document.documentElement.dataset.lang
      : 'zh-CN');

  if (boot.messages && typeof boot.messages === 'object') {
    cache.set(currentLang, boot.messages);
    indexBackendCatalog(currentLang, boot.messages);
  }

  let reqSeq = 0;

  function lookup(key) {
    const active = cache.get(currentLang);
    if (active && typeof active[key] === 'string') return active[key];
    const zh = cache.get('zh-CN');
    if (zh && typeof zh[key] === 'string') return zh[key];
    return null;
  }

  function format(text, vars) {
    if (!vars || typeof vars !== 'object') return text;
    return text.replace(/\{([a-zA-Z0-9_]+)\}/g, (match, name) => (
      Object.prototype.hasOwnProperty.call(vars, name) && vars[name] !== undefined && vars[name] !== null
        ? String(vars[name])
        : match
    ));
  }

  function has(key) {
    return lookup(key) !== null;
  }

  function t(key, vars) {
    const found = lookup(key);
    return format(found !== null ? found : String(key), vars);
  }

  function translateBackend(text) {
    if (typeof text !== 'string' || !text) return text;
    for (const map of reverseBe.values()) {
      const key = map.get(text);
      if (key) return t(key);
    }
    return text;
  }

  function applyElement(el) {
    const d = el.dataset;
    if (!d) return;
    if (d.i18n && has(d.i18n)) {
      if (el.tagName === 'TITLE') {
        document.title = t(d.i18n);
      } else {
        el.textContent = t(d.i18n);
      }
    }
    if (d.i18nTip && has(d.i18nTip)) {
      el.dataset.tip = t(d.i18nTip);
    }
    if (d.i18nAria && has(d.i18nAria)) {
      el.setAttribute('aria-label', t(d.i18nAria));
    }
    if (d.i18nPlaceholder && has(d.i18nPlaceholder)) {
      el.setAttribute('placeholder', t(d.i18nPlaceholder));
    }
    if (d.i18nKey && has(d.i18nKey)) {
      el.dataset.key = t(d.i18nKey);
    }
  }

  function applyDom(root = document) {
    const scope = root || document;
    if (scope.nodeType === 1) applyElement(scope);
    const selector = '[data-i18n],[data-i18n-tip],[data-i18n-aria],[data-i18n-placeholder],[data-i18n-key]';
    const nodes = scope.querySelectorAll ? scope.querySelectorAll(selector) : [];
    for (const el of nodes) applyElement(el);
  }

  async function loadCatalog(lang) {
    if (cache.has(lang)) return cache.get(lang);
    if (pending.has(lang)) return pending.get(lang);
    const job = fetch('locales/' + lang + '.json', { cache: 'no-store' })
      .then(res => {
        if (!res.ok) throw new Error('Failed to load locale ' + lang);
        return res.json();
      })
      .then(data => {
        const dict = (data && typeof data === 'object') ? data : {};
        cache.set(lang, dict);
        indexBackendCatalog(lang, dict);
        return dict;
      })
      .finally(() => {
        pending.delete(lang);
      });
    pending.set(lang, job);
    return job;
  }

  async function setLang(lang) {
    if (!LANGUAGES.includes(lang)) return currentLang;
    const seq = ++reqSeq;
    await loadCatalog(lang);
    if (seq !== reqSeq) return currentLang;
    currentLang = lang;
    document.documentElement.lang = lang;
    document.documentElement.dataset.lang = lang;
    applyDom(document);
    for (const fn of [...listeners]) {
      try {
        fn(lang);
      } catch (err) {
        console.error(err);
      }
    }
    return currentLang;
  }

  function onChange(fn) {
    if (typeof fn !== 'function') return () => {};
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  }

  function localeTag() {
    return currentLang;
  }

  const api = {
    LANGUAGES,
    NATIVE_NAMES,
    get lang() { return currentLang; },
    t,
    translateBackend,
    has,
    setLang,
    onChange,
    applyDom,
    localeTag
  };

  window.I18N = api;
  document.documentElement.lang = currentLang;
  document.documentElement.dataset.lang = currentLang;
  applyDom(document);
})();
