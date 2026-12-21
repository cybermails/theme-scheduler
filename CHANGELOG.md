# Changelog

## Unreleased

- Add one-click theme and wallpaper controls, independent of the automatic rotation toggle.
- Add Scheduled, Light only, and Dark only rotation pools, and a distinct tray color when paused.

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
