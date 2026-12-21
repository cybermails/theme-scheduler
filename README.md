# Theme Scheduler for Omarchy

**Light themes by day. Dark themes by night.** Rotate through your installed Omarchy themes on a schedule you control.

![Theme Scheduler’s Schedule and Theme review popups side by side](preview.png)

## See it in action

| Schedule and quick actions | Theme review |
| --- | --- |
| ![Schedule popup with wallpaper and theme controls](docs/schedule.png) | ![Theme review popup with light, dark, and ignore choices](docs/review.png) |

- **Next wallpaper** changes the background within your current theme. **Next theme** moves to the next eligible theme in your selected pool. Both work while paused without turning automatic rotation back on.
- **Scheduled** uses light themes by day and dark themes by night. **Light only** and **Dark only** use one pool around the clock. The rotation interval and configured boundaries still control when automatic switches happen.
- The tray sun or moon keeps its shape but changes color when automatic rotation is paused. Open the popup to see the current status and controls.

## Quick start

Canonical repository: [cybermails/theme-scheduler](https://github.com/cybermails/theme-scheduler). Licensed under [MIT](LICENSE).

```sh
omarchy plugin add https://github.com/cybermails/theme-scheduler.git --enable
```

Choose **tray** if Omarchy asks where to place the widget. Open the tray drawer and look for a mountain and river with a **sun** during the light cycle or a **crescent and stars** during the dark cycle. The tray icon is static; opening the popup animates the sun or moon rising behind the ridge if Omarchy animations are enabled.

- **Left-click** for **Schedule**. Edit the schedule or select **Resume** to start rotation. A fresh install starts paused.
- **Right-click** for **Theme review**. Select **Rescan themes**, then choose **Use as light**, **Use as dark**, or **Ignore** for themes that need a decision.

The startup scan stays quiet. If no themes qualify for a period, the current theme stays in place. If the icon isn't in the tray, run `omarchy bar put io.github.cybermails.theme-scheduler --section tray`. To uninstall, run `omarchy plugin remove io.github.cybermails.theme-scheduler`.

Packaged themes with a clear palette can enter the rotation automatically. For third-party themes and custom overlays, approve only themes from sources you trust. The scheduler fingerprints theme files, including nested files, the base theme, and relevant backgrounds, and checks the fingerprint again just before asking Omarchy to switch themes. Changes and older approvals require a fresh review. Ignore decisions are preserved.

To keep scans bounded, a review covers at most 4,096 entries, 16 nested directory levels, 128 MiB per file, and 256 MiB total per theme. A fingerprint also has a time limit. Themes that cannot be verified, including linked or unreadable content, stay out of automatic rotation. Approval detects changes; it is not a security scan. Avoid editing a theme while Omarchy is applying it.

## Change the schedule

The defaults are light from **08:00**, dark from **18:00**, and a new theme every **30 minutes**. Each boundary starts the corresponding list over. Choose **Fixed times** or **Sunrise / sunset** in the popup, enter the times and interval, then choose **Save schedule**. The saved settings go to `${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/io.github.cybermails.theme-scheduler/schedule.json`, outside the plugin so upgrades won't overwrite them. You can also copy the bundled `schedule.json` there and edit it by hand.

| Setting | Default | What it does |
| --- | --- | --- |
| `mode` | `"fixed"` | Use fixed times, or set `"solar"` for approximate local sunrise and sunset. |
| `rotationPool` | `"scheduled"` | Use the day/night pools, or use `"light"` or `"dark"` at all times. |
| `intervalMinutes` | `30` | A whole number from 5 to 720. Boundaries still take priority over the interval. |
| `dayStart` / `nightStart` | `"08:00"` / `"18:00"` | Two different local times in 24-hour `HH:mm` format. Also used as the fallback in solar mode. |
| `excludeThemes` | `[]` | List theme folder names from `omarchy theme list --folders` to skip without uninstalling them. |

**Solar mode:** Enter latitude and longitude in the popup or set them as numbers in your private schedule file. Approximate coordinates for a nearby city are enough. Use decimal degrees, with negative numbers for south or west. The plugin calculates sunrise and sunset offline and displays times in the computer's local time zone, including daylight saving. If the coordinates are missing or a location doesn't have both events, it uses the fixed times. The coordinates stay in the local settings file and aren't printed by the status command. Use fixed mode if you'd rather not supply a location.

The popup reloads the schedule on save. If you edit the file by hand, restart Omarchy Shell or run `omarchy-shell io.github.cybermails.theme-scheduler reload`. The `status` command shows the effective schedule, interval, and any fallback warning.

## Compatibility and privacy

Targets Omarchy 4.6+ with Quickshell. Requires Python 3.11+ (standard library only), Omarchy's theme commands, and `notify-send` with notification actions. Node.js is only needed to run the schedule tests. The plugin makes no network requests, collects no analytics, and runs with ordinary user permissions. Review decisions stay in `${XDG_STATE_HOME:-$HOME/.local/state}/omarchy/io.github.cybermails.theme-scheduler/`, outside the Git checkout. The plugin uses Omarchy's normal theme setter for enabled automatic rotation and for explicit **Next theme** requests. Before sharing status or notifications in a bug report, remove any private theme names and solar times. If saving a pause fails, rotation stops for the current session, but a restart can still read the previously saved setting.

## Development

```sh
node --test tests/*.test.js
python3 -B -m unittest discover -s tests
python3 -B tests/smoke_service.py  # Isolated Quickshell; uses a stub theme setter
omarchy plugin validate .
```

Keep this checkout as the release source. Use a separately installed copy for desktop testing; never commit a running installation, personal schedule overrides, state, or logs.

See [CHANGELOG.md](CHANGELOG.md) for release notes and [MAINTAINING.md](MAINTAINING.md) for the contribution and release workflow.
