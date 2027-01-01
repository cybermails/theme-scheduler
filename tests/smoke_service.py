"""Isolated Quickshell integration test; never invokes the real theme setter."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

SOURCE = Path(os.environ.get('SCHEDULER_TEST_SOURCE') or Path(__file__).resolve().parents[1]).resolve()
TARGET = 'io.github.cybermails.theme-scheduler'


def executable(path, script):
    path.write_text(script)
    path.chmod(0o755)


with tempfile.TemporaryDirectory() as directory:
    base = Path(directory)
    plugin = base / 'plugin'
    plugin.mkdir()
    for file in ('Service.qml', 'ScheduleModel.js', 'theme_discovery.py', 'theme_fingerprint.py',
                 'scheduler_options.py', 'solar_cities.json', 'schedule.json'):
        shutil.copyfile(SOURCE / file, plugin / file)
    for name, mode in (('test-day', 'light'), ('test-night', 'dark'), ('unclear', '')):
        theme = base / 'themes' / name
        theme.mkdir(parents=True)
        (theme / 'colors.toml').write_text(f'mode = "{mode}"' if mode else '')
    bin_dir = base / 'bin'
    bin_dir.mkdir()
    executable(bin_dir / 'omarchy-theme-set', '#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/calls"\n')
    executable(bin_dir / 'omarchy-theme-bg-next', '#!/bin/sh\nprintf "wallpaper\\n" >> "$HOME/wallpaper-calls"\n')
    executable(bin_dir / 'notify-send', '#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/notices"\nprintf "ignore\\n"\n')
    runtime = base / 'run'
    runtime.mkdir(mode=0o700)
    settings = base / 'config' / 'omarchy' / TARGET / 'schedule.json'
    settings.parent.mkdir(parents=True)
    settings.write_text('{"intervalMinutes":45,"dayStart":"09:15","nightStart":"21:15"}')
    harness = base / 'shell.qml'
    harness.write_text('import Quickshell\nimport "plugin" as Candidate\nShellRoot {\n'
                       f'Candidate.Service {{ manifest: ({{ __sourceDir: {json.dumps(str(plugin))} }}) }}\n}}\n')
    env = {**os.environ, 'HOME': directory, 'XDG_STATE_HOME': str(base / 'state'),
           'XDG_CONFIG_HOME': str(base / 'config'), 'XDG_RUNTIME_DIR': str(runtime),
           'QT_QPA_PLATFORM': 'offscreen', 'PATH': f'{bin_dir}:/usr/bin', 'OMARCHY_PATH': directory,
           'OMARCHY_PACKAGED_THEMES_PATH': str(base / 'themes'), 'TZ': 'America/New_York'}
    env.pop('QS_CONFIG_PATH', None)
    env.pop('QS_CONFIG_NAME', None)
    env.pop('DBUS_SESSION_BUS_ADDRESS', None)
    with (base / 'shell.log').open('w+') as log:
        process = subprocess.Popen(['quickshell', '-p', str(harness)], env=env, stdout=log, stderr=log)
        try:
            def ipc(method, *args):
                return subprocess.check_output(['quickshell', '-p', str(harness), 'ipc', 'call', TARGET, method, *args], env=env, text=True, stderr=subprocess.DEVNULL, timeout=3).strip()

            def await_status(predicate):
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        status = json.loads(ipc('status'))
                        if predicate(status):
                            return status
                    except (subprocess.CalledProcessError, json.JSONDecodeError):
                        pass
                    time.sleep(.1)
                log.seek(0)
                raise AssertionError(log.read())

            status = await_status(lambda s: s['discoveryReady'] and len(s['schedule']) == 2)
            assert not status['enabled'] and not status['running'], status
            assert status['intervalMinutes'] == 45 and status['schedule'][0]['time'] == '09:15', status
            assert status['themeCounts'] == {'light':1,'dark':1,'pending':1}, status
            assert not (base / 'calls').exists() and not (base / 'notices').exists()
            assert ipc('reviewThemes') == 'checking for themes to review'
            await_status(lambda s: s['themeCounts']['pending'] == 0)
            assert 'Review new theme: unclear' in (base / 'notices').read_text()
            settings.write_text('{"rotationPool":"light"}')
            assert ipc('reload') == 'reloaded'
            assert await_status(lambda s: s['rotationPool'] == 'light')['iconPeriod'] == 'day'
            assert ipc('nextWallpaper') == 'working'
            await_status(lambda s: s['manualResult'] == 'wallpaperDone' and not s['enabled'])
            assert (base / 'wallpaper-calls').read_text().strip() == 'wallpaper'
            assert not (base / 'calls').exists()
            assert ipc('nextTheme') == 'working'
            await_status(lambda s: s['manualResult'] == 'themeDone' and not s['enabled'])
            assert (base / 'calls').read_text().strip() == 'test-day'
            current = base / '.local/state/omarchy/current/theme.name'
            current.parent.mkdir(parents=True)
            current.write_text('test-day\n')
            assert ipc('nextTheme') == 'working'
            await_status(lambda s: s['manualResult'] == 'singleTheme' and not s['enabled'])
            assert ipc('setPool', 'dark') == 'working'
            status = await_status(lambda s: s['rotationPool'] == 'dark' and s['manualResult'] == 'poolSaved')
            assert not status['enabled'] and status['iconPeriod'] == 'night'
            assert (base / 'calls').read_text().splitlines() == ['test-day', 'test-night']
            current.write_text('test-night\n')
            assert ipc('setPool', 'light') == 'working'
            status = await_status(lambda s: s['rotationPool'] == 'light' and s['manualResult'] == 'poolSaved')
            assert not status['enabled'] and status['iconPeriod'] == 'day'
            assert (base / 'calls').read_text().splitlines() == ['test-day', 'test-night', 'test-day']
            current.write_text('test-day\n')
            assert ipc('setPool', 'light') == 'working'
            await_status(lambda s: s['manualResult'] == 'poolAlreadyMatches')
            assert (base / 'calls').read_text().splitlines() == ['test-day', 'test-night', 'test-day']
            assert ipc('setPool', 'scheduled') == 'working'
            status = await_status(lambda s: s['rotationPool'] == 'scheduled' and s['manualResult'] in ('poolSaved', 'poolAlreadyMatches'))
            assert not status['enabled'] and status['intervalMinutes'] == 30
            saved = json.loads(settings.read_text())
            assert saved == {'rotationPool': 'scheduled'}, saved
            for mode in ('fixed', 'solar'):
                timing = {'mode': mode, 'dayStart': '09:15', 'nightStart': '21:15',
                          'intervalMinutes': 45, 'solarCity': 'us-denver'}
                settings.write_text(json.dumps(timing))
                assert ipc('reload') == 'reloaded'
                status = await_status(lambda s: s['intervalMinutes'] == 45 and s['scheduleMode'] == mode)
                expected = 'day' if status['iconPeriod'] == 'day' else 'night'
                opposite = 'night' if expected == 'day' else 'day'
                forced = 'dark' if opposite == 'night' else 'light'
                current.write_text(f'test-{expected}\n')
                assert ipc('setPool', forced) == 'working'
                await_status(lambda s: s['rotationPool'] == forced and s['manualResult'] == 'poolSaved')
                current.write_text(f'test-{opposite}\n')
                assert ipc('setPool', 'scheduled') == 'working'
                status = await_status(lambda s: s['rotationPool'] == 'scheduled' and s['manualResult'] == 'poolSaved')
                assert (base / 'calls').read_text().splitlines()[-2:] == [f'test-{opposite}', f'test-{expected}'], 'Scheduled did not restore its current pool'
                assert not status['enabled'] and json.loads(settings.read_text()) == {**timing, 'rotationPool': 'scheduled'}
                current.write_text(f'test-{expected}\n')
                before = (base / 'calls').read_text()
                assert ipc('setPool', 'scheduled') == 'working'
                await_status(lambda s: s['manualResult'] == 'poolAlreadyMatches')
                assert (base / 'calls').read_text() == before
            settings.write_text('{"rotationPool":"scheduled"}')
            assert ipc('reload') == 'reloaded'
            await_status(lambda s: s['intervalMinutes'] == 30 and s['scheduleMode'] == 'fixed')
            (base / 'calls').unlink()
            assert ipc('setEnabled', 'true') == 'enabling'
            enabled_file = base / 'state' / 'omarchy' / TARGET / 'enabled.json'
            status = await_status(lambda s: s['running'] and (base / 'calls').is_file() and enabled_file.is_file())
            assert (base / 'calls').read_text().strip() == status['currentTheme']
            assert enabled_file.read_text().strip() == 'true'
            settings.write_text('{"mode":"solar","intervalMinutes":20,"rotationPool":"dark"}')
            assert ipc('reload') == 'reloaded'
            status = await_status(lambda s: s['scheduleMode'] == 'solar')
            assert status['iconPeriod'] == 'night'
            assert status['intervalMinutes'] == 20 and len(status['schedule']) == 2, status
            assert not status['scheduleWarning'] and 'latitude' not in status and 'longitude' not in status, status
            state_folder = enabled_file.parent
            saved_state = state_folder.with_name('held-state')
            state_folder.rename(saved_state)
            state_folder.write_text('blocked for the failure-path test')
            assert ipc('setEnabled', 'false') == 'paused; saving'
            await_status(lambda s: not s['running'] and not s['settingsSaved'])
            deadline = time.monotonic() + 3
            while 'rotation setting not saved' not in (base / 'notices').read_text() and time.monotonic() < deadline:
                time.sleep(.05)
            assert 'rotation setting not saved' in (base / 'notices').read_text()
            state_folder.unlink()
            saved_state.rename(state_folder)
            assert ipc('setEnabled', 'false') == 'paused; saving'
            await_status(lambda s: not s['running'] and s['settingsSaved'])
            assert enabled_file.read_text().strip() == 'false'
            print('Quickshell: startup, review, rotation, solar reload, and pause-save failure verified')
        finally:
            process.terminate()
            process.wait(timeout=5)
