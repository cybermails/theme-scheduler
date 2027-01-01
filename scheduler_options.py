"""Validate local settings and calculate optional sunrise/sunset boundaries."""
import os
import json
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from datetime import datetime, time, timedelta, timezone
import math
import re

TIME = re.compile(r'(?:[01]\d|2[0-3]):[0-5]\d')
TIME_AM_PM = re.compile(r'(0?[1-9]|1[0-2]):([0-5][0-9])\s*(AM|PM)', re.ASCII | re.IGNORECASE)


def canonical_time(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if TIME.fullmatch(value):
        return value
    match = TIME_AM_PM.fullmatch(value)
    if match:
        hour = int(match[1]) % 12 + (12 if match[3].upper() == 'PM' else 0)
        return f'{hour:02d}:{match[2]}'
    return None
SLUG = re.compile(r'[a-z0-9_][a-z0-9._+\-]{0,127}')

_CITIES_PATH = Path(__file__).with_name('solar_cities.json')
@lru_cache(maxsize=1)
def solar_cities():
    try:
        rows = json.loads(_CITIES_PATH.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(rows, dict):
        return {}
    return {key: entry for key, entry in rows.items() if SLUG.fullmatch(key) and isinstance(entry, dict)
            and isinstance(entry.get('label'), str) and entry['label']
            and type(entry.get('latitude')) in (int, float) and -90 <= entry['latitude'] <= 90
            and type(entry.get('longitude')) in (int, float) and -180 <= entry['longitude'] <= 180}


def solar_events(day, latitude, longitude, zone=None):
    """Approximate sunrise/sunset on the given local date; None for polar days.

    Uses NOAA's fractional-year approximation and standard 90.833° zenith.
    Select events by their local date after UTC conversion, including DST.
    """
    result = [None, None]
    lat = math.radians(latitude)
    for offset in (-1, 0, 1):
        base_day = day + timedelta(days=offset)
        gamma = 2 * math.pi * (base_day.timetuple().tm_yday - 1) / 365
        equation = 229.18 * (0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
                             - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma))
        decl = (0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
                - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
                - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma))
        divisor = math.cos(lat) * math.cos(decl)
        if abs(divisor) < 1e-9:
            continue
        cosine = (math.cos(math.radians(90.833)) - math.sin(lat) * math.sin(decl)) / divisor
        if not -1 < cosine < 1:
            continue
        half_day = 4 * math.degrees(math.acos(cosine))
        noon = 720 - 4 * longitude - equation
        midnight = datetime.combine(base_day, time.min, timezone.utc)
        for index, minute in enumerate((noon - half_day, noon + half_day)):
            event = (midnight + timedelta(minutes=round(minute))).astimezone(zone)
            if event.date() == day:
                result[index] = event
    dawn, dusk = result
    return (dawn, dusk) if dawn and dusk and dawn < dusk else None


ZONE_ROOT = Path('/usr/share/zoneinfo')


def local_zone():
    configured = os.environ.get('TZ')
    try:
        if configured is not None:
            key = configured.removeprefix(':')
            if key.startswith('/'):
                key = str(Path(key).resolve(strict=True).relative_to(ZONE_ROOT))
        else:
            key = str(Path('/etc/localtime').resolve(strict=True).relative_to(ZONE_ROOT))
        return ZoneInfo(key)
    except (OSError, ValueError, ZoneInfoNotFoundError):
        return None


def reference_coordinates(zone):
    key = getattr(zone, 'key', None)
    if not key:
        return None
    try:
        canonical = str((ZONE_ROOT / key).resolve(strict=True).relative_to(ZONE_ROOT))
    except (OSError, ValueError):
        canonical = key
    for table in ('zone1970.tab', 'zone.tab'):
        try:
            with (ZONE_ROOT / table).open(encoding='utf-8') as rows:
                for line in rows:
                    fields = line.rstrip().split('\t')
                    if line.startswith('#') or len(fields) < 3 or fields[2] not in (key, canonical):
                        continue
                    match = re.fullmatch(r'([+-])(\d{2})(\d{2})(\d{2})?([+-])(\d{3})(\d{2})(\d{2})?', fields[1])
                    if not match:
                        continue
                    parts = match.groups()
                    def degrees(sign, deg, minute, second):
                        return (-1 if sign == '-' else 1) * (int(deg) + int(minute) / 60 + int(second or 0) / 3600)
                    return degrees(*parts[:4]), degrees(*parts[4:])
        except (OSError, UnicodeError):
            continue
    return None


def build_schedule(settings, day, zone=None):
    warning = []
    if not isinstance(settings, dict):
        settings = {}
        warning.append('Settings must be a JSON object; using defaults.')
    interval = settings.get('intervalMinutes', 30)
    if type(interval) is not int or not 5 <= interval <= 720:
        interval = 30
        warning.append('Invalid intervalMinutes; using 30.')
    dawn = canonical_time(settings.get('dayStart', '08:00'))
    dusk = canonical_time(settings.get('nightStart', '18:00'))
    if not dawn or not dusk or dawn == dusk:
        dawn, dusk = '08:00', '18:00'
        warning.append('Invalid or identical fixed times; using 8:00 AM and 6:00 PM.')
    excluded = settings.get('excludeThemes', [])
    if not isinstance(excluded, list):
        excluded = []
        warning.append('excludeThemes must be a list of theme folder names.')
    boundaries = [{'time': dawn, 'period': 'day'}, {'time': dusk, 'period': 'night'}]
    mode = settings.get('mode', 'fixed')
    if mode == 'solar':
        zone = zone if zone is not None else local_zone()
        city_id = settings.get('solarCity', '')
        city = solar_cities().get(city_id) if isinstance(city_id, str) and city_id else None
        if city_id != '' and not city:
            warning.append('Saved city unavailable; using system time zone.')
        coords = (city['latitude'], city['longitude']) if city else reference_coordinates(zone)
        solar = []
        if coords:
            lat, lon = coords
            for offset in (-1, 0, 1):
                events = solar_events(day + timedelta(days=offset), lat, lon, zone)
                if not events:
                    break
                for period, event in zip(('day', 'night'), events):
                    solar.append({'time': event.strftime('%H:%M'), 'period': period, 'dayOffset': offset})
        if len(solar) == 6:
            boundaries = solar
        else:
            mode = 'fixed'
            if city:
                warning.append('Sunrise/sunset unavailable for the solar city and date; using fixed times.')
            else:
                warning.append('Sunrise/sunset unavailable for the system time zone and date; using fixed times.')
    elif mode != 'fixed':
        mode = 'fixed'
        warning.append('Unknown schedule mode; using fixed times.')
    rotation_pool = settings.get('rotationPool')
    if rotation_pool not in ('light', 'dark'):
        rotation_pool = 'scheduled'
    return {'rotationPool': rotation_pool, 'mode': mode, 'date': day.isoformat(), 'intervalMinutes': interval, 'boundaries': boundaries,
            'excludeThemes': sorted({x for x in excluded if isinstance(x, str) and SLUG.fullmatch(x)}),
            'warning': ' '.join(warning)}
