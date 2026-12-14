"""Interface languages. Russian is the source text; Belarusian and Kazakh fall back to it key by key, the rest to English."""

import json
from functools import cache
from pathlib import Path

_DIR = Path(__file__).parent / "i18n"

LOCALES = ("ru", "en", "be", "kk", "ka", "cs", "de", "pl", "uk", "es", "pt", "fr", "it", "tr", "zh", "ja", "ko")
SLAVIC_RU_FALLBACK = ("be", "kk")
LOCALE_PATTERN = "^(" + "|".join(LOCALES) + ")$"


def from_client(code: str | None, default: str = "en") -> str:
    """Telegram/browser language code ("de-AT", "kk") → one of LOCALES."""
    short = (code or "").lower()[:2]
    return short if short in LOCALES else default


def decimal(locale: str, value: str) -> str:
    """English and the East Asian languages write 1.5; the rest write 1,5."""
    return value if locale in ("en", "zh", "ja", "ko") else value.replace(".", ",")


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


@cache
def texts(section: str) -> dict[str, dict]:
    """{locale: table} for one section of app/i18n/<locale>.json; missing keys fall back to Russian."""
    ru = json.loads((_DIR / "ru.json").read_text(encoding="utf-8"))[section]
    en = _merge(ru, json.loads((_DIR / "en.json").read_text(encoding="utf-8")).get(section, {}))
    out = {"ru": ru, "en": en}
    for loc in LOCALES[2:]:
        f = _DIR / f"{loc}.json"
        base = ru if loc in SLAVIC_RU_FALLBACK else en  # a missing key reads best in the language people also know
        out[loc] = _merge(base, json.loads(f.read_text(encoding="utf-8")).get(section, {})) if f.exists() else base
    return out
