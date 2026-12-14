"""Public holidays of the organisation's country (python-holidays, offline, ~200 countries).

AppSetting "holidays": {"country": "PL", "subdiv": null}; null/absent country = holidays off.
The first-run wizard sets the country from the region (Poland → PL, …); the admin can change it.
Used for: a warning when a deadline falls on a holiday, and "weekdays" repeats skipping holidays.

The parsed calendar lives in memory (holiday lookups happen inside tight date loops), refreshed whenever the
setting is read through `current()` / changed through `save()`.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache

import holidays as hlib
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AppSetting

KEY = "holidays"
BY_REGION = {"russia": "RU", "belarus": "BY", "kazakhstan": "KZ", "georgia": "GE", "poland": "PL", "czechia": "CZ",
             "dach": "DE", "north_america": "US", "ukraine": "UA", "spain": "ES", "portugal": "PT", "france": "FR",
             "italy": "IT", "turkey": "TR", "china": "CN", "japan": "JP", "korea": "KR", "brazil": "BR", "uk_ie": "GB",
             "india": "IN", "australia": "AU"}  # multi-country regions start without holidays: the admin picks the country

_cfg: dict = {"country": None, "subdiv": None}


def countries() -> list[str]:
    return sorted(c for c in hlib.list_supported_countries() if len(c) == 2)  # the lib also lists ISO alpha-3 aliases


@lru_cache(maxsize=64)
def _calendar(country: str, subdiv: str | None, year: int, lang: str | None):
    try:
        return hlib.country_holidays(country, subdiv=subdiv, years=year, language=lang)
    except (NotImplementedError, KeyError, ValueError):
        return hlib.country_holidays(country, subdiv=subdiv, years=year)


def is_holiday(d: date, cfg: dict | None = None) -> bool:
    c = cfg or _cfg
    return bool(c.get("country")) and d in _calendar(c["country"], c.get("subdiv"), d.year, None)


def between(start: date, end: date, lang: str | None = None, cfg: dict | None = None) -> list[dict]:
    c = cfg or _cfg
    if not c.get("country") or end < start:
        return []
    out = []
    for y in range(start.year, end.year + 1):
        for d, name in sorted(_calendar(c["country"], c.get("subdiv"), y, lang).items()):
            if start <= d <= end:
                out.append({"date": d, "name": name})
    return out


async def current(db: AsyncSession) -> dict:
    row = await db.get(AppSetting, KEY)
    v = row.value if row is not None and isinstance(row.value, dict) else {}
    _cfg.update({"country": v.get("country"), "subdiv": v.get("subdiv")})
    return dict(_cfg)


async def save(db: AsyncSession, country: str | None, subdiv: str | None = None) -> None:
    v = {"country": country, "subdiv": subdiv}
    row = await db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=v))
    else:
        row.value = v
    _cfg.update(v)


def valid(country: str | None, subdiv: str | None) -> bool:
    if country is None:
        return subdiv is None
    sup = hlib.list_supported_countries()
    return country in sup and (subdiv is None or subdiv in sup[country])
