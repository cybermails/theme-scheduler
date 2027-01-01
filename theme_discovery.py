"""Discover installed Omarchy themes and persist explicit review choices."""
import fcntl
from datetime import date
import json
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from scheduler_options import build_schedule, canonical_time, solar_cities, SLUG
from theme_fingerprint import fingerprint, PREFIX

HOME = Path.home()
OMARCHY = Path(os.environ.get('OMARCHY_PATH') or '/usr/share/omarchy')
PACKAGED = Path(os.environ.get('OMARCHY_PACKAGED_THEMES_PATH') or '/usr/share/omarchy/themes')
PLUGIN_ID = 'io.github.cybermails.theme-scheduler'
STATE = Path(os.environ.get('XDG_STATE_HOME') or HOME / '.local/state') / 'omarchy' / PLUGIN_ID
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME') or HOME / '.config') / 'omarchy' / PLUGIN_ID
SCHEDULE = CONFIG / 'schedule.json'
CHOICES = STATE / 'theme-choices.json'
ENABLED = STATE / 'enabled.json'
MODES = ('light', 'dark')
DECISIONS = (*MODES, 'ignore')
CUSTOM = HOME / '.config/omarchy/themes'
READ_LIMIT = 65536


def read_regular(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('expected a regular file')
        data = stream.read(READ_LIMIT + 1)
    if len(data) > READ_LIMIT:
        raise ValueError('file exceeds size limit')
    return data.decode('utf-8')


def capture(command, timeout):
    deadline = time.monotonic() + timeout
    data = bytearray()
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process, selectors.DefaultSelector() as selector:
        assert process.stdout is not None
        try:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise subprocess.TimeoutExpired(command, timeout)
                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > READ_LIMIT:
                    raise ValueError('command output exceeds size limit')
            status = process.wait(timeout=max(0, deadline - time.monotonic()))
            if status:
                raise subprocess.CalledProcessError(status, command)
        finally:
            if process.poll() is None:
                process.kill()
    return data.decode('utf-8')


def ensure_state():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = STATE.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError('unsafe scheduler state directory')


def theme_stamp(slug):
    """Identify the theme directories Omarchy would use; none are executed here."""
    if not SLUG.fullmatch(slug):
        return None
    entries = []
    installed = False
    for label, root in (('custom', CUSTOM), ('omarchy', OMARCHY / 'themes'), ('packaged', PACKAGED)):
        try:
            info = (root / slug).lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(info.st_mode):
            return None
        if label != 'packaged':
            installed = True
        entries.append(f'{label}:{info.st_dev}:{info.st_ino}:{info.st_ctime_ns}')
    return '|'.join(entries) if installed else None


def approval_stamp(slug, deadline=float('inf')):
    if not theme_stamp(slug):
        return None
    layers = [('base', OMARCHY / 'themes', (slug,), False),
              ('overlay', CUSTOM, (slug,), True),
              ('user-backgrounds', CUSTOM.parent / 'backgrounds', (slug,), False)]
    if PACKAGED != OMARCHY / 'themes':
        layers.append(('packaged-backgrounds', PACKAGED, (slug, 'backgrounds'), False))
    try:
        return fingerprint(layers, deadline)
    except (OSError, ValueError):
        return None


def read_schedule_input():
    try:
        raw = read_regular(SCHEDULE)
    except FileNotFoundError:
        raw = read_regular(Path(__file__).with_name('schedule.json'))
    return json.loads(raw)


def schedule_settings():
    try:
        settings = read_schedule_input()
    except (OSError, ValueError):
        result = build_schedule({}, date.today())
        result['warning'] = 'Could not read schedule.json; using defaults.'
        return result
    return build_schedule(settings, date.today())


def solar_preview(plan):
    if plan['mode'] != 'solar':
        return None
    times = {row['period']: row['time'] for row in plan['boundaries'] if row['dayOffset'] == 0}
    return {'sunrise': times['day'], 'sunset': times['night']}


def popup_settings():
    try:
        raw = read_schedule_input()
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    today = date.today()
    cities = solar_cities()
    city = raw.get('solarCity', '')
    city_options = sorted(({'value': key, 'label': item['label']} for key, item in cities.items()),
                          key=lambda item: item['label'].casefold())
    fixed = build_schedule({**raw, 'mode': 'fixed'}, today)
    solar = build_schedule({**raw, 'mode': 'solar'}, today)
    settings = {'mode': 'solar' if raw.get('mode') == 'solar' else 'fixed',
                'dayStart': fixed['boundaries'][0]['time'], 'nightStart': fixed['boundaries'][1]['time'],
                'intervalMinutes': fixed['intervalMinutes'], 'rotationPool': fixed['rotationPool'], 'excludeThemes': fixed['excludeThemes']}
    if isinstance(city, str) and city in cities:
        settings['solarCity'] = city
    unknown = city != '' and 'solarCity' not in settings
    warning = 'Saved city unavailable; using system time zone.' if unknown else fixed['warning']
    return {'settings': settings, 'solarTimes': solar_preview(solar), 'cityOptions': city_options, 'warning': warning}


def popup_save():
    line = sys.stdin.readline(4097)
    if len(line) > 4096 or not line.endswith('\n'):
        raise ValueError('Invalid settings input.')
    data = json.loads(line)
    if not isinstance(data, dict) or data.get('mode') not in ('fixed', 'solar'):
        raise ValueError('Choose a schedule mode.')
    dawn, dusk, interval = (data.get(key) for key in ('dayStart', 'nightStart', 'intervalMinutes'))
    dawn, dusk = canonical_time(dawn), canonical_time(dusk)
    if not dawn or not dusk or dawn == dusk:
        raise ValueError('Enter two different times, such as 8:00 AM and 6:00 PM.')
    if type(interval) is not int or not 5 <= interval <= 720:
        raise ValueError('Enter a whole interval between 5 and 720 minutes.')
    pool = data.get('rotationPool', schedule_settings()['rotationPool'])
    if pool not in ('scheduled', 'light', 'dark'):
        raise ValueError('Choose a rotation pool.')
    settings = {'rotationPool': pool, 'mode': data['mode'], 'dayStart': dawn, 'nightStart': dusk, 'intervalMinutes': interval,
                'excludeThemes': schedule_settings()['excludeThemes']}
    if 'solarCity' in data:
        city = data['solarCity']
        if not isinstance(city, str) or (city and city not in solar_cities()):
            raise ValueError('Choose a city from the list or use the system time zone.')
    else:
        city = popup_settings()['settings'].get('solarCity', '')
    if city:
        settings['solarCity'] = city
    CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = CONFIG.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError('The local settings directory is not safe to write.')
    atomic_json(SCHEDULE, settings)
    today = date.today()
    return {'ok': True, 'settings': settings, 'warning': build_schedule(settings, today)['warning'],
            'solarTimes': solar_preview(build_schedule({**settings, 'mode': 'solar'}, today))}


def luminance(value):
    if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
        return None
    rgb = [int(value[i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
    return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))


def classify(slug):
    marker = False
    palette = {}
    for root in (PACKAGED, OMARCHY / 'themes', CUSTOM):
        folder = root / slug
        if folder.is_symlink():
            return None
        flag = folder / 'light.mode'
        marker = marker or (not flag.is_symlink() and flag.is_file())
        file = folder / 'colors.toml'
        try:
            palette = tomllib.loads(read_regular(file))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            return None
    declared = palette.get('mode')
    if declared is not None and declared not in MODES:
        return None
    if marker and declared == 'dark':
        return None
    if marker:
        declared = 'light'
    bg, fg = (luminance(palette.get(key)) for key in ('background', 'foreground'))
    inferred = None
    if bg is not None and fg is not None:
        if bg >= .55 and fg <= .2 and (bg + .05) / (fg + .05) >= 4:
            inferred = 'light'
        elif bg <= .12 and fg >= .32 and (fg + .05) / (bg + .05) >= 4:
            inferred = 'dark'
    return None if declared and inferred and declared != inferred else declared or inferred


def read_choices():
    try:
        choices = json.loads(read_regular(CHOICES))
    except FileNotFoundError:
        return {}
    if not isinstance(choices, dict) or any(not SLUG.fullmatch(k) or not valid_choice(v) for k, v in choices.items()):
        raise ValueError('invalid theme-choices.json; refusing to overwrite')
    return choices


def valid_choice(value):
    return (value in DECISIONS or (isinstance(value, dict) and value.get('mode') in MODES
            and isinstance(value.get('stamp'), str) and len(value['stamp']) < 256))


def rotation_mode(slug, sources, choice, stamp=None):
    if choice == 'ignore':
        return 'ignore'
    if isinstance(choice, dict):
        return choice['mode'] if stamp and choice['stamp'] == stamp else None
    if choice in MODES:
        return None
    # A custom overlay can shadow a packaged theme with the same name.
    parts = dict(part.split(':', 1) for part in sources.split('|'))
    if 'custom' in parts or not parts.get('packaged') or parts.get('omarchy') != parts['packaged']:
        return None
    return classify(slug)


def scan(review_items=False):
    names = sorted(set(capture(['omarchy-theme-list', '--folders'], 8).splitlines()))
    if len(names) > 512:
        raise ValueError('too many installed themes to review safely')
    choices = read_choices()
    excluded = set(schedule_settings()['excludeThemes'])
    result = {'light': [], 'dark': [], 'pending': []}
    items, blocked = [], 0
    deadline = time.monotonic() + 6
    for slug in names:
        if time.monotonic() > deadline:
            raise TimeoutError('theme scan timed out')
        if not SLUG.fullmatch(slug) or slug in excluded:
            continue
        sources = theme_stamp(slug)
        if not sources:
            continue
        choice = choices.get(slug)
        checked = isinstance(choice, dict) and choice['stamp'].startswith(PREFIX)
        stamp = approval_stamp(slug, deadline) if checked else None
        mode = rotation_mode(slug, sources, choice, stamp)
        if mode != 'ignore':
            result[mode or 'pending'].append(slug)
        if review_items and mode is None:
            stamp = stamp if checked else approval_stamp(slug, deadline)
            if stamp:
                items.append({'slug': slug, 'stamp': stamp, 'hint': classify(slug) or ''})
            else:
                blocked += 1
    if time.monotonic() >= deadline:
        raise TimeoutError('theme scan timed out')
    if review_items:
        return {'items': items, 'blockedCount': blocked,
                'lightCount': len(result['light']), 'darkCount': len(result['dark'])}
    return result


def save_json(target, value):
    ensure_state()
    atomic_json(target, value)


def atomic_json(target, value):
    with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            json.dump(value, tmp, indent=2, sort_keys=True)
            tmp.write('\n')
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            path.replace(target)
            fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            path.unlink(missing_ok=True)


def review(slug):
    if slug not in scan()['pending']:
        return
    stamp = approval_stamp(slug)
    if stamp is None:
        return
    hint = classify(slug)
    body = 'Only add themes you trust. '
    body += f'The palette looks {hint}. ' if hint else 'The palette is unclear. '
    body += 'Choose a rotation, or Ignore to leave it out.'
    try:
        answer = capture([
            'notify-send', '--app-name=Theme Cycler', '--expire-time=20000',
            '--action=light=Use as Light', '--action=dark=Use as Dark', '--action=ignore=Ignore',
            'Review new theme: ' + slug, body,
        ], 120).strip()
    except subprocess.TimeoutExpired:
        return
    if answer not in DECISIONS:
        return
    save_choice(slug, stamp, answer)


def save_choice(slug, stamp, answer):
    ensure_state()
    fd = os.open(STATE / 'choices.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, 'wb') as lock:
        if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):
            raise ValueError('invalid choices lock')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sources = theme_stamp(slug)
        if not sources or slug in schedule_settings()['excludeThemes']:
            return False
        choices = read_choices()
        current = approval_stamp(slug)
        if not current or current != stamp or rotation_mode(slug, sources, choices.get(slug), current) is not None:
            return False
        choices[slug] = 'ignore' if answer == 'ignore' else {'mode': answer, 'stamp': stamp}
        save_json(CHOICES, choices)
        return True


def popup_review():
    return scan(review_items=True)


def apply_theme(slug, mode):
    sources = theme_stamp(slug)
    if not sources or slug in schedule_settings()['excludeThemes']:
        return 2
    choice = read_choices().get(slug)
    stamp = approval_stamp(slug) if isinstance(choice, dict) and choice['stamp'].startswith(PREFIX) else None
    if rotation_mode(slug, sources, choice, stamp) != mode:
        return 2
    setter = str(OMARCHY / 'bin/omarchy-theme-set')
    os.execv(setter, [setter, slug])


def next_theme(pool, keep_current=False):
    themes = scan()[pool]
    if not themes:
        return 3
    try:
        current = read_regular(HOME / '.local/state/omarchy/current/theme.name').strip()
    except (OSError, ValueError):
        current = ''
    if keep_current and current in themes:
        return 4
    target = themes[(themes.index(current) + 1) % len(themes)] if current in themes else themes[0]
    if target == current:
        return 4
    return apply_theme(target, pool)


if __name__ == '__main__':
    action, *args = sys.argv[1:]
    if action == 'scan':
        print(json.dumps(scan()))
    elif action == 'review' and len(args) == 1:
        review(args[0])
    elif action == 'apply' and len(args) == 2 and args[1] in MODES:
        sys.exit(apply_theme(*args))
    elif action == 'next-theme' and len(args) == 1 and args[0] in MODES:
        sys.exit(next_theme(args[0]))
    elif action == 'set-pool' and args in (['scheduled', 'light'], ['scheduled', 'dark'], ['light'], ['dark']):
        pool = args[0]
        settings = read_schedule_input()
        if not isinstance(settings, dict):
            sys.exit(2)
        settings['rotationPool'] = pool
        CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = CONFIG.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            sys.exit(2)
        atomic_json(SCHEDULE, settings)
        sys.exit(next_theme(args[-1], keep_current=True))
    elif action == 'next-wallpaper' and not args:
        command = str(OMARCHY / 'bin/omarchy-theme-bg-next')
        os.execv(command, [command])
    elif action == 'get-enabled' and not args:
        try:
            print(json.dumps(json.loads(read_regular(ENABLED)) is True))
        except (OSError, ValueError):
            print('false')
    elif action == 'get-schedule' and not args:
        print(json.dumps(schedule_settings()))
    elif action == 'popup-settings' and not args:
        print(json.dumps(popup_settings()))
    elif action == 'popup-solar-preview' and len(args) == 1 and (not args[0] or args[0] in solar_cities()):
        print(json.dumps({'solarTimes': solar_preview(build_schedule({'mode': 'solar', 'solarCity': args[0]}, date.today()))}))
    elif action == 'popup-save' and not args:
        try:
            print(json.dumps(popup_save()))
        except ValueError as error:
            # Validation errors use fixed text; JSON parsing diagnostics contain no input substrings.
            print(json.dumps({'error': str(error)}))
            sys.exit(2)
    elif action == 'popup-review' and not args:
        print(json.dumps(popup_review()))
    elif action == 'popup-decide' and len(args) == 3 and args[2] in DECISIONS:
        if args[0] not in scan()['pending'] or not save_choice(*args):
            sys.exit('Theme changed or was already reviewed. Rescan to continue.')
        print('{"ok": true}')
    elif action == 'set-enabled' and args in (['true'], ['false']):
        save_json(ENABLED, args[0] == 'true')
    else:
        sys.exit('invalid theme discovery action')
