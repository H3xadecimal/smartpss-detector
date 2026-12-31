"""
Calibration script: capture SmartPSS window and save each tile as an image
so you can verify the crop coordinates are correct.

Usage:
    1. Make sure SmartPSS is open in 2x2 grid layout
    2. Run: python calibrate_tiles.py
    3. Check the 4 output images in ./calibration/
    4. If tiles are wrong, adjust GRID_START_X/Y in smartpss_detector.py
"""
import mss
import numpy as np
import cv2
from pathlib import Path
from datetime import datetime

# Import config from main detector
import sys
sys.path.insert(0, str(Path(__file__).parent))
from smartpss_detector import Config

def main():
    print("=== SmartPSS Tile Calibration ===")
    print(f"Window: ({Config.WINDOW_X}, {Config.WINDOW_Y}) {Config.WINDOW_W}x{Config.WINDOW_H}")
    print(f"Grid start: ({Config.GRID_START_X}, {Config.GRID_START_Y})")
    print(f"Grid end: ({Config.GRID_END_X}, {Config.GRID_END_Y})")
    print()
    
    # Capture window
    sct = mss.mss()
    monitor = {
        "left": Config.WINDOW_X,
        "top": Config.WINDOW_Y,
        "width": Config.WINDOW_W,
        "height": Config.WINDOW_H,
    }
    
    print("Capturing window...")
    img = sct.grab(monitor)
    frame = np.array(img)
    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
    
    # Save full window capture
    output_dir = Path("./calibration")
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    full_path = output_dir / f"{timestamp}_full_window.png"
    cv2.imwrite(str(full_path), frame)
    print(f"Saved full window: {full_path}")
    
    # Crop and save each tile
    grid_w = Config.GRID_END_X - Config.GRID_START_X
    grid_h = Config.GRID_END_Y - Config.GRID_START_Y
    tile_w = grid_w // Config.GRID_COLS
    tile_h = grid_h // Config.GRID_ROWS
    
    print(f"\nTile size: {tile_w}x{tile_h}")
    print(f"\nSaving tiles...")
    
    for row in range(Config.GRID_ROWS):
        for col in range(Config.GRID_COLS):
            x1 = Config.GRID_START_X + col * tile_w
            y1 = Config.GRID_START_Y + row * tile_h
            x2 = x1 + tile_w
            y2 = y1 + tile_h
            
            tile = frame[y1:y2, x1:x2]
            camera_name = Config.CAMERA_NAMES[row * Config.GRID_COLS + col]
            safe_name = camera_name.replace(" ", "_").replace("/", "_")
            
            tile_path = output_dir / f"{timestamp}_tile_{row}{col}_{safe_name}.png"
            cv2.imwrite(str(tile_path), tile)
            print(f"  [{row},{col}] {camera_name}: ({x1},{y1})-({x2},{y2}) -> {tile_path.name}")
    
    print(f"\n=== Done ===")
    print(f"Check the images in {output_dir.absolute()}")
    print(f"If tiles are misaligned, adjust GRID_START_X/Y in smartpss_detector.py")

if __name__ == "__main__":
    main()