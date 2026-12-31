# Known Issues & TODO

## Current Limitations

### Calibration
- **Manual (non-AI) calibration does not work.** The `calibrate.py` script requires a vision-language model (qwen4, llava, etc) to auto-detect grid layouts from screenshots.
- Without AI, users must manually edit `config.json` to set:
  - `grid.start_x`, `grid.start_y` — top-left corner of the camera grid
  - `grid.end_x`, `grid.end_y` — bottom-right corner of the camera grid
  - `screen.x`, `screen.y`, `screen.width`, `screen.height` — window position on screen
- **Planned:** Manual click-based calibration mode where user clicks tile corners and the script calculates the layout. This would make the tool usable without AI.

### Window Requirements
- **The camera app (VMS) must be fullscreen and in focus.** The screen capture approach captures whatever is currently rendered on screen, so:
  - The VMS window must be maximized/fullscreen
  - It must be in focus (not obscured by other windows)
  - It must not be moved or resized during operation
- If the window moves or is resized, the capture region (`screen.x/y/width/height`) and grid coordinates will be wrong.
- If another window covers it, the capture will include the wrong content.
- **Planned:** Window detection and tracking to automatically adjust capture region when the VMS window moves.

### AI Features
- AI scene descriptions and calibration require a running vision-language model server.
- If AI is disabled or unreachable, the monitor still works but notifications won't include scene descriptions.

## Future Improvements

- [ ] First-run wizard to guide setup (detect VMS software, ask for notification preferences, guide through calibration)
- [ ] Manual click-based calibration (no AI required)
- [ ] Edge detection calibration as fallback
- [ ] Presets for common VMS software (SmartPSS, DMSS, iSpy, Blue Iris)
- [ ] Window detection and tracking (auto-adjust capture region when VMS moves)
- [ ] Multi-monitor support
- [ ] Detection history/stats tracking
- [ ] Per-camera confidence thresholds
- [ ] Quiet hours (no alerts during specific times)