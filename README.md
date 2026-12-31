# SmartPSS Detector

A person/vehicle/animal detector for CCTV/NVR feeds using YOLOv8 and screen capture. Works with any VMS (SmartPSS, DMSS, etc.) without direct RTSP access.

## Features

- **Screen capture based**: Works with any video management system by capturing the screen
- **Multi-monitor support**: Select which monitor to capture
- **AI-powered calibration**: Auto-detect grid layout using vision-language models
- **Manual calibration**: Precise control over tile coordinates
- **Motion gating**: Reduce CPU usage by only running YOLO on tiles with motion
- **AI descriptions**: Optional vision model to describe detections
- **Multiple notification methods**: Discord webhook, Discord bot, Telegram, ntfy.sh, console
- **Screenshot cleanup**: Automatic deletion of old screenshots

## Requirements

- Python 3.8+
- Windows (for screen capture)
- CUDA-compatible GPU (recommended for YOLOv8)

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### 1. Configure

Copy the example config and edit it:

```bash
cp config.example.json config.json
```

Edit `config.json` with your settings:
- `notification_method`: How to receive alerts (discord_webhook, discord_bot, telegram, ntfy, console)
- `discord_webhook_url`: Your Discord webhook URL (if using webhook)
- `camera_names`: Names for each camera tile
- `confidence_threshold`: Minimum confidence for detections (0.0-1.0)

### 2. Calibrate

Choose one calibration method:

**Option A: Manual Calibration (Recommended)**

```bash
python manual_calibrate.py
```

This interactive tool:
- Shows all available monitors
- Lets you select which monitor SmartPSS is on
- Accepts absolute coordinates from ShareX
- Automatically converts to relative coordinates
- Validates tile boundaries

**Option B: AI Calibration**

```bash
python calibrate.py
```

This sends a screenshot to a vision-language model to auto-detect the grid layout. Requires:
- AI endpoint configured in `config.json`
- Vision model that supports image input

**Option C: AI Calibration with Screenshot**

```bash
python calibrate.py --screenshot path/to/screenshot.png
```

Use a pre-captured screenshot instead of capturing the screen.

### 3. Verify

```bash
python test_grid.py
```

This script:
- Captures the current screen
- Splits it according to your tile configuration
- Saves a debug image showing tile boundaries
- Saves individual tile images for inspection

### 4. Run

```bash
python monitor.py
```

## Configuration

### Screen Capture

The tool can capture either:
- A specific monitor by index (recommended for multi-monitor setups)
- A custom screen region

```json
{
  "screen": {
    "monitor_index": 2
  }
}
```

Or for a custom region:

```json
{
  "screen": {
    "x": 0,
    "y": 0,
    "width": 1920,
    "height": 1080
  }
}
```

### Grid Layout

Tiles are defined with coordinates relative to the captured monitor:

```json
{
  "grid": {
    "rows": 2,
    "cols": 2,
    "tiles": [
      {
        "name": "Camera 1",
        "x": 0,
        "y": 0,
        "w": 960,
        "h": 540
      },
      {
        "name": "Camera 2",
        "x": 960,
        "y": 0,
        "w": 960,
        "h": 540
      },
      {
        "name": "Camera 3",
        "x": 0,
        "y": 540,
        "w": 960,
        "h": 540
      },
      {
        "name": "Camera 4",
        "x": 960,
        "y": 540,
        "w": 960,
        "h": 540
      }
    ]
  }
}
```

**Important:** Coordinates must be relative to the captured monitor, not absolute screen coordinates. The manual calibration tool handles this conversion automatically.

### Motion Gating

Reduce CPU usage by only running YOLO on tiles with motion:

```json
{
  "motion_gate": {
    "enabled": true,
    "var_threshold": 400,
    "min_area": 500
  }
}
```

### AI Descriptions

Optional: Use a vision model to describe detections:

```json
{
  "ai_enabled": true,
  "ai_endpoint": "http://localhost:1234/v1/chat/completions",
  "ai_model": "qwen4-35b-a3b",
  "ai_max_tokens": 150,
  "ai_timeout": 30,
  "ai_api_key": "",
  "ai_queue_max": 10,
  "_ai_warning": "WARNING: Do not connect this to public AI providers (OpenAI, Anthropic, Google, etc). Your camera screenshots contain private footage. Only use local or self-hosted vision models (ollama, vllm, llama.cpp, LM Studio). Public providers will log and potentially train on your images."
}
```

**Security Warning:** Never connect to public AI providers. Camera screenshots contain private footage. Only use local or self-hosted vision models.

### Notifications

**Discord Webhook:**

```json
{
  "notification_method": "discord_webhook",
  "discord_webhook_url": "https://discord.com/api/webhooks/..."
}
```

**Discord Bot:**

```json
{
  "notification_method": "discord_bot",
  "discord_bot_token": "your_bot_token",
  "discord_bot_channel_id": "channel_id"
}
```

**Telegram:**

```json
{
  "notification_method": "telegram",
  "telegram_bot_token": "your_bot_token",
  "telegram_chat_id": "your_chat_id"
}
```

**ntfy.sh:**

```json
{
  "notification_method": "ntfy",
  "ntfy_topic": "your_topic"
}
```

**Console Only:**

```json
{
  "notification_method": "console"
}
```

### Screenshot Cleanup

Automatically delete old screenshots:

```json
{
  "cleanup": {
    "enabled": true,
    "retention_days": 7,
    "interval_hours": 24
  }
}
```

## Troubleshooting

### Detections on Wrong Camera

If detections are attributed to the wrong camera:

1. Run `python test_grid.py` to verify tile coordinates
2. Check the debug image to see where tiles are being extracted
3. If tiles are misaligned, run `python manual_calibrate.py`
4. Make sure coordinates are relative to the captured monitor, not absolute

### Tiles Extending Beyond Monitor

If you see warnings about tiles extending beyond monitor bounds:

1. Verify the monitor selection is correct
2. Check that tile coordinates don't exceed the monitor dimensions
3. Use ShareX to measure actual camera feed dimensions
4. Re-run manual calibration with correct coordinates

### OpenCV Errors

If you see OpenCV errors like `!fixedSize()`:

1. This is usually caused by passing array views to OpenCV functions
2. The code now copies tiles before processing
3. If issues persist, try updating OpenCV: `pip install --upgrade opencv-python`

### Performance Issues

If the monitor is running slowly:

1. Enable motion gating to reduce CPU usage
2. Lower the `target_fps` in config
3. Use a smaller YOLO model (yolov8n.pt instead of yolov8s.pt)
4. Disable AI descriptions if not needed

## Development

### Project Structure

```
smartpss-detector/
├── monitor.py           # Main monitoring loop
├── analyze_frames.py    # YOLOv8 detection logic
├── notifier.py          # Notification handlers
├── ai_describer.py      # AI description queue
├── calibrate.py         # AI-powered calibration
├── manual_calibrate.py  # Manual calibration tool
├── test_grid.py         # Grid verification tool
├── config.json          # Configuration (not in git)
├── config.example.json  # Example configuration
└── requirements.txt     # Python dependencies
```

### Adding New Notification Methods

1. Add the notification method to `notifier.py`
2. Update `config.example.json` with new fields
3. Document the method in this README

### Testing

Run the grid verification tool to test your configuration:

```bash
python test_grid.py
```

This will show you exactly where tiles are being extracted from the screen.

## License

AGPL-3.0

## Contributing

Contributions welcome! Please submit a pull request or open an issue.

## Support

For issues and questions, please open an issue on GitHub.