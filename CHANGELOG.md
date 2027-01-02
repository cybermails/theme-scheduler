# Changelog

## 0.4.1

- Show the pending count on the Theme review button before opening the review tab.

- Keep theme approvals valid across filesystem device renumbering at reboot. Existing approvals in the old format may need one last review; ignored themes stay ignored.

## 0.4.0

- Show and edit schedule times in 12-hour AM/PM format without changing existing schedules.
- Add an optional offline nearby-city override for sunrise and sunset, with a preview before saving.
- Rename the display name to Theme Cycler. The plugin ID and repository stay the same.
- Show today's estimated sunrise and sunset separately from saved fixed times.
- Move the landscape into the popup header so the settings fit in a shorter popup.
- Switch to the current light or dark schedule when returning to Scheduled, without resuming paused cycling.

## 0.3.0

- Switch themes or wallpapers from the popup, even while automatic rotation is paused.
- Choose Scheduled, Light only, or Dark only. A single-pool selection takes effect immediately without resuming rotation.
- See the applied theme on both popup tabs. The tray icon follows the chosen pool and changes color when paused.
- Estimate sunrise and sunset offline from the system time zone. No coordinate entry is needed.
- Refresh the README and screenshots to show the popup controls and tray states.

- Bind explicit theme approvals to a bounded fingerprint of theme files and relevant backgrounds. If approved content changes, the scheduler skips it until it is reviewed again. Older approvals require one new review; ignored themes stay ignored.

## 0.2.1

- Make the static day and night tray icons larger and easier to read, with a simplified S-shaped river. The animated popup is unchanged.

## 0.2.0

- Native Omarchy tray popup for editing the schedule, pausing rotation, and reviewing themes in place.
- The popup shows the scheduled sun or moon rising behind a mountain ridge, respecting Omarchy’s animation setting. The tray shows the corresponding scene without animation.

## 0.1.0 — Initial candidate

- Configurable day/night boundaries, rotation interval, and theme exclusions.
- Optional offline sunrise/sunset scheduling with fixed-time fallback.
- Light / Dark tray icon, with pause/resume and on-demand theme review.
- Automatic classification of installed palettes and local overrides for ambiguous palettes.
- Rotation starts paused. Settings and theme decisions are stored outside the checkout.
