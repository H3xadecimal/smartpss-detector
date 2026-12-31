# SmartPSS Frame Analyzer

Computer vision pipeline for analyzing camera feeds. Detects people, vehicles, and animals using YOLOv8 with optional AI scene description.

## License

This project is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)**.

This includes the YOLOv8 model weights (`yolov8n.pt`), which are also AGPL-3.0 licensed by Ultralytics.

**What this means:**
- You can use, modify, and distribute this software freely
- If you modify it and distribute it (or run it as a network service), you must release your changes under AGPL-3.0
- Commercial use is allowed, but your modifications must also be open-sourced
- See the [LICENSE](LICENSE) file for full details

**Why AGPL-3.0?**
- The YOLOv8 model is AGPL-3.0 licensed
- We want to keep this project free and open-source
- Contributions back to the community are encouraged

## Current Limitations

- **Manual (non-AI) calibration does not work yet.** The `calibrate.py` script requires a vision-language model to auto-detect grid layouts. Without AI, you must manually edit `config.json` to set grid coordinates (`grid.start_x`, `grid.start_y`, `grid.end_x`, `grid.end_y`). Manual click-based calibration is planned but not implemented.
- **The camera app must be fullscreen and in focus.** The screen capture approach captures whatever is currently rendered on screen, so the VMS window (SmartPSS, DMSS, etc) must be:
  - Maximimized/fullscreen
  - In focus (not obscured by other windows)
  - Not moved or resized during operation
  
  If the window moves, the capture region will be wrong. If it's not fullscreen, the grid coordinates won't match. Background/multi-window support is planned but not implemented.

## Quick Start

1. Install dependencies:
```bash
pip install -r requirements.txt
pip install ultralytics opencv-python numpy
```

2. Configure:
```bash
copy config.example.json config.json
# Edit config.json with your settings
```

3. Test on a single image:
```bash
python analyze_frames.py test_image.jpg
```

4. Run live monitoring:
```bash
python monitor.py
```

## Features

- **Motion gating**: Only runs YOLO when motion is detected (saves 90%+ GPU when static)
- **AI scene description**: Optional Qwen4 integration for natural language descriptions
- **Multiple notification methods**: Discord webhook, Discord bot, Telegram, ntfy.sh, or console
- **Automatic cleanup**: Deletes old screenshots after configurable retention period
- **Per-camera cooldown**: Prevents alert spam (default 60s)

## Configuration

Edit `config.json`:

> **WARNING: AI Privacy** — Do NOT connect this to public AI providers (OpenAI, Anthropic, Google, etc). Your camera screenshots contain private footage from your home. Only use local or self-hosted vision models (ollama, vllm, llama.cpp, LM Studio). Public providers will log and potentially train on your images.

### Notification Methods
```json
{
  "notification_method": "discord_webhook",  // or "discord_bot", "telegram", "ntfy", "console"
  "discord_webhook_url": "https://discord.com/api/webhooks/...",
  "telegram_bot_token": "123456:ABC-DEF...",
  "telegram_chat_id": "123456789",
  "ntfy_topic": "yourname-camera-alerts"
}
```

### Motion Gating
```json
{
  "motion_gate": {
    "enabled": true,
    "var_threshold": 400,  // higher = less sensitive
    "min_area": 500        // minimum pixels to trigger
  }
}
```

### AI Scene Description (Qwen4)
```json
{
  "ai_enabled": true,
  "ai_endpoint": "http://localhost:11434/v1/chat/completions",  // ollama, llama.cpp, vllm, etc
  "ai_model": "qwen4",
  "ai_max_tokens": 150,
  "ai_timeout": 30
}
```

**Supported AI backends:**
- **Ollama**: `http://localhost:11434/v1/chat/completions`
- **llama.cpp server**: `http://localhost:8080/v1/chat/completions`
- **vLLM**: `http://localhost:8000/v1/chat/completions`
- **LM Studio**: `http://localhost:1234/v1/chat/completions`

> **Privacy note:** Never use public AI APIs (OpenAI, Anthropic, etc) for this. Your screenshots contain private camera footage. Only use self-hosted models.

### AI-Powered Calibration
```bash
# Auto-detect grid layout from a screenshot
python calibrate.py --screenshot path/to/vms_screenshot.png

# Or capture current screen region
python calibrate.py

# Preview without saving
python calibrate.py --dry-run
```

The AI analyzes the screenshot and returns structured JSON describing:
- Grid dimensions (rows x cols)
- Pixel coordinates of each tile
- Camera name labels (via OCR)
- UI regions to exclude (sidebar, toolbar)

Results are saved to `config.json` automatically.

### Screenshot Cleanup
```json
{
  "cleanup": {
    "enabled": true,
    "retention_days": 7,
    "interval_hours": 24
  }
}
```

## Architecture

- `analyze_frames.py`: Core YOLO detection logic (no network/screen code)
- `ai_describer.py`: Queued AI scene description (async, doesn't block detection)
- `notifier.py`: Multi-method notification sender (lazy-loaded)
- `monitor.py`: Main loop that ties screen capture + motion gate + analysis + alerts
- `config.json`: Configuration (notifications, motion gate, AI, cleanup)

## Performance Optimizations

1. **Motion gating**: MOG2 background subtraction skips YOLO on static scenes
2. **AI queue**: Single worker thread processes AI requests sequentially
3. **Lazy loading**: Notification methods only initialize when first used
4. **GPU acceleration**: YOLO runs on CUDA if available (RTX 5060 tested)

## Troubleshooting

**"No module named 'ultralytics'"**
```bash
pip install ultralytics
```

**"CUDA not available"**
Will fall back to CPU automatically. For GPU support:
```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

**AI descriptions not working**
Check that your AI endpoint is running and accessible:
```bash
python ai_describer.py --test screenshots/detection_20261231_143322.jpg
```

**Motion gate too sensitive/insensitive**
Adjust `var_threshold` (higher = less sensitive) and `min_area` (higher = larger motion required)

**Discord webhook not working**
Test with:
```bash
python notifier.py --test
```