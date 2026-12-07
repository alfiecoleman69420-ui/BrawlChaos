# BrawlChaos

Viewer event controller for offline Brawlhalla Couch Party.

## Installation
Download BrawlChaos.exe from the Releases page. Enter your public TikTok LIVE username, then Connect LIVE. No TikTok password is collected. Test using the local event board before going live.

## Features
- Gift, like, comment and follow triggers; configurable counts and exact gift/comment matching.
- Rules with targets P1–P8, enable toggles, saved presets and test board.
- Built-in P1 random legend and Add CPU lobby adapter (experimental, 1536×864).
- Other target players/actions require custom menu sequences and manual execution.
- OBS browser source: http://127.0.0.1:8765 (enabled rules only).
- Updates downloaded from GitHub Releases, with SHA-256 integrity checks.

## Offline game controls
Open Offline Play → Couch Party at 1536×864. In the test board, select Arm offline lobby, confirm, then focus the game within three seconds. The adapter compares the calibrated header and checks the foreground window; it pauses outside the lobby. Use Disarm before changing modes. No game files are changed. Mid-match changes are not implemented.

The actual game accepted a legend-selection click and a CPU-removal click. The add-CPU click was attempted but its final result was not observed. Full live-event-to-game execution still needs verification.

## Building
Bump VERSION in app.py and commit to main. GitHub Actions tests trigger thresholds and publishes the Windows EXE under the version tag. Local build: install TikTokLive, pyautogui and pyinstaller; run python app.py --self-test, then python -m PyInstaller --onefile --windowed --name BrawlChaos --collect-all TikTokLive --collect-all TikTokLiveProto app.py.
