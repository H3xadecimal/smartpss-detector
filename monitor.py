"""
Main monitoring script for SmartPSS camera feeds.
Captures screen region, analyzes frames, sends alerts.

Usage:
    python monitor.py

Requires: OpenCV, NumPy, Ultralytics YOLO, requests
"""

import json
import time
import logging
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np

from analyze_frames import FrameAnalyzer
from notifier import Notifier
from ai_describer import AIDescriber

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("monitor.log")
    ]
)
log = logging.getLogger(__name__)


def load_config(path="config.json"):
    """Load configuration from JSON file."""
    config_file = Path(path)
    if not config_file.exists():
        log.warning(f"Config file not found: {path}, using defaults")
        return {}
    try:
        with open(config_file, "r") as f:
            return json.load(f)
    except Exception as e:
        log.error(f"Failed to load config: {e}")
        return {}


class ScreenRegion:
    """Captures a specific screen region."""
    
    def __init__(self, x, y, width, height):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self._sct = None
    
    def capture(self):
        """Capture the configured screen region."""
        if self._sct is None:
            import mss
            self._sct = mss.MSS()
        
        monitor = {
            "left": self.x,
            "top": self.y,
            "width": self.width,
            "height": self.height,
        }
        
        img = self._sct.grab(monitor)
        frame = np.array(img)
        return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)


class GridSplitter:
    """Splits a frame into a grid of tiles."""
    
    def __init__(self, rows=2, cols=2, start_x=0, start_y=0, end_x=None, end_y=None):
        self.rows = rows
        self.cols = cols
        self.start_x = start_x
        self.start_y = start_y
        self.end_x = end_x
        self.end_y = end_y
    
    def split(self, frame):
        """Split frame into grid tiles."""
        height, width = frame.shape[:2]
        
        end_x = self.end_x or width
        end_y = self.end_y or height
        
        grid_w = end_x - self.start_x
        grid_h = end_y - self.start_y
        tile_w = grid_w // self.cols
        tile_h = grid_h // self.rows
        
        tiles = []
        for row in range(self.rows):
            for col in range(self.cols):
                x1 = self.start_x + col * tile_w
                y1 = self.start_y + row * tile_h
                x2 = x1 + tile_w
                y2 = y1 + tile_h
                
                tile = frame[y1:y2, x1:x2]
                tiles.append(tile)
        
        return tiles


class MotionGate:
    """
    Motion-based triggering to avoid running YOLO on every frame.
    
    Uses background subtraction (MOG2) per tile. Only when motion is
    detected above threshold does the frame get passed to the detector.
    This saves significant GPU/CPU when scenes are static.
    """
    
    def __init__(self, history=500, var_threshold=400, min_area=500, learn_rate=-1):
        # learn_rate=-1 means automatic learning rate
        self.subscribers = [
            cv2.createBackgroundSubtractorMOG2(
                history=history,
                varThreshold=var_threshold,
                detectShadows=True
            )
            for _ in range(16)  # support up to 16 tiles
        ]
        self.min_area = min_area
        self.active = [False] * 16
        # Decay: keep tile "active" for a few frames after motion stops
        self.decay_counters = [0] * 16
        self.decay_frames = 5
    
    def has_motion(self, tile_index, tile):
        """
        Check if tile has significant motion.
        
        Returns True if motion detected (or recently detected within decay window).
        """
        if tile_index >= len(self.subscribers):
            return True  # fallback: always analyze if no subscriber
        
        fgmask = self.subscribers[tile_index].apply(tile)
        
        # Clean up shadows (shadow pixels are 127 in MOG2)
        fgmask = cv2.threshold(fgmask, 200, 255, cv2.THRESH_BINARY)[1]
        fgmask = cv2.dilate(fgmask, None, iterations=2)
        fgmask = cv2.erode(fgmask, None, iterations=2)
        
        # Count motion pixels
        motion_pixels = cv2.countNonZero(fgmask)
        
        if motion_pixels > self.min_area:
            self.active[tile_index] = True
            self.decay_counters[tile_index] = self.decay_frames
            return True
        
        # Decay: stay active for a few frames after motion stops
        if self.decay_counters[tile_index] > 0:
            self.decay_counters[tile_index] -= 1
            return True
        
        self.active[tile_index] = False
        return False


class AlertManager:
    """Manages detection alerts and cooldowns."""
    
    def __init__(self, cooldown_seconds=60.0):
        self.cooldown = cooldown_seconds
        self.last_alerts = {}
    
    def should_alert(self, key):
        """Check if enough time has passed since last alert."""
        now = time.time()
        if key in self.last_alerts:
            if now - self.last_alerts[key] < self.cooldown:
                return False
        
        self.last_alerts[key] = now
        return True


def save_screenshot(frame, detections, output_dir="screenshots"):
    """Save annotated screenshot."""
    Path(output_dir).mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = Path(output_dir) / f"detection_{timestamp}.jpg"
    
    # Annotate
    annotated = frame.copy()
    for det in detections:
        x1, y1, x2, y2 = det["bbox"]
        label = det["label"]
        conf = det["confidence"]
        
        color = (0, 0, 255) if label == "person" else (0, 255, 0)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        cv2.putText(annotated, f"{label} {conf:.2f}", (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    
    cv2.imwrite(str(filename), annotated)
    return filename


def cleanup_screenshots(output_dir="screenshots", retention_days=7):
    """Delete screenshots older than retention_days."""
    if retention_days <= 0:
        return  # disabled
    
    screenshot_path = Path(output_dir)
    if not screenshot_path.exists():
        return
    
    cutoff = time.time() - (retention_days * 86400)
    deleted = 0
    
    for file in screenshot_path.glob("*.jpg"):
        if file.stat().st_mtime < cutoff:
            try:
                file.unlink()
                deleted += 1
            except Exception as e:
                log.warning(f"Failed to delete {file}: {e}")
    
    if deleted:
        log.info(f"Cleaned up {deleted} old screenshots (>{retention_days} days)")


def main():
    """Main monitoring loop."""
    config = load_config()
    
    log.info("=" * 60)
    log.info("SmartPSS Frame Monitor")
    log.info("=" * 60)
    
    # Configuration from config file with fallbacks
    screen_config = config.get("screen", {})
    SCREEN_X = screen_config.get("x", 1920)
    SCREEN_Y = screen_config.get("y", 0)
    SCREEN_W = screen_config.get("width", 1920)
    SCREEN_H = screen_config.get("height", 1032)
    
    grid_config = config.get("grid", {})
    GRID_START_X = grid_config.get("start_x", 237)
    GRID_START_Y = grid_config.get("start_y", 52)
    GRID_END_X = grid_config.get("end_x", 1920)
    GRID_END_Y = grid_config.get("end_y", 990)
    
    CAMERA_NAMES = config.get("camera_names", ["Camera 1", "Camera 2", "Camera 3", "Camera 4"])
    TARGET_FPS = config.get("target_fps", 10)
    COOLDOWN = config.get("alert_cooldown_seconds", 60)
    CONFIDENCE = config.get("confidence_threshold", 0.4)
    MODEL = config.get("model_name", "yolov8n.pt")
    
    # Motion gating config
    motion_config = config.get("motion_gate", {})
    motion_enabled = motion_config.get("enabled", True)
    motion_min_area = motion_config.get("min_area", 500)
    motion_threshold = motion_config.get("var_threshold", 400)
    
    # Screenshot cleanup config
    cleanup_config = config.get("cleanup", {})
    cleanup_enabled = cleanup_config.get("enabled", True)
    retention_days = cleanup_config.get("retention_days", 7)
    cleanup_interval = cleanup_config.get("interval_hours", 24)
    
    log.info(f"Screen region: ({SCREEN_X}, {SCREEN_Y}) {SCREEN_W}x{SCREEN_H}")
    log.info(f"Grid: 2x2 starting at ({GRID_START_X}, {GRID_START_Y})")
    log.info(f"Target FPS: {TARGET_FPS}, Cooldown: {COOLDOWN}s")
    log.info(f"Motion gate: {'enabled' if motion_enabled else 'disabled'}")
    log.info(f"Screenshot cleanup: {'enabled' if cleanup_enabled else 'disabled'} ({retention_days}d retention)")
    log.info("=" * 60)
    
    # Initialize components
    screen = ScreenRegion(SCREEN_X, SCREEN_Y, SCREEN_W, SCREEN_H)
    splitter = GridSplitter(
        rows=2, cols=2,
        start_x=GRID_START_X, start_y=GRID_START_Y,
        end_x=GRID_END_X, end_y=GRID_END_Y
    )
    analyzer = FrameAnalyzer(model_name=MODEL, confidence=CONFIDENCE)
    notifier = Notifier()
    ai_describer = AIDescriber(config)
    alerts = AlertManager(cooldown_seconds=COOLDOWN)
    
    # Motion gate
    motion_gate = None
    if motion_enabled:
        motion_gate = MotionGate(
            var_threshold=motion_threshold,
            min_area=motion_min_area
        )
        log.info("Motion gate initialized")
    
    frame_interval = 1.0 / TARGET_FPS
    last_cleanup = time.time()
    cleanup_interval_seconds = cleanup_interval * 3600
    
    log.info(f"Starting monitoring loop. Press Ctrl+C to stop.")
    
    try:
        while True:
            start_time = time.time()
            
            # Capture screen
            frame = screen.capture()
            
            # Split into tiles
            tiles = splitter.split(frame)
            
            # Analyze each tile
            for idx, tile in enumerate(tiles):
                # Motion gate: skip YOLO if no motion detected
                if motion_gate and not motion_gate.has_motion(idx, tile):
                    continue
                
                detections = analyzer.analyze(tile)
                
                if detections:
                    camera_name = CAMERA_NAMES[idx] if idx < len(CAMERA_NAMES) else f"Tile {idx}"
                    
                    for det in detections:
                        label = det["label"]
                        conf = det["confidence"]
                        
                        # Log all detections
                        notifier.log_detection(camera_name, label, conf)
                        
                        # Alert on people
                        if label == "person":
                            alert_key = f"{camera_name}:person"
                            if alerts.should_alert(alert_key):
                                screenshot_path = save_screenshot(tile, [det])
                                log.info(f"[{camera_name}] PERSON DETECTED - {screenshot_path}")
                                
                                # Get AI description if enabled (async, won't block)
                                ai_description = [""]  # mutable container for callback
                                
                                def on_ai_result(desc, container=ai_description):
                                    container[0] = desc
                                
                                if ai_describer.enabled:
                                    ai_describer.describe(str(screenshot_path), on_ai_result)
                                    # Wait briefly for AI response (max 5s), then send without
                                    import threading
                                    done = threading.Event()
                                    def wait_and_signal():
                                        import time as t
                                        t.sleep(5)
                                        done.set()
                                    threading.Thread(target=wait_and_signal, daemon=True).start()
                                    
                                    # Give AI a moment to respond
                                    for _ in range(50):  # 50 * 0.1s = 5s max
                                        if ai_description[0]:
                                            break
                                        time.sleep(0.1)
                                
                                # Build message
                                message = f"Confidence: {conf:.2f}"
                                if ai_description[0]:
                                    message += f"\n\n{ai_description[0]}"
                                
                                notifier.send(
                                    f"Person detected: {camera_name}",
                                    message,
                                    str(screenshot_path)
                                )
            
            # Periodic screenshot cleanup
            if cleanup_enabled and (time.time() - last_cleanup) > cleanup_interval_seconds:
                cleanup_screenshots("screenshots", retention_days)
                last_cleanup = time.time()
            
            # Maintain target FPS
            elapsed = time.time() - start_time
            if elapsed < frame_interval:
                time.sleep(frame_interval - elapsed)
    
    except KeyboardInterrupt:
        log.info("Stopped by user")
    except Exception as e:
        log.error(f"Error: {e}", exc_info=True)
    finally:
        ai_describer.shutdown()


if __name__ == "__main__":
    main()