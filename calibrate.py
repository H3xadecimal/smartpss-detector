"""
AI-powered calibration for camera grid layouts.
Sends a screenshot to a vision-language model to auto-detect grid structure.

Usage:
    python calibrate.py [--screenshot path/to/screenshot.png]

The AI returns structured JSON describing the grid layout, tile positions,
and camera names. Results are saved to config.json.
"""

import argparse
import base64
import json
import logging
import sys
from pathlib import Path

import requests

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

# The prompt sent to the vision model
CALIBRATION_PROMPT = """You are analyzing a screenshot of a CCTV/NVR video management application showing a camera grid.

Return ONLY valid JSON (no markdown, no explanation) with this exact structure:

{
  "grid": {
    "rows": <number of rows>,
    "cols": <number of columns>,
    "tiles": [
      {
        "name": "<camera name label visible on tile, or empty string>",
        "x": <left edge pixel>,
        "y": <top edge pixel>,
        "w": <width in pixels>,
        "h": <height in pixels>
      }
    ]
  },
  "exclude_regions": [
    {
      "type": "<sidebar|toolbar|statusbar|other>",
      "x": <left edge pixel>,
      "y": <top edge pixel>,
      "w": <width in pixels>,
      "h": <height in pixels>
    }
  ],
  "window": {
    "x": <window left edge>,
    "y": <window top edge>,
    "w": <window width>,
    "h": <window height>
  },
  "notes": "<any observations about the layout, e.g. 'IR camera in bottom-left', 'one tile is empty'>"
}

Rules:
- Coordinates are relative to the screenshot image (0,0 is top-left).
- Tiles should cover only the video feed areas, not labels or borders.
- List tiles in row-major order: top-left, top-right, bottom-left, bottom-right.
- If you cannot determine exact pixels, estimate as accurately as possible.
- The "exclude_regions" should cover UI chrome that is NOT camera video (sidebar, toolbars, status bars).
- If the grid is 2x2, there should be exactly 4 tiles. If 4x4, 16 tiles. Etc.
"""


def encode_image(image_path):
    """Read and base64-encode an image file."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def call_vision_ai(endpoint, model, prompt, image_path, api_key="", timeout=60):
    """
    Call a vision-language model with an image and prompt.
    
    Supports OpenAI-compatible /v1/chat/completions endpoints:
    - ollama
    - llama.cpp server
    - vllm
    - LM Studio
    - any OpenAI-compatible API
    """
    img_data = encode_image(image_path)
    
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    
    payload = {
        "model": model,
        "max_tokens": 2000,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{img_data}"}
                    }
                ]
            }
        ]
    }
    
    log.info(f"Sending screenshot to {model} at {endpoint}...")
    response = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
    response.raise_for_status()
    
    result = response.json()
    return result["choices"][0]["message"]["content"].strip()


def parse_ai_response(response_text):
    """
    Parse the AI's response into structured layout data.
    Handles cases where the AI wraps JSON in markdown or adds explanation.
    """
    # Try to find JSON block in the response
    text = response_text.strip()
    
    # Remove markdown code blocks if present
    if text.startswith("```"):
        lines = text.split("\n")
        # Find the start and end of the code block
        start = 1  # skip ```json or ```
        end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
        text = "\n".join(lines[start:end])
    
    # Try to extract JSON object
    # Find the first { and last }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    
    if first_brace == -1 or last_brace == -1:
        raise ValueError(f"No JSON found in AI response:\n{response_text}")
    
    json_str = text[first_brace:last_brace + 1]
    
    try:
        layout = json.loads(json_str)
        return layout
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse AI response as JSON: {e}\n\nRaw response:\n{response_text}")


def validate_layout(layout):
    """Validate the detected layout structure."""
    errors = []
    
    if "grid" not in layout:
        errors.append("Missing 'grid' key")
        return errors
    
    grid = layout["grid"]
    
    if "rows" not in grid or "cols" not in grid:
        errors.append("Missing 'rows' or 'cols' in grid")
        return errors
    
    if "tiles" not in grid:
        errors.append("Missing 'tiles' in grid")
        return errors
    
    expected_tiles = grid["rows"] * grid["cols"]
    actual_tiles = len(grid["tiles"])
    
    if actual_tiles != expected_tiles:
        errors.append(f"Expected {expected_tiles} tiles ({grid['rows']}x{grid['cols']}), got {actual_tiles}")
    
    for i, tile in enumerate(grid["tiles"]):
        for key in ["x", "y", "w", "h"]:
            if key not in tile:
                errors.append(f"Tile {i} missing '{key}'")
            elif not isinstance(tile[key], (int, float)):
                errors.append(f"Tile {i} '{key}' is not a number")
    
    return errors


def save_calibration(layout, config_path="config.json", monitor_index=None):
    """Save the calibrated layout to config.json, merging with existing config."""
    config_file = Path(config_path)
    
    # Load existing config
    if config_file.exists():
        with open(config_file, "r") as f:
            config = json.load(f)
    else:
        config = {}
    
    # Update grid and screen settings
    grid = layout.get("grid", {})
    window = layout.get("window", {})
    
    # The AI returns coordinates relative to the captured screenshot.
    # If we captured a specific monitor, these are already relative to that monitor.
    # So grid coords stay as-is (relative to monitor top-left).
    config["grid"] = {
        "rows": grid.get("rows", 2),
        "cols": grid.get("cols", 2),
        "tiles": grid.get("tiles", []),
        "start_x": min(t.get("x", 0) for t in grid.get("tiles", [{"x": 0}])),
        "start_y": min(t.get("y", 0) for t in grid.get("tiles", [{"y": 0}])),
        "end_x": max(t.get("x", 0) + t.get("w", 0) for t in grid.get("tiles", [{"x": 0, "w": 0}])),
        "end_y": max(t.get("y", 0) + t.get("h", 0) for t in grid.get("tiles", [{"y": 0, "h": 0}])),
    }
    
    # Save monitor_index if a specific monitor was selected
    if monitor_index is not None:
        config["screen"] = {
            "monitor_index": monitor_index,
        }
        log.info(f"Saved monitor_index={monitor_index} to config")
    elif window:
        # Fall back to window coordinates (manual region mode)
        config["screen"] = {
            "x": window.get("x", config.get("screen", {}).get("x", 0)),
            "y": window.get("y", config.get("screen", {}).get("y", 0)),
            "width": window.get("w", config.get("screen", {}).get("width", 1920)),
            "height": window.get("h", config.get("screen", {}).get("height", 1080)),
        }
    
    # Update camera names from tile labels
    camera_names = [t.get("name", f"Camera {i+1}") for i, t in enumerate(grid.get("tiles", []))]
    if any(camera_names):
        config["camera_names"] = camera_names
    
    # Save notes if present
    if "notes" in layout:
        config["calibration_notes"] = layout["notes"]
    
    # Write back
    with open(config_file, "w") as f:
        json.dump(config, f, indent=2)
    
    log.info(f"Calibration saved to {config_path}")
    return config


def main():
    parser = argparse.ArgumentParser(description="AI-powered camera grid calibration")
    parser.add_argument("--screenshot", help="Path to screenshot of the VMS window")
    parser.add_argument("--monitor", type=int, help="Monitor index to capture (1=primary, 2=secondary, etc). Lists all monitors if omitted with --list-monitors")
    parser.add_argument("--list-monitors", action="store_true", help="List all connected monitors and exit")
    parser.add_argument("--config", default="config.json", help="Config file to update")
    parser.add_argument("--dry-run", action="store_true", help="Show results without saving")
    args = parser.parse_args()
    
    # Load AI config
    config_file = Path(args.config)
    if config_file.exists():
        with open(config_file, "r") as f:
            config = json.load(f)
    else:
        config = {}
    
    endpoint = config.get("ai_endpoint", "")
    model = config.get("ai_model", "")
    api_key = config.get("ai_api_key", "")
    
    if not endpoint or not model:
        print("Error: AI endpoint and model must be configured in config.json")
        print("Set 'ai_endpoint' and 'ai_model' fields.")
        sys.exit(1)
    
    # Get screenshot
    if args.screenshot:
        screenshot_path = args.screenshot
    else:
        # Try to capture the screen region
        print("No screenshot provided. Capturing current screen region...")
        try:
            import mss
            import ctypes
            from ctypes import wintypes
            
            sct = mss.MSS()
            
            # Get monitor names via Windows API
            def get_monitor_names():
                """Get friendly names for each monitor using Windows API."""
                names = {}
                try:
                    # Use WMI to get monitor names (more reliable than EnumDisplayMonitors)
                    import subprocess
                    import re
                    
                    # Query WMI for monitor info
                    result = subprocess.run(
                        ['wmic', 'path', 'Win32_DesktopMonitor', 'get', 'Name,MonitorType'],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    
                    if result.returncode == 0:
                        lines = result.stdout.strip().split('\n')
                        monitor_idx = 1
                        for line in lines[1:]:  # Skip header
                            line = line.strip()
                            if line:
                                # Extract monitor name (simplified parsing)
                                names[monitor_idx] = f"Monitor {monitor_idx}"
                                monitor_idx += 1
                    
                    # Fallback: use generic names if WMI fails or returns nothing
                    if not names:
                        for i in range(1, len(sct.monitors)):
                            names[i] = f"Monitor {i}"
                
                except Exception as e:
                    # Fallback: just use generic names
                    for i in range(1, len(sct.monitors)):
                        names[i] = f"Monitor {i}"
                
                return names
            
            monitor_names = get_monitor_names()
            
            # List monitors if requested
            if args.list_monitors:
                print("\n=== Connected Monitors ===")
                for i, mon in enumerate(sct.monitors):
                    if i == 0:
                        label = "All monitors (combined)"
                    else:
                        label = monitor_names.get(i, f"Monitor {i}")
                    # Show position to help identify physical monitors
                    pos = f"({mon['left']}, {mon['top']})"
                    print(f"  [{i}] {label}: {mon['width']}x{mon['height']} at {pos}")
                print("\nUse --monitor <index> to capture a specific monitor.")
                sys.exit(0)
            
            # Determine which monitor to capture
            monitor = None
            selected_monitor_index = None
            if args.monitor is not None:
                # Use specific monitor from command line
                if args.monitor >= len(sct.monitors):
                    print(f"Error: Monitor {args.monitor} not found. Use --list-monitors to see available monitors.")
                    sys.exit(1)
                monitor = sct.monitors[args.monitor]
                selected_monitor_index = args.monitor
                monitor_label = monitor_names.get(args.monitor, f"Monitor {args.monitor}")
                print(f"Capturing {monitor_label}: {monitor['width']}x{monitor['height']} at ({monitor['left']}, {monitor['top']})")
            else:
                # Interactive selection if multiple monitors
                available_monitors = []
                for i, mon in enumerate(sct.monitors):
                    if i > 0:  # Skip combined view
                        available_monitors.append((i, mon, monitor_names.get(i, f"Monitor {i}")))
                
                if len(available_monitors) > 1:
                    # Multiple monitors - ask user to choose
                    print("\n=== Select Monitor ===")
                    print("Note: Monitor numbers may not match Windows display settings.")
                    print("Use the position (left, top) to identify which physical monitor is which.\n")
                    
                    for idx, mon, name in available_monitors:
                        pos = f"({mon['left']}, {mon['top']})"
                        # Determine if this is left or right monitor based on position
                        side = "Left" if mon['left'] == 0 else "Right" if mon['left'] > 0 else "Unknown"
                        print(f"  [{idx}] {side} monitor: {mon['width']}x{mon['height']} at {pos}")
                    
                    try:
                        choice = input(f"\nEnter monitor number (1-{len(available_monitors)}) or 'c' for configured region: ").strip()
                        if choice.lower() == 'c':
                            # Use configured region
                            screen = config.get("screen", {})
                            monitor = {
                                "left": screen.get("x", 0),
                                "top": screen.get("y", 0),
                                "width": screen.get("width", 1920),
                                "height": screen.get("height", 1080),
                            }
                            print(f"Capturing configured region: {monitor['width']}x{monitor['height']} at ({monitor['left']}, {monitor['top']})")
                        else:
                            idx = int(choice)
                            if idx not in [m[0] for m in available_monitors]:
                                print(f"Error: Invalid monitor number")
                                sys.exit(1)
                            monitor = sct.monitors[idx]
                            selected_monitor_index = idx
                            monitor_label = monitor_names.get(idx, f"Monitor {idx}")
                            pos = f"({monitor['left']}, {monitor['top']})"
                            print(f"Capturing {monitor_label}: {monitor['width']}x{monitor['height']} at {pos}")
                    except (ValueError, EOFError):
                        print("Invalid input, using configured region")
                        screen = config.get("screen", {})
                        monitor = {
                            "left": screen.get("x", 0),
                            "top": screen.get("y", 0),
                            "width": screen.get("width", 1920),
                            "height": screen.get("height", 1080),
                        }
                elif len(available_monitors) == 1:
                    # Only one monitor, use it
                    idx, mon, name = available_monitors[0]
                    monitor = mon
                    selected_monitor_index = idx
                    print(f"Capturing {name}: {monitor['width']}x{monitor['height']} at ({monitor['left']}, {monitor['top']})")
                else:
                    # No monitors found, fall back to config
                    screen = config.get("screen", {})
                    monitor = {
                        "left": screen.get("x", 0),
                        "top": screen.get("y", 0),
                        "width": screen.get("width", 1920),
                        "height": screen.get("height", 1080),
                    }
                    print(f"Capturing configured region: {monitor['width']}x{monitor['height']} at ({monitor['left']}, {monitor['top']})")
            
            img = sct.grab(monitor)
            
            screenshot_path = "calibration_screenshot.png"
            import cv2
            import numpy as np
            frame = np.array(img)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            # Save the full screenshot for AI analysis
            cv2.imwrite(screenshot_path, frame)
            print(f"Saved screenshot to {screenshot_path}")
            
            # Also save a debug version showing the capture region
            debug_frame = frame.copy()
            cv2.rectangle(debug_frame, (0, 0), (frame.shape[1]-1, frame.shape[0]-1), (0, 255, 0), 3)
            debug_path = "calibration_debug.png"
            cv2.imwrite(debug_path, debug_frame)
            print(f"Saved debug screenshot to {debug_path}")
        except Exception as e:
            print(f"Failed to capture screen: {e}")
            print("Provide a screenshot with --screenshot <path>")
            sys.exit(1)
    
    if not Path(screenshot_path).exists():
        print(f"Error: Screenshot not found: {screenshot_path}")
        sys.exit(1)
    
    # Call AI
    try:
        response = call_vision_ai(endpoint, model, CALIBRATION_PROMPT, screenshot_path, api_key)
    except Exception as e:
        print(f"Error calling AI: {e}")
        sys.exit(1)
    
    print("\n=== AI Response ===")
    print(response)
    print()
    
    # Parse response
    try:
        layout = parse_ai_response(response)
    except ValueError as e:
        print(f"Error parsing AI response: {e}")
        sys.exit(1)
    
    # Validate
    errors = validate_layout(layout)
    if errors:
        print("=== Validation Warnings ===")
        for err in errors:
            print(f"  - {err}")
        print()
    
    # Show results
    print("=== Detected Layout ===")
    grid = layout.get("grid", {})
    print(f"Grid: {grid.get('rows', '?')}x{grid.get('cols', '?')}")
    print(f"Tiles: {len(grid.get('tiles', []))}")
    for i, tile in enumerate(grid.get("tiles", [])):
        name = tile.get("name", f"Tile {i}")
        print(f"  [{i}] {name}: ({tile.get('x')}, {tile.get('y')}) {tile.get('w')}x{tile.get('h')}")
    
    exclude = layout.get("exclude_regions", [])
    if exclude:
        print(f"\nExclude regions: {len(exclude)}")
        for region in exclude:
            print(f"  - {region.get('type')}: ({region.get('x')}, {region.get('y')}) {region.get('w')}x{region.get('h')}")
    
    if "notes" in layout:
        print(f"\nNotes: {layout['notes']}")
    
    # Save
    if args.dry_run:
        print("\n(Dry run - not saving)")
    else:
        print("\n=== Saving to config ===")
        save_calibration(layout, args.config, monitor_index=selected_monitor_index)
        print("Done. Run 'python monitor.py' to use the new layout.")


if __name__ == "__main__":
    main()