"""
Camera feed analyzer using computer vision.
Analyzes camera frames for objects of interest (people, vehicles, animals).

Usage:
    python analyze_frames.py

Requires: OpenCV, NumPy, Ultralytics YOLO
"""

import time
import logging
from pathlib import Path
from datetime import datetime

import numpy as np
import cv2
from ultralytics import YOLO

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger(__name__)

# Object classes to detect (COCO dataset IDs)
TARGET_CLASSES = {
    0: "person",
    1: "car",
    2: "motorcycle",
    5: "bus",
    15: "dog",
    16: "cat",
}


class FrameAnalyzer:
    """Analyzes video frames for objects using YOLO."""
    
    def __init__(self, model_name="yolov8n.pt", confidence=0.4):
        log.info(f"Loading model: {model_name}")
        self.model = YOLO(model_name)
        self.confidence = confidence
        log.info("Model loaded successfully")
    
    def analyze(self, frame):
        """
        Analyze a frame for objects.
        
        Args:
            frame: numpy array (H, W, 3) BGR image
            
        Returns:
            list of dicts with keys: class_id, label, confidence, bbox
        """
        results = self.model(
            frame,
            classes=list(TARGET_CLASSES.keys()),
            conf=self.confidence,
            verbose=False
        )
        
        detections = []
        for result in results:
            for box in result.boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                
                detections.append({
                    "class_id": cls_id,
                    "label": TARGET_CLASSES.get(cls_id, f"object_{cls_id}"),
                    "confidence": conf,
                    "bbox": (x1, y1, x2, y2)
                })
        
        return detections
    
    def annotate_frame(self, frame, detections):
        """Draw bounding boxes on frame for debugging/visualization."""
        annotated = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            label = det["label"]
            conf = det["confidence"]
            
            color = (0, 0, 255) if label == "person" else (0, 255, 0)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                annotated,
                f"{label} {conf:.2f}",
                (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2
            )
        return annotated


def main():
    """Example usage: analyze a single image file."""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python analyze_frames.py <image_path>")
        print("Example: python analyze_frames.py test_image.jpg")
        return
    
    image_path = sys.argv[1]
    if not Path(image_path).exists():
        print(f"Error: File not found: {image_path}")
        return
    
    # Load image
    frame = cv2.imread(image_path)
    if frame is None:
        print(f"Error: Could not load image: {image_path}")
        return
    
    print(f"Loaded image: {image_path} ({frame.shape[1]}x{frame.shape[0]})")
    
    # Analyze
    analyzer = FrameAnalyzer()
    detections = analyzer.analyze(frame)
    
    if detections:
        print(f"\nFound {len(detections)} object(s):")
        for det in detections:
            print(f"  - {det['label']} ({det['confidence']:.2f}) at {det['bbox']}")
        
        # Save annotated version
        annotated = analyzer.annotate_frame(frame, detections)
        output_path = Path(image_path).stem + "_annotated.jpg"
        cv2.imwrite(output_path, annotated)
        print(f"\nSaved annotated image: {output_path}")
    else:
        print("\nNo objects detected")


if __name__ == "__main__":
    main()