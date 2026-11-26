# V1 trial commissioning checklist
Check these on the actual Z20 before treating the trial as a daily-use console. Keep disposable test saves and keyboard/mouse handy.

## Environment
- [ ] Bazzite KDE starts normally without Foundry.
- [ ] Steam works, signs in, and can be left idle in the background.
- [ ] Archive SSD persistently mounted; test disconnected drive (no scanning wrong disk).
- [ ] 4K 60 Hz baseline stable, then test 120 Hz, HDR/VRR and HDMI audio independently.
- [ ] Installer finishes and KDE shortcut opens native Foundry, not browser mode.

## Core
- [ ] Startup, operator creation, profile history persists after restart.
- [ ] Workstation opens KDE; return shortcut works.
- [ ] Standby at 10 minutes; input wakes without accidental select; no activation during game/desktop.
- [ ] Normal exit, recovery keyboard shortcuts and standalone diagnostics.

## Archive
- [ ] Add a legal test game to a letter directory and one to system root.
- [ ] Verify manual vs automatic sorting; numeric folder, empty letters disabled.
- [ ] Verify Coming Soon moves after adding a first title; removing title restores empty status.
- [ ] Verify per-operator Recently Played and game launch; validate playlist grouping.
- [ ] Configure and test each of 12 console adapters individually; no code change when adding an ordinary supported game.
- [ ] Verify firmware and Flatpak permissions, fullscreen, clean exit and return.

## Input & sessions
- [ ] BattlerGC, Xbox One A/B, DualShock 4 and M64 Pro detected.
- [ ] Menu navigation, Guide/Start+Select, alternate controllers and disconnect/reconnect.
- [ ] Four-player native input; verify no doubled inputs.
- [ ] Guide focus over each fullscreen emulator and Steam game; fallback Alt+Tab.
- [ ] Save and exit directly tracked emulator; verify it has actually stopped before switching.
- [ ] Steam game saved/exited manually; client stays running. Verify no game remains before Archive launch.
- [ ] Verify each emulator's save isolation with test data; do not assume operator names isolate saves.

## Diagnostics and performance
- [ ] Enable optional history, run diagnostics; inspect ZIP and upload a baseline if desired.
- [ ] Reproduce a safe failed launch and confirm report records a failure where instrumented.
- [ ] Compare game FPS, frame times and input response with Foundry disabled/enabled using identical workloads.
- [ ] Record target startup <3 s after login; actual Override <150 ms where supported; target idle CPU <1%, total RAM <500 MB, stable 60+ FPS UI. Measure rather than infer from model.
- [ ] Check real SSD/GPU/CPU temperatures under gaming and installation load.
- [ ] Test manual exit/uninstall/recovery. Only enable autostart when comfortable.

**Not certified until native hardware tests pass.** A passing diagnostic scan does not mean every feature works.
