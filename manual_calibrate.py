"""
Manual calibration tool for setting tile coordinates.
Use this when AI calibration returns incorrect dimensions.

Usage:
    python manual_calibrate.py
"""

import json
import mss
from pathlib import Path


def load_config(path="config.json"):
    """Load configuration from JSON file."""
    config_file = Path(path)
    if not config_file.exists():
        print(f"Config file not found: {path}")
        return {}
    
    try:
        with open(config_file, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return {}


def save_config(config, path="config.json"):
    """Save configuration to JSON file."""
    config_file = Path(path)
    try:
        with open(config_file, "w") as f:
            json.dump(config, f, indent=2)
        print(f"Configuration saved to {path}")
    except Exception as e:
        print(f"Error saving config: {e}")


def get_monitors():
    """Get list of available monitors."""
    with mss.mss() as sct:
        monitors = []
        for i, mon in enumerate(sct.monitors):
            if i == 0:  # Skip combined view
                continue
            monitors.append({
                "index": i,
                "left": mon["left"],
                "top": mon["top"],
                "width": mon["width"],
                "height": mon["height"]
            })
        return monitors


def select_monitor(monitors):
    """Let user select which monitor SmartPSS is on."""
    if len(monitors) == 1:
        print(f"Only one monitor detected: index {monitors[0]['index']}")
        return monitors[0]["index"]
    
    print("\n=== Select Monitor ===")
    print("Which monitor is SmartPSS on?")
    print("Use Windows Display Settings to check which monitor is which.\n")
    
    for mon in monitors:
        position = "Left" if mon["left"] == 0 else "Right" if mon["left"] > 0 else "Unknown"
        print(f"  [{mon['index']}] {position} monitor: {mon['width']}x{mon['height']} at ({mon['left']}, {mon['top']})")
    
    while True:
        try:
            choice = int(input(f"\nEnter monitor number (1-{len(monitors)}): ").strip())
            if choice in [m["index"] for m in monitors]:
                return choice
            print(f"Invalid choice. Please enter 1-{len(monitors)}")
        except ValueError:
            print("Invalid input. Please enter a number.")


def absolute_to_relative(abs_x, abs_y, monitor):
    """Convert absolute screen coordinates to relative-to-monitor coordinates."""
    return abs_x - monitor["left"], abs_y - monitor["top"]


def relative_to_absolute(rel_x, rel_y, monitor):
    """Convert relative-to-monitor coordinates to absolute screen coordinates."""
    return rel_x + monitor["left"], rel_y + monitor["top"]


def get_tile_dimensions(monitor):
    """Prompt user for tile dimensions in absolute coordinates, then convert to relative."""
    print(f"\n=== Manual Tile Calibration (Monitor {monitor['index']}) ===")
    print("Enter the dimensions for each camera tile.")
    print("Use ShareX to measure the actual camera feed dimensions.")
    print(f"Note: ShareX gives absolute coordinates. We'll convert them to be relative to monitor {monitor['index']}.\n")
    print(f"Monitor {monitor['index']} is at position ({monitor['left']}, {monitor['top']})\n")
    
    tiles = []
    camera_names = []
    
    for i in range(4):
        print(f"Tile {i}:")
        name = input(f"  Camera name (or press enter to skip): ").strip()
        if not name:
            name = f"Camera {i+1}"
        
        # Get absolute coordinates from user
        abs_x = int(input(f"  X coordinate (from ShareX, absolute screen position): "))
        abs_y = int(input(f"  Y coordinate (from ShareX, absolute screen position): "))
        w = int(input(f"  Width: "))
        h = int(input(f"  Height: "))
        
        # Convert to relative coordinates
        rel_x, rel_y = absolute_to_relative(abs_x, abs_y, monitor)
        
        # Validate that the tile is within the monitor bounds
        if rel_x < 0 or rel_y < 0 or rel_x + w > monitor["width"] or rel_y + h > monitor["height"]:
            print(f"\n  WARNING: Tile extends beyond monitor {monitor['index']} bounds!")
            print(f"  Monitor bounds: ({monitor['left']}, {monitor['top']}) to ({monitor['left'] + monitor['width']}, {monitor['top'] + monitor['height']})")
            print(f"  Tile bounds: ({abs_x}, {abs_y}) to ({abs_x + w}, {abs_y + h})")
            print(f"  Relative position: ({rel_x}, {rel_y}), size: {w}x{h}")
            
            response = input("  Continue anyway? (y/n): ").strip().lower()
            if response != 'y':
                print("  Skipping this tile.")
                continue
        
        tiles.append({
            "name": name,
            "x": rel_x,
            "y": rel_y,
            "w": w,
            "h": h
        })
        camera_names.append(name)
        
        print(f"  Converted: absolute ({abs_x}, {abs_y}) -> relative ({rel_x}, {rel_y})\n")
    
    return tiles, camera_names


def main():
    """Main calibration function."""
    config = load_config()
    
    print("Current configuration:")
    screen_config = config.get("screen", {})
    monitor_index = screen_config.get("monitor_index")
    if monitor_index is not None:
        print(f"  Monitor index: {monitor_index}")
    else:
        print(f"  Screen region: ({screen_config.get('x', 0)}, {screen_config.get('y', 0)}) "
              f"{screen_config.get('width', 1920)}x{screen_config.get('height', 1080)}")
    print(f"  Grid tiles: {len(config.get('grid', {}).get('tiles', []))}")
    print()
    
    response = input("Do you want to:\n  [1] Recalibrate all tiles\n  [2] Keep current configuration\nEnter choice (1 or 2): ").strip()
    
    if response == "1":
        # Get available monitors
        monitors = get_monitors()
        if not monitors:
            print("ERROR: No monitors detected!")
            return
        
        # Select monitor
        selected_index = select_monitor(monitors)
        selected_monitor = next(m for m in monitors if m["index"] == selected_index)
        
        # Get tile dimensions
        tiles, camera_names = get_tile_dimensions(selected_monitor)
        
        if not tiles:
            print("No tiles configured. Exiting.")
            return
        
        # Update config
        if "screen" not in config:
            config["screen"] = {}
        config["screen"]["monitor_index"] = selected_index
        
        if "grid" not in config:
            config["grid"] = {}
        
        config["grid"]["tiles"] = tiles
        config["grid"]["rows"] = 2
        config["grid"]["cols"] = 2
        config["grid"]["start_x"] = 0
        config["grid"]["start_y"] = 0
        config["grid"]["end_x"] = selected_monitor["width"]
        config["grid"]["end_y"] = selected_monitor["height"]
        
        # Update camera names
        config["camera_names"] = camera_names
        
        save_config(config)
        
        print("\n=== Calibration Complete ===")
        print(f"Monitor: {selected_index} ({selected_monitor['width']}x{selected_monitor['height']} at ({selected_monitor['left']}, {selected_monitor['top']}))")
        print("Tiles configured (relative to monitor):")
        for i, tile in enumerate(tiles):
            abs_x, abs_y = relative_to_absolute(tile["x"], tile["y"], selected_monitor)
            print(f"  {i}: {tile['name']}")
            print(f"     Relative: ({tile['x']}, {tile['y']}) {tile['w']}x{tile['h']}")
            print(f"     Absolute: ({abs_x}, {abs_y}) {tile['w']}x{tile['h']}")
        
        print("\nYou can now run: python monitor.py")
    else:
        print("Configuration unchanged.")


if __name__ == "__main__":
    main()