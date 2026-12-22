# Maintaining the plugin

Use the first real issue to learn the whole cycle. Keep one change small enough to explain in a sentence.

1. **Triage.** Confirm what happened, what the person expected, and the plugin/Omarchy versions. Ask for a minimal reproduction and logs with names, paths, tokens, hardware identifiers, and coordinates removed. Don't ask for an entire home directory or configuration archive.
2. **Work on a branch.** With a clean working tree, `git switch main`, `git pull --ff-only`, then `git switch -c fix/short-name`. `pull` brings remote changes into your copy; a branch keeps your work separate from the release branch.
3. **Test and review.** Add a regression test when possible. Run the checks below, then use `git status` and `git diff` to review only what you meant to change. Stage specific files with `git add <files>` and inspect `git diff --cached` before committing. `git push -u origin fix/short-name` uploads the branch; a pull request is where people review it before it lands in `main`.
4. **Release.** After review, use a patch bump for a fix, a minor bump for a backward-compatible feature, and a major bump for breaking changes once the project is stable at 1.0. During 0.x, call out breaking changes explicitly. Keep the manifest, changelog, and release tag in sync. Check the marketplace's current update process before submitting the new release.

A **fork** is a copy of someone else's repository under another GitHub account. It's useful for outside contributors who don't have permission to push a branch to `origin`; they can still open a pull request from their fork. You don't need to fork your own repository for normal maintenance.

Before the first public push, check the public commit author name and email, review the license and plugin ID, and audit exactly the files and artwork that will go public. Never commit your live plugin folder, local settings, screenshots of your personal desktop, credentials, or backups.

## Checks

Node.js is only needed for the JavaScript tests. The Quickshell smoke test uses stubbed theme and wallpaper commands.

```sh
node --test tests/*.test.js
python3 -B -m unittest discover -s tests
python3 -B tests/smoke_service.py
python3 -B tests/smoke_current_theme.py
omarchy plugin validate .
```
