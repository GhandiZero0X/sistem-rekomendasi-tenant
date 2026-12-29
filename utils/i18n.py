# utils/i18n.py
import json
import os
from functools import lru_cache

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRANSLATIONS_DIR = os.path.join(BASE_DIR, "translations")
SUPPORTED_LANGS = {"id", "en"}
DEFAULT_LANG = "id"


@lru_cache(maxsize=4)
def get_translations(lang: str) -> dict:
    """Muat kamus terjemahan publik (id/en) dengan fallback aman ke 'id'."""
    normalized = normalize_lang(lang)
    path = os.path.join(TRANSLATIONS_DIR, f"{normalized}.json")
    if not os.path.exists(path):
        path = os.path.join(TRANSLATIONS_DIR, f"{DEFAULT_LANG}.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_lang(lang: str | None) -> str:
    val = str(lang or "").strip().lower()
    return val if val in SUPPORTED_LANGS else DEFAULT_LANG
