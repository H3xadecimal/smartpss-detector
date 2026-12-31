"""
Test script to verify grid splitting and tile coordinates.
This will show you exactly what regions are being captured.
"""

import cv2
import numpy as np
from monitor import ScreenRegion, GridSplitter, load_config


def main():
    config = load_config()
    
    # Get screen config
    screen_config = config.get("screen", {})
    monitor_index = screen_config.get("monitor_index")
    x = screen_config.get("x", 0)
    y = screen_config.get("y", 0)
    width = screen_config.get("width", 1920)
    height = screen_config.get("height", 1080)
    
    print("=== Screen Configuration ===")
    if monitor_index is not None:
        print(f"Monitor index: {monitor_index}")
    else:
        print(f"Region: ({x}, {y}) {width}x{height}")
    print()
    
    # Capture screen
    screen = ScreenRegion(monitor_index=monitor_index, x=x, y=y, width=width, height=height)
    frame = screen.capture()
    print(f"Captured frame: {frame.shape[1]}x{frame.shape[0]}")
    print()
    
    # Get tile config
    grid_config = config.get("grid", {})
    tiles_config = grid_config.get("tiles", [])
    
    if not tiles_config:
        print("ERROR: No tile configuration found!")
        return
    
    print("=== Tile Configuration ===")
    for i, tile in enumerate(tiles_config):
        print(f"Tile {i}: {tile['name']}")
        print(f"  Position: ({tile['x']}, {tile['y']})")
        print(f"  Size: {tile['w']}x{tile['h']}")
    print()
    
    # Split into tiles
    splitter = GridSplitter(tiles=tiles_config)
    tiles = splitter.split(frame)
    
    print(f"=== Split Results ===")
    print(f"Number of tiles: {len(tiles)}")
    for i, tile in enumerate(tiles):
        print(f"Tile {i}: {tile.shape[1]}x{tile.shape[0]}")
    print()
    
    # Draw tile boundaries on the full frame for visual verification
    debug_frame = frame.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0)]
    
    for i, tile_config in enumerate(tiles_config):
        x1, y1 = tile_config["x"], tile_config["y"]
        x2, y2 = x1 + tile_config["w"], y1 + tile_config["h"]
        color = colors[i % len(colors)]
        
        # Draw rectangle
        cv2.rectangle(debug_frame, (x1, y1), (x2, y2), color, 2)
        
        # Add label
        label = tile_config["name"]
        cv2.putText(debug_frame, label, (x1 + 5, y1 + 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    
    # Save debug image
    output_path = "grid_verification.png"
    cv2.imwrite(output_path, debug_frame)
    print(f"Debug image saved to: {output_path}")
    print()
    
    # Save individual tiles for inspection
    print("=== Saving Individual Tiles ===")
    for i, tile in enumerate(tiles):
        tile_path = f"tile_{i}_{tiles_config[i]['name'].replace(' ', '_')}.png"
        cv2.imwrite(tile_path, tile)
        print(f"Saved: {tile_path}")
    
    print()
    print("=== Verification Complete ===")
    print("Check the debug image and individual tiles to verify correct positioning.")
    print("If tiles are misaligned, run: python manual_calibrate.py")


if __name__ == "__main__":
    main()