"""Where the installation is used, chosen first in the setup wizard and changeable in the admin area.

A region orders the interface languages (its own first) and the time zones (its own first,
the first one being the default). The frontend keeps the same table in src/regions.ts;
tests/test_regions.py checks that both agree.
"""

from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from .models import AppSetting

Region = Literal["poland", "czechia", "dach", "france", "spain", "portugal", "italy", "uk_ie", "baltics", "europe", "ukraine", "russia", "belarus", "kazakhstan", "central_asia", "georgia", "caucasus", "turkey", "china", "japan", "korea", "india", "north_america", "latam", "brazil", "australia", "world"]

# code: (languages, best first; time zones, default first). An empty zone list = every zone.
REGIONS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "poland": (("pl", "en"), ("Europe/Warsaw",)),
    "czechia": (("cs", "en"), ("Europe/Prague",)),
    "dach": (("de", "en"), ("Europe/Berlin", "Europe/Vienna", "Europe/Zurich")),
    "france": (("fr", "en"), ("Europe/Paris", "Europe/Brussels", "Europe/Luxembourg", "Europe/Monaco")),
    "spain": (("es", "en"), ("Europe/Madrid", "Atlantic/Canary")),
    "portugal": (("pt", "en"), ("Europe/Lisbon", "Atlantic/Madeira", "Atlantic/Azores")),
    "italy": (("it", "en"), ("Europe/Rome",)),
    "uk_ie": (("en",), ("Europe/London", "Europe/Dublin")),
    "baltics": (("en", "ru"), ("Europe/Vilnius", "Europe/Riga", "Europe/Tallinn")),
    "europe": (("en", "de", "fr", "es", "it", "pl", "cs"), ("Europe/Amsterdam", "Europe/Copenhagen", "Europe/Oslo", "Europe/Stockholm", "Europe/Helsinki", "Europe/Bratislava", "Europe/Budapest", "Europe/Ljubljana", "Europe/Zagreb", "Europe/Belgrade", "Europe/Sarajevo", "Europe/Skopje", "Europe/Tirane", "Europe/Podgorica", "Europe/Bucharest", "Europe/Sofia", "Europe/Athens", "Europe/Chisinau", "Asia/Nicosia", "Europe/Malta", "Atlantic/Reykjavik")),
    "ukraine": (("uk", "en"), ("Europe/Kyiv",)),
    "russia": (("ru", "en"), ("Europe/Moscow", "Europe/Kaliningrad", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Omsk", "Asia/Novosibirsk", "Asia/Krasnoyarsk", "Asia/Irkutsk", "Asia/Yakutsk", "Asia/Vladivostok", "Asia/Magadan", "Asia/Kamchatka")),
    "belarus": (("be", "ru", "en"), ("Europe/Minsk",)),
    "kazakhstan": (("kk", "ru", "en"), ("Asia/Almaty", "Asia/Aqtau")),
    "central_asia": (("ru", "en"), ("Asia/Tashkent", "Asia/Samarkand", "Asia/Bishkek", "Asia/Dushanbe", "Asia/Ashgabat")),
    "georgia": (("ka", "en", "ru"), ("Asia/Tbilisi",)),
    "caucasus": (("ru", "en"), ("Asia/Yerevan", "Asia/Baku")),
    "turkey": (("tr", "en"), ("Europe/Istanbul",)),
    "china": (("zh", "en"), ("Asia/Shanghai", "Asia/Urumqi", "Asia/Hong_Kong", "Asia/Macau")),
    "japan": (("ja", "en"), ("Asia/Tokyo",)),
    "korea": (("ko", "en"), ("Asia/Seoul",)),
    "india": (("en",), ("Asia/Kolkata",)),
    "north_america": (("en", "es", "fr"), ("America/New_York", "America/Chicago", "America/Denver", "America/Phoenix", "America/Los_Angeles", "America/Anchorage", "Pacific/Honolulu", "America/Toronto", "America/Vancouver", "America/Edmonton", "America/Winnipeg", "America/Halifax", "America/St_Johns")),
    "latam": (("es", "pt", "en"), ("America/Mexico_City", "America/Bogota", "America/Lima", "America/Santiago", "America/Argentina/Buenos_Aires", "America/Caracas", "America/Guayaquil", "America/Montevideo", "America/Asuncion", "America/La_Paz", "America/Panama", "America/Costa_Rica", "America/Guatemala", "America/El_Salvador", "America/Tegucigalpa", "America/Managua", "America/Havana", "America/Santo_Domingo", "America/Puerto_Rico", "America/Tijuana", "America/Cancun")),
    "brazil": (("pt", "en"), ("America/Sao_Paulo", "America/Manaus", "America/Fortaleza", "America/Recife", "America/Bahia", "America/Belem", "America/Cuiaba", "America/Campo_Grande", "America/Porto_Velho", "America/Boa_Vista", "America/Rio_Branco", "America/Noronha")),
    "australia": (("en",), ("Australia/Sydney", "Australia/Melbourne", "Australia/Brisbane", "Australia/Adelaide", "Australia/Perth", "Australia/Darwin", "Australia/Hobart", "Pacific/Auckland")),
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
