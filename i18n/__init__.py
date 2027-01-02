"""Localization catalog loader, bootstrap payload, and backend text translation."""
from __future__ import annotations

import json
from pathlib import Path
import threading

ROOT = Path(__file__).resolve().parent
LANGUAGES = ('zh-CN', 'ja', 'en', 'ko')
DEFAULT_LANG = 'zh-CN'
ASSETS = {
    'i18n.js': 'text/javascript; charset=utf-8',
    **{f'locales/{code}.json': 'application/json; charset=utf-8' for code in LANGUAGES},
}

_LOCK = threading.RLock()
_CACHE: dict[tuple[Path, str], tuple[tuple[int, int] | None, dict[str, str]]] = {}


def normalize_lang(lang) -> str:
    return lang if isinstance(lang, str) and lang in LANGUAGES else DEFAULT_LANG


def load_catalog(lang: str) -> dict[str, str]:
    if not isinstance(lang, str) or lang not in LANGUAGES:
        return {}
    path = ROOT / 'locales' / f'{lang}.json'
    cache_key = (path, lang)
    try:
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None
    with _LOCK:
        cached = _CACHE.get(cache_key)
        if cached is not None and cached[0] == stamp:
            return cached[1]
    data: dict[str, str] = {}
    if stamp is not None:
        try:
            raw = json.loads(path.read_bytes().decode('utf-8'))
            if isinstance(raw, dict):
                data = {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}
        except (OSError, ValueError, UnicodeError):
            data = {}
    with _LOCK:
        _CACHE[cache_key] = (stamp, data)
    return data


def _safe_js_json(obj) -> str:
    text = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    return (text.replace('</', '<\\/')
            .replace('\u2028', '\\u2028')
            .replace('\u2029', '\\u2029'))


def boot_script(lang: str) -> bytes:
    active = normalize_lang(lang)
    zh = load_catalog(DEFAULT_LANG)
    messages = zh if active == DEFAULT_LANG else load_catalog(active)
    payload = {'lang': active, 'zh': zh, 'messages': messages}
    return ('window.__I18N_BOOT__ = ' + _safe_js_json(payload) + ';\n').encode('utf-8')


from . import backend
from .backend import localize_backend, localize_response, tr

__all__ = (
    'ROOT', 'LANGUAGES', 'DEFAULT_LANG', 'ASSETS',
    'normalize_lang', 'load_catalog', 'boot_script',
    'backend', 'localize_backend', 'localize_response', 'tr',
)
