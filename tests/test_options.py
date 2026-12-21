import json
import unittest
from datetime import date
from unittest.mock import patch
from zoneinfo import ZoneInfo

from scheduler_options import build_schedule, solar_events


class SettingsTests(unittest.TestCase):
    def test_solar_uses_timezone_without_coordinates(self):
        result = build_schedule({'mode':'solar'}, date(2026, 1, 15), ZoneInfo('Pacific/Auckland'))
        self.assertEqual(result['mode'], 'solar')
        self.assertEqual(len(result['boundaries']), 6)
        self.assertNotIn('Pacific/Auckland', json.dumps(result))

    def test_timezone_without_reference_location_uses_fixed_times(self):
        result = build_schedule({'mode':'solar'}, date(2026, 1, 15), ZoneInfo('Etc/UTC'))
        self.assertEqual(result['mode'], 'fixed')
        self.assertIn('time zone', result['warning'])

    def test_fixed_defaults_and_custom_options(self):
        self.assertEqual(build_schedule({}, date(2026, 4, 1))['intervalMinutes'], 30)
        result = build_schedule({'intervalMinutes': 15, 'dayStart': '09:15', 'nightStart': '20:20',
                                 'excludeThemes': ['dawn', 'dawn', '../unsafe']}, date(2026, 4, 1))
        self.assertEqual(result['intervalMinutes'], 15)
        self.assertEqual([e['time'] for e in result['boundaries']], ['09:15', '20:20'])
        self.assertEqual(result['excludeThemes'], ['dawn'])

    def test_bad_values_fall_back(self):
        result = build_schedule({'intervalMinutes': True, 'dayStart': '24:99', 'nightStart': '08:00'}, date(2026, 4, 1))
        self.assertEqual(result['intervalMinutes'], 30)
        self.assertEqual([e['time'] for e in result['boundaries']], ['08:00', '18:00'])
        self.assertTrue(result['warning'])

    def test_solar_uses_local_date_and_dst_across_utc_midnight(self):
        zone = ZoneInfo('Pacific/Auckland')
        day = date(2026, 1, 15)
        dawn, dusk = solar_events(day, -36.85, 174.76, zone)
        self.assertEqual((dawn.date(), dusk.date()), (day, day))
        self.assertEqual(dawn.utcoffset().total_seconds(), 13 * 3600)
        self.assertTrue(5 <= dawn.hour <= 7)
        self.assertTrue(20 <= dusk.hour <= 22)
        july_dawn, _ = solar_events(date(2026, 7, 15), -36.85, 174.76, zone)
        self.assertEqual(july_dawn.utcoffset().total_seconds(), 12 * 3600)

    def test_solar_keeps_yesterdays_sunset_and_falls_back_at_poles(self):
        with patch('scheduler_options.solar_events', side_effect=[None, None, None]):
            result = build_schedule({'mode':'solar'}, date(2026, 6, 20), ZoneInfo('Pacific/Auckland'))
        self.assertEqual(result['mode'], 'fixed')
        self.assertEqual([e['time'] for e in result['boundaries']], ['08:00', '18:00'])
        result = build_schedule({'mode':'solar'}, date(2026, 6, 20), ZoneInfo('Pacific/Auckland'))
        self.assertEqual(result['mode'], 'solar')
        self.assertEqual([e['dayOffset'] for e in result['boundaries']], [-1, -1, 0, 0, 1, 1])
        self.assertNotIn('latitude', result)
        self.assertNotIn('longitude', result)
