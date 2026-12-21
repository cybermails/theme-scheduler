"""Validate local settings and calculate optional sunrise/sunset boundaries."""
from datetime import datetime, time, timedelta, timezone
import math
import re

TIME = re.compile(r'(?:[01]\d|2[0-3]):[0-5]\d')
SLUG = re.compile(r'[a-z0-9_][a-z0-9._+\-]{0,127}')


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


def in_range(value, lo, hi):
    return (type(value) in (float, int)) and lo <= value <= hi


def build_schedule(settings, day, zone=None):
    warning = []
    if not isinstance(settings, dict):
        settings = {}
        warning.append('Settings must be a JSON object; using defaults.')
    interval = settings.get('intervalMinutes', 30)
    if type(interval) is not int or not 5 <= interval <= 720:
        interval = 30
        warning.append('Invalid intervalMinutes; using 30.')
    dawn, dusk = settings.get('dayStart', '08:00'), settings.get('nightStart', '18:00')
    if (not all(isinstance(value, str) and TIME.fullmatch(value) for value in (dawn, dusk))
            or dawn == dusk):
        dawn, dusk = '08:00', '18:00'
        warning.append('Invalid or identical fixed times; using 08:00 and 18:00.')
    excluded = settings.get('excludeThemes', [])
    if not isinstance(excluded, list):
        excluded = []
        warning.append('excludeThemes must be a list of theme folder names.')
    boundaries = [{'time': dawn, 'period': 'day'}, {'time': dusk, 'period': 'night'}]
    mode = settings.get('mode', 'fixed')
    if mode == 'solar':
        lat, lon = settings.get('latitude'), settings.get('longitude')
        solar = []
        if in_range(lat, -90, 90) and in_range(lon, -180, 180):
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
            warning.append('Sunrise/sunset unavailable; using fixed times.')
    elif mode != 'fixed':
        mode = 'fixed'
        warning.append('Unknown schedule mode; using fixed times.')
    rotation_pool = settings.get('rotationPool')
    if rotation_pool not in ('light', 'dark'):
        rotation_pool = 'scheduled'
    return {'rotationPool': rotation_pool, 'mode': mode, 'date': day.isoformat(), 'intervalMinutes': interval, 'boundaries': boundaries,
            'excludeThemes': sorted({x for x in excluded if isinstance(x, str) and SLUG.fullmatch(x)}),
            'warning': ' '.join(warning)}
