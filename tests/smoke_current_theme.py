"""Exercise the real popup theme-name watcher without changing the desktop."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

SOURCE = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    runtime = root / 'run'
    runtime.mkdir(mode=0o700)
    theme = root / 'theme.name'
    theme.write_text('catppuccin-latte\n')
    shutil.copyfile(SOURCE / 'CurrentTheme.qml', root / 'CurrentTheme.qml')
    shell = root / 'shell.qml'
    shell.write_text('''import QtQuick
import Quickshell
import Quickshell.Io
ShellRoot {
  CurrentTheme { id: theme; path: Qt.resolvedUrl("theme.name").toString().slice(7) }
  IpcHandler { target: "watcher"; function name(): string { return theme.displayName } }
}
''')
    env = {**os.environ, 'HOME': directory, 'QT_QPA_PLATFORM': 'offscreen',
           'XDG_RUNTIME_DIR': str(runtime), 'XDG_CONFIG_HOME': str(root / 'config'),
           'XDG_STATE_HOME': str(root / 'state')}
    for key in ('DBUS_SESSION_BUS_ADDRESS', 'QS_CONFIG_PATH', 'QS_CONFIG_NAME', 'DISPLAY', 'WAYLAND_DISPLAY'):
        env.pop(key, None)
    with (root / 'out.log').open('w+') as log:
        process = subprocess.Popen(['quickshell', '-p', str(shell)], env=env, stdout=log, stderr=log)
        try:
            def expect(name):
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline and process.poll() is None:
                    result = subprocess.run(['quickshell', '-p', str(shell), 'ipc', 'call', 'watcher', 'name'],
                                            env=env, text=True, capture_output=True, timeout=2)
                    if result.returncode == 0 and result.stdout.strip() == name:
                        return
                    time.sleep(.08)
                log.seek(0)
                raise AssertionError(f'Expected {name!r}: {log.read()}')

            expect('Catppuccin Latte')
            theme.write_text('tokyo-night\n')
            expect('Tokyo Night')
            replacement = root / 'replacement'
            replacement.write_text('Custom Theme 2\n')
            replacement.replace(theme)
            expect('Custom Theme 2')
            theme.unlink()
            expect('')
            theme.write_text('everforest\n')
            expect('Everforest')
        finally:
            process.terminate()
            process.wait(timeout=5)
print('Quickshell: applied theme name refreshed after edits, replacement, and removal')
