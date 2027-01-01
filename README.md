# Theme Cycler for Omarchy

Rotate light themes by day and dark themes by night, or stick to one palette all day. Change the theme or wallpaper from the tray without waiting for the next switch.

Previously called Theme Scheduler. The repository and plugin ID are unchanged.

| Fixed schedule and quick actions | Sunrise / sunset |
| --- | --- |
| [![Light popup showing the schedule and quick actions](docs/schedule.png)](docs/schedule.png) | [![Dark popup showing the sunrise and sunset schedule](docs/solar.png)](docs/solar.png) |

## Install

Requires Omarchy 4.6+ with Quickshell, Python 3.11+, and `notify-send` with notification actions. No extra Python packages are needed.

```sh
omarchy plugin add https://github.com/cybermails/theme-scheduler.git --enable
```

Open the tray drawer and look for the sun or moon. Rotation starts paused. Left-click the icon to open **Schedule**, then click **Resume** to start rotation. If the icon is missing, run `omarchy bar put io.github.cybermails.theme-scheduler --section tray`.

## Schedule and quick actions

The popup shows fixed times, sunrise and sunset estimates, and the next switch in AM/PM format.

- **Scheduled** rotates light themes from 8:00 AM and dark themes from 6:00 PM by default, switching every 30 minutes. Choosing any pool switches once if the current theme doesn't qualify, without unpausing automatic rotation. Returning to **Scheduled** uses the current light or dark period and shows your saved day and night settings again.
- **Sunrise / sunset** shows today's estimates. It uses your system time zone's reference location by default. For a closer estimate, search for a nearby city under **Location for solar estimates**. The times preview immediately; click **Save timing** to keep the city. Pick **System time zone (default)** to clear the override. The city changes where the sun is calculated, not which clock the schedule uses. It stays in your local settings and isn't sent anywhere.
- Use **Save timing** to keep schedule edits, or **Save interval** in a single-pool mode. If solar times aren't available, Theme Cycler uses your saved **Fixed times**.
- **Next wallpaper** changes the background within the current theme. **Next theme** advances to the next eligible theme in the selected pool. Both work while paused without resuming automatic rotation.
- **Current theme** shows what Omarchy is actually using on both popup tabs, even if you switched themes outside the scheduler.

![Tray icons shown running and paused in light and dark modes](docs/tray-states.png)

The sun marks the light pool; the moon marks the dark pool. These examples pair each pool with a matching light or dark bar. On your desktop, the icon colors follow the theme Omarchy is using, and pausing changes the icon color.

## Review themes

Right-click the tray icon and select **Rescan themes**. Choose **Use as light**, **Use as dark**, or **Ignore**.

[![Theme review popup showing a demo theme and approval choices](docs/review.png)](docs/review.png)

Packaged themes with clear palettes can join rotation automatically. Approve custom themes only if you trust their source. Changed or unverifiable files stay out of rotation until they can be verified and approved again. Approval detects changes; it is not a security scan.

<details>
<summary>Manual settings and troubleshooting</summary>

Settings live outside the plugin checkout in `${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/io.github.cybermails.theme-scheduler/schedule.json`. You can copy the bundled `schedule.json` there and edit it by hand.

| Setting | Default | Values |
| --- | --- | --- |
| `mode` | `"fixed"` | `"fixed"` or `"solar"` |
| `solarCity` | unset | An ID from [`solar_cities.json`](solar_cities.json). Omit it or use `""` for the system time zone. |
| `rotationPool` | `"scheduled"` | `"scheduled"`, `"light"`, or `"dark"` |
| `intervalMinutes` | `30` | Whole minutes, 5 to 720. Boundaries take priority. |
| `dayStart` / `nightStart` | 8:00 AM / 6:00 PM | Two distinct times, such as `"8:00 AM"` and `"6:00 PM"`. Also used as solar fallbacks. Existing `"08:00"` / `"18:00"` values still work; the plugin keeps that format in saved JSON for compatibility. |
| `excludeThemes` | `[]` | Folder names shown by `omarchy theme list --folders`. |

After a manual edit, run `omarchy-shell io.github.cybermails.theme-scheduler reload`. Use `status` in place of `reload` to see the effective schedule. If the pool is empty, the current theme stays in place.

Review decisions are stored under `${XDG_STATE_HOME:-$HOME/.local/state}/omarchy/io.github.cybermails.theme-scheduler/`. Older approvals may need one new review; Ignore decisions are preserved. Linked, unreadable, or oversized theme files can block approval. The review scan is limited to 4,096 entries, 16 nested levels, 128 MiB per file, and 256 MiB per theme, and it has a time limit.

If saving Pause fails, rotation stops for this session, but the previous setting can return after a restart. Remove personal theme names and schedule details before sharing diagnostic output.

</details>

## Uninstall

```sh
omarchy plugin remove io.github.cybermails.theme-scheduler
```

[Changelog](CHANGELOG.md) · [Development and releases](MAINTAINING.md) · [MIT license](LICENSE)
