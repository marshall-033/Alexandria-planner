"""Where the installation is used, chosen first in the setup wizard and changeable in the admin area.

A region orders the interface languages (its own first) and the time zones (its own first,
the first one being the default). The frontend keeps the same table in src/regions.ts;
tests/test_regions.py checks that both agree.
"""

from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from .models import AppSetting

Region = Literal["poland", "czechia", "dach", "europe", "russia", "belarus", "kazakhstan", "georgia",
                 "north_america", "world"]

# code: (languages, best first; time zones, default first). An empty zone list = every zone.
REGIONS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "poland": (("en",), ("Europe/Warsaw",)),
    "czechia": (("cs", "en"), ("Europe/Prague",)),
    "dach": (("de", "en"), ("Europe/Berlin", "Europe/Vienna", "Europe/Zurich")),
    "europe": (("en", "de", "cs"), (
        "Europe/London", "Europe/Dublin", "Europe/Lisbon", "Europe/Paris", "Europe/Madrid", "Europe/Rome",
        "Europe/Amsterdam", "Europe/Brussels", "Europe/Luxembourg", "Europe/Copenhagen", "Europe/Oslo",
        "Europe/Stockholm", "Europe/Helsinki", "Europe/Tallinn", "Europe/Riga", "Europe/Vilnius",
        "Europe/Bratislava", "Europe/Budapest", "Europe/Ljubljana", "Europe/Zagreb", "Europe/Belgrade",
        "Europe/Bucharest", "Europe/Sofia", "Europe/Athens", "Europe/Kyiv", "Europe/Chisinau", "Europe/Istanbul")),
    "russia": (("ru", "en"), (
        "Europe/Moscow", "Europe/Kaliningrad", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Omsk",
        "Asia/Novosibirsk", "Asia/Krasnoyarsk", "Asia/Irkutsk", "Asia/Yakutsk", "Asia/Vladivostok",
        "Asia/Magadan", "Asia/Kamchatka")),
    "belarus": (("be", "ru", "en"), ("Europe/Minsk",)),
    "kazakhstan": (("kk", "ru", "en"), ("Asia/Almaty", "Asia/Aqtau")),
    "georgia": (("ka", "en", "ru"), ("Asia/Tbilisi",)),
    "north_america": (("en",), (
        "America/New_York", "America/Chicago", "America/Denver", "America/Phoenix", "America/Los_Angeles",
        "America/Anchorage", "Pacific/Honolulu", "America/Toronto", "America/Vancouver", "America/Edmonton",
        "America/Winnipeg", "America/Halifax", "America/St_Johns")),
    "world": (("en",), ()),
}
REGION_PATTERN = "^(" + "|".join(REGIONS) + ")$"


async def get_region(db: AsyncSession) -> str | None:
    """None for installs set up before regions existed: the admin can pick one later."""
    row = await db.get(AppSetting, "region")
    return row.value if row is not None and row.value in REGIONS else None


async def set_region(db: AsyncSession, region: str) -> None:
    row = await db.get(AppSetting, "region")
    if row is None:
        db.add(AppSetting(key="region", value=region))
    else:
        row.value = region
