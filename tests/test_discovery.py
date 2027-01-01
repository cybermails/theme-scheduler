import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HELPER = Path(__file__).resolve().parents[1] / 'theme_discovery.py'

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = {**os.environ, 'HOME': temp.name, 'OMARCHY_PATH': temp.name,
                    'OMARCHY_PACKAGED_THEMES_PATH': temp.name + '/themes', 'XDG_STATE_HOME': temp.name + '/state',
                    'XDG_CONFIG_HOME': temp.name + '/config', 'PATH': temp.name + ':/usr/bin'}

    def theme(self, name, colors, custom=False):
        folder = self.home / ('.config/omarchy/themes' if custom else 'themes') / name
        folder.mkdir(parents=True)
        (folder / 'colors.toml').write_text(colors)
        return folder

    def helper(self, *args):
        return subprocess.check_output(['/usr/bin/python3', '-B', str(HELPER), *args], env=self.env, text=True, timeout=8)

    def test_classification_and_conflicting_metadata(self):
        self.theme('daylight', 'mode = "light"')
        self.theme('nightfall', 'background = "#141414"\nforeground = "#eeeeee"')
        self.theme('unclear', 'mode = "light"\nbackground = "#141414"\nforeground = "#eeeeee"')
        self.assertEqual(json.loads(self.helper('scan')), {'light':['daylight'], 'dark':['nightfall'], 'pending':['unclear']})

    def test_solar_display_is_separate_from_saved_fixed_times(self):
        path = self.home / 'config/omarchy/io.github.cybermails.theme-scheduler/schedule.json'
        path.parent.mkdir(parents=True)
        settings = {'mode':'fixed', 'dayStart':'03:01', 'nightStart':'23:59', 'intervalMinutes':30}
        path.write_text(json.dumps(settings))
        self.env['TZ'] = 'Pacific/Auckland'
        before = json.loads(self.helper('popup-settings'))
        self.assertEqual(before['settings']['dayStart'], '03:01')
        self.assertRegex(before['solarTimes']['sunrise'], r'^\d\d:\d\d$')
        self.assertNotEqual(before['solarTimes']['sunrise'], '03:01')
        settings['mode'] = 'solar'
        path.write_text(json.dumps(settings))
        plan = json.loads(self.helper('get-schedule'))
        shown = json.loads(self.helper('popup-settings'))
        today = {row['period']: row['time'] for row in plan['boundaries'] if row.get('dayOffset') == 0}
        self.assertEqual(shown['solarTimes'], {'sunrise':today['day'], 'sunset':today['night']})
        self.assertEqual(shown['settings']['nightStart'], '23:59')
        subprocess.run(['/usr/bin/python3', '-B', str(HELPER), 'popup-save'],
                       env=self.env, input=json.dumps(shown['settings']) + '\n',
                       text=True, check=True, capture_output=True, timeout=8)
        saved = json.loads(path.read_text())
        self.assertEqual((saved['dayStart'], saved['nightStart']), ('03:01', '23:59'))
        self.assertNotIn('solarTimes', saved)
        self.env['TZ'] = 'Etc/UTC'
        fallback = json.loads(self.helper('popup-settings'))
        self.assertIsNone(fallback['solarTimes'])
        self.assertEqual(fallback['settings']['mode'], 'solar')
        self.assertEqual(json.loads(self.helper('get-schedule'))['mode'], 'fixed')

    def test_city_preview_does_not_save_and_city_round_trips(self):
        path = self.home / 'config/omarchy/io.github.cybermails.theme-scheduler/schedule.json'
        self.env['TZ'] = 'America/Chicago'
        default = json.loads(self.helper('popup-settings'))
        self.assertIn({'value':'us-denver', 'label':'Denver, CO, US'}, default['cityOptions'])
        result = json.loads(self.helper('popup-solar-preview', 'us-denver'))
        self.assertNotEqual(result['solarTimes'], default['solarTimes'])
        self.assertFalse(path.exists())
        form = {**default['settings'], 'mode':'solar', 'solarCity':'us-denver'}
        args = ['/usr/bin/python3', '-B', str(HELPER), 'popup-save']

        def save(city, check=True):
            return subprocess.run(args, env=self.env, input=json.dumps({**form, 'solarCity':city}) + '\n',
                                  text=True, check=check, capture_output=True, timeout=8)

        self.assertEqual(json.loads(save('us-denver').stdout)['solarTimes'], result['solarTimes'])
        self.assertEqual(json.loads(self.helper('popup-settings'))['settings']['solarCity'], 'us-denver')
        before = path.read_bytes()
        self.assertNotEqual(save('../not-a-city', check=False).returncode, 0)
        self.assertEqual(path.read_bytes(), before)
        self.assertNotIn('us-denver', self.helper('get-schedule'))
        self.assertEqual(json.loads(save('').stdout)['solarTimes'], default['solarTimes'])
        self.assertNotIn('solarCity', json.loads(path.read_text()))

    def test_review_saves_explicit_choice(self):
        self.theme('unclear', '')
        fake = self.home / 'notify-send'
        fake.write_text('#!/bin/sh\nprintf "ignore\\n"\n')
        fake.chmod(0o755)
        self.helper('review', 'unclear')
        self.assertEqual(json.loads(self.helper('scan'))['pending'], [])
        state = self.home / 'state/omarchy/io.github.cybermails.theme-scheduler/theme-choices.json'
        self.assertEqual(json.loads(state.read_text()), {'unclear':'ignore'})

    def test_custom_themes_require_approval_and_folder_replacement_invalidates_it(self):
        original = self.theme('external', 'mode = "light"', custom=True)
        self.assertEqual(json.loads(self.helper('scan')), {'light':[], 'dark':[], 'pending':['external']})
        fake = self.home / 'notify-send'
        fake.write_text('#!/bin/sh\nprintf "light\\n"\n')
        fake.chmod(0o755)
        self.helper('review', 'external')
        self.assertEqual(json.loads(self.helper('scan'))['light'], ['external'])
        setter = self.home / 'bin' / 'omarchy-theme-set'
        setter.parent.mkdir()
        setter.write_text('#!/bin/sh\nprintf "%s\\n" "$1"\n')
        setter.chmod(0o755)
        self.assertEqual(self.helper('apply', 'external', 'light').strip(), 'external')
        original.rename(self.home / 'old-external')
        self.theme('external', 'mode = "light"', custom=True)
        self.assertEqual(json.loads(self.helper('scan'))['pending'], ['external'])
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.helper('apply', 'external', 'light')
        self.assertEqual(failure.exception.returncode, 2)

    def test_linked_and_oversize_settings_are_not_read(self):
        override = self.home / 'config/omarchy/io.github.cybermails.theme-scheduler/schedule.json'
        override.parent.mkdir(parents=True)
        elsewhere = self.home / 'elsewhere'
        elsewhere.write_text('{"intervalMinutes":55}')
        override.symlink_to(elsewhere)
        self.assertEqual(json.loads(self.helper('get-schedule'))['intervalMinutes'], 30)
        override.unlink()
        override.write_text(' ' * 70000 + '{"intervalMinutes":55}')
        self.assertEqual(json.loads(self.helper('get-schedule'))['intervalMinutes'], 30)

    def test_starts_paused_and_persists_only_in_xdg_state(self):
        self.assertIs(json.loads(self.helper('get-enabled')), False)
        self.helper('set-enabled', 'true')
        self.assertIs(json.loads(self.helper('get-enabled')), True)
        self.assertTrue((self.home / 'state/omarchy/io.github.cybermails.theme-scheduler/enabled.json').is_file())

    def test_local_schedule_override_wins(self):
        self.assertEqual(json.loads(self.helper('get-schedule'))['boundaries'][0]['time'], '08:00')
        override = self.home / 'config/omarchy/io.github.cybermails.theme-scheduler/schedule.json'
        override.parent.mkdir(parents=True)
        override.write_text('{"dayStart":"10:00","intervalMinutes":45,"excludeThemes":["test-light","test-unknown"]}')
        result = json.loads(self.helper('get-schedule'))
        self.assertEqual(result['boundaries'][0]['time'], '10:00')
        self.assertEqual(result['intervalMinutes'], 45)
        self.theme('test-light', 'mode = "light"')
        self.theme('test-unknown', '')
        self.assertEqual(json.loads(self.helper('scan')), {'light':[], 'dark':[], 'pending':[]})

    def test_popup_settings_save_preserves_exclusions_and_rejects_invalid_values(self):
        path = self.home / 'config/omarchy/io.github.cybermails.theme-scheduler/schedule.json'
        path.parent.mkdir(parents=True)
        path.write_text('{"excludeThemes":["hidden"]}')
        settings = {'mode':'solar', 'dayStart':'07:15', 'nightStart':'19:30', 'intervalMinutes':45}
        args = ['/usr/bin/python3', '-B', str(HELPER), 'popup-save']
        subprocess.run(args, env=self.env, input=json.dumps(settings) + '\n', text=True, check=True, capture_output=True)
        saved = json.loads(self.helper('popup-settings'))['settings']
        self.assertEqual(saved, {**settings, 'excludeThemes':['hidden'], 'rotationPool':'scheduled'})
        rejected = subprocess.run(args, env=self.env, input=json.dumps({**settings,'intervalMinutes':0}) + '\n', text=True, capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertEqual(json.loads(path.read_text()), saved)
        subprocess.run(args, env=self.env, input=json.dumps({**settings, 'rotationPool':'dark'}) + '\n',
                       text=True, check=True, capture_output=True)
        self.assertEqual(json.loads(self.helper('get-schedule'))['rotationPool'], 'dark')
        self.assertEqual(json.loads(self.helper('popup-settings'))['settings']['rotationPool'], 'dark')

    def test_popup_review_does_not_approve_replaced_theme(self):
        old = self.theme('external', 'mode = "dark"', custom=True)
        [item] = json.loads(self.helper('popup-review'))['items']
        self.assertEqual((item['slug'], item['hint']), ('external', 'dark'))
        old.rename(self.home / 'old-external')
        self.theme('external', 'mode = "light"', custom=True)
        result = subprocess.run(['/usr/bin/python3', '-B', str(HELPER), 'popup-decide', 'external', item['stamp'], 'dark'],
                                env=self.env, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(self.helper('scan'))['pending'], ['external'])
        [item] = json.loads(self.helper('popup-review'))['items']
        self.helper('popup-decide', 'external', item['stamp'], 'light')
        self.assertEqual(json.loads(self.helper('scan'))['light'], ['external'])

    def test_nested_same_size_edit_requires_review_before_apply(self):
        folder = self.theme('external', 'mode = "light"', custom=True)
        (folder / 'overrides').mkdir()
        applied = folder / 'overrides' / 'theme.conf'
        applied.write_text('before')
        stamp = json.loads(self.helper('popup-review'))['items'][0]['stamp']
        self.helper('popup-decide', 'external', stamp, 'light')
        setter = self.home / 'bin/omarchy-theme-set'
        setter.parent.mkdir()
        setter.write_text('#!/bin/sh\nprintf "%s\\n" "$1"\n')
        setter.chmod(0o755)
        self.assertEqual(self.helper('apply', 'external', 'light').strip(), 'external')
        original = applied.stat()
        applied.write_text('edited')
        os.utime(applied, ns=(original.st_atime_ns, original.st_mtime_ns))
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.helper('apply', 'external', 'light')
        self.assertEqual(failure.exception.returncode, 2)
        [item] = json.loads(self.helper('popup-review'))['items']
        self.assertNotEqual(item['stamp'], stamp)
        self.helper('popup-decide', 'external', item['stamp'], 'light')
        self.assertEqual(self.helper('apply', 'external', 'light').strip(), 'external')

    def test_approval_binds_base_theme_and_external_background(self):
        base = self.theme('overlay', 'mode = "dark"')
        self.theme('overlay', 'mode = "dark"', custom=True)
        bg = self.home / '.config/omarchy/backgrounds/overlay'
        bg.mkdir(parents=True)
        (bg / 'wall.png').write_bytes(b'original')
        [item] = json.loads(self.helper('popup-review'))['items']
        self.helper('popup-decide', 'overlay', item['stamp'], 'dark')
        (base / 'colors.toml').write_text('mode = "light"')
        self.assertIn('overlay', json.loads(self.helper('scan'))['pending'])
        [item] = json.loads(self.helper('popup-review'))['items']
        self.helper('popup-decide', 'overlay', item['stamp'], 'dark')
        (bg / 'wall.png').write_bytes(b'replaced')
        self.assertIn('overlay', json.loads(self.helper('scan'))['pending'])

    def test_legacy_approval_requires_review_but_ignore_survives(self):
        self.theme('external', 'mode = "light"', custom=True)
        self.theme('ignored', 'mode = "dark"', custom=True)
        choices = self.home / 'state/omarchy/io.github.cybermails.theme-scheduler/theme-choices.json'
        choices.parent.mkdir(parents=True)
        choices.write_text(json.dumps({'external': {'stamp': 'custom:1:2:3', 'mode': 'light'},
                                       'ignored': 'ignore'}))
        self.assertEqual(json.loads(self.helper('scan')), {'light': [], 'dark': [], 'pending': ['external']})

    def test_unbounded_or_linked_inputs_cannot_be_approved(self):
        folder = self.theme('external', 'mode = "light"', custom=True)
        other = self.home / 'not-a-theme'
        other.write_text('outside the theme folder')
        with (folder / 'large.bin').open('wb') as stream:
            stream.truncate(128 * 1024 * 1024 + 1)
        for problem in ['oversized file', 'linked file', 'special file']:
            with self.subTest(problem=problem):
                review = json.loads(self.helper('popup-review'))
                self.assertEqual(review['items'], [])
                self.assertEqual(review['blockedCount'], 1)
            if problem == 'oversized file':
                (folder / 'large.bin').unlink()
                (folder / 'asset').symlink_to(other)
            elif problem == 'linked file':
                (folder / 'asset').unlink()
                os.mkfifo(folder / 'asset')
