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

    def test_city_changes_coordinates_but_not_the_system_clock(self):
        day, zone = date(2026, 7, 15), ZoneInfo('America/Chicago')
        settings = {'mode': 'solar', 'solarCity': 'us-denver'}
        result = build_schedule(settings, day, zone)
        local_times = [event.strftime('%H:%M') for event in solar_events(day, 39.74, -104.99, zone)]
        self.assertEqual([row['time'] for row in result['boundaries'] if row['dayOffset'] == 0], local_times)
        self.assertNotEqual(result['boundaries'], build_schedule({'mode':'solar'}, day, zone)['boundaries'])
        self.assertEqual(settings['solarCity'], 'us-denver')
        self.assertNotIn('solarCity', result)
        self.assertNotIn('us-denver', json.dumps(result))

    def test_fixed_am_pm_is_equivalent_to_existing_settings(self):
        day = date(2026, 1, 15)
        legacy = build_schedule({'dayStart':'00:00', 'nightStart':'12:00'}, day)
        self.assertEqual(build_schedule({'dayStart':'12:00 AM', 'nightStart':'12:00 PM'}, day), legacy)
        for invalid in ('13:00 PM', '0:00 AM', '12:60 PM', '8:00 PM'):
            result = build_schedule({'dayStart':invalid, 'nightStart':'20:00'}, day)
            self.assertIn('8:00 AM and 6:00 PM', result['warning'])

    def test_empty_or_unknown_city_uses_reference_location(self):
        day, zone = date(2026, 1, 15), ZoneInfo('America/Chicago')
        original = build_schedule({'mode':'solar'}, day, zone)
        self.assertEqual(build_schedule({'mode':'solar', 'solarCity':''}, day, zone), original)
        for invalid in ('obsolete-city', []):
            result = build_schedule({'mode':'solar', 'solarCity':invalid}, day, zone)
            self.assertEqual(result['boundaries'], original['boundaries'])
            self.assertIn('system time zone', result['warning'])
