# Known Issues & TODO

## Current Limitations

### Calibration
- **AI calibration may return incorrect dimensions.** The `calibrate.py` script uses a vision-language model to auto-detect grid layouts, but the AI may not always detect the exact camera feed boundaries.
- **Manual calibration is recommended.** Use `manual_calibrate.py` for precise control over tile coordinates. It accepts absolute coordinates from ShareX and automatically converts them to relative coordinates.
- **Coordinate system:** Tiles must be defined relative to the captured monitor, not absolute screen coordinates. The manual calibration tool handles this conversion automatically.

### Window Requirements
- **The camera app (VMS) must be fullscreen and in focus.** The screen capture approach captures whatever is currently rendered on screen, so:
  - The VMS window must be maximized/fullscreen
  - It must be in focus (not obscured by other windows)
  - It must not be moved or resized during operation
- If the window moves or is resized, the capture region will be wrong.
- If another window covers it, the capture will include the wrong content.
- **Planned:** Window detection and tracking to automatically adjust capture region when the VMS window moves.

### Multi-Monitor Setups
- **Monitor selection is required.** When multiple monitors are detected, you must select which monitor SmartPSS is on.
- **Coordinate conversion is automatic.** The manual calibration tool converts absolute screen coordinates to relative-to-monitor coordinates.
- **Monitor indices may not match Windows display settings.** Use the position (left, top) to identify which physical monitor is which.

### AI Features
- AI scene descriptions and calibration require a running vision-language model server.
- If AI is disabled or unreachable, the monitor still works but notifications won't include scene descriptions.
- **Security:** Never connect to public AI providers. Camera screenshots contain private footage. Only use local or self-hosted vision models.

## Future Improvements

- [ ] First-run wizard to guide setup (detect VMS software, ask for notification preferences, guide through calibration)
- [ ] Edge detection calibration as fallback
- [ ] Presets for common VMS software (SmartPSS, DMSS, iSpy, Blue Iris)
- [ ] Window detection and tracking (auto-adjust capture region when VMS moves)
- [ ] Detection history/stats tracking
- [ ] Per-camera confidence thresholds
- [ ] Quiet hours (no alerts during specific times)
- [ ] Support for different grid layouts (not just 2x2)
- [ ] Automatic monitor detection (detect which monitor has the VMS window)

## Resolved Issues

- [x] Multi-monitor support with monitor selection
- [x] Manual calibration tool with automatic coordinate conversion
- [x] Grid verification tool (`test_grid.py`)
- [x] OpenCV 5.0.0 compatibility fixes
- [x] Tile coordinate validation and error handling
- [x] Comprehensive documentation and troubleshooting guide