"""
AI scene describer for detection events.
Sends screenshots to a local vision-language model (Qwen4 or similar)
to get natural language descriptions of what's happening.

Optimized for local inference:
- Queue-based (doesn't block the detection loop)
- Singleton worker thread (one request at a time)
- Configurable max tokens and timeout

Usage:
    Used internally by monitor.py, or test standalone:
    python ai_describer.py --test <image_path>
"""

import json
import logging
import queue
import threading
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)


class AIDescriber:
    """
    Queued AI scene describer.
    
    Enqueue images for description; a single background worker processes
    them one at a time so the detection loop is never blocked. Results are
    delivered via callback.
    """
    
    def __init__(self, config):
        self.enabled = config.get("ai_enabled", False)
        self.endpoint = config.get("ai_endpoint", "")
        self.model = config.get("ai_model", "qwen4")
        self.max_tokens = config.get("ai_max_tokens", 150)
        self.timeout = config.get("ai_timeout", 30)
        self.api_key = config.get("ai_api_key", "")
        
        # Queue and worker
        self._queue = queue.Queue(maxsize=config.get("ai_queue_max", 10))
        self._worker = None
        self._stop_event = threading.Event()
        
        if self.enabled and self.endpoint:
            self._worker = threading.Thread(target=self._process_queue, daemon=True)
            self._worker.start()
            log.info(f"AI describer enabled: {self.model} at {self.endpoint}")
        elif self.enabled:
            log.warning("AI enabled but no endpoint configured, disabling")
            self.enabled = False
    
    def describe(self, image_path, callback):
        """
        Enqueue an image for AI description.
        
        Args:
            image_path: path to the screenshot
            callback: function(description_text) called when done
        """
        if not self.enabled:
            return
        
        try:
            self._queue.put_nowait((image_path, callback))
        except queue.Full:
            log.warning("AI queue full, dropping description request")
    
    def _process_queue(self):
        """Background worker: process queue one item at a time."""
        while not self._stop_event.is_set():
            try:
                image_path, callback = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue
            
            try:
                description = self._call_ai(image_path)
                if description and callback:
                    callback(description)
            except Exception as e:
                log.error(f"AI description failed: {e}")
            finally:
                self._queue.task_done()
    
    def _call_ai(self, image_path):
        """
        Call the vision-language model API.
        
        Supports OpenAI-compatible /v1/chat/completions endpoints
        (works with ollama, llama.cpp server, vllm, LM Studio, etc.)
        """
        # Read and encode image
        with open(image_path, "rb") as f:
            import base64
            img_data = base64.b64encode(f.read()).decode("utf-8")
        
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Describe what is happening in this security camera frame "
                                "in one short sentence. Focus on any person or animal and "
                                "what they are doing."
                            )
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{img_data}"
                            }
                        }
                    ]
                }
            ]
        }
        
        response = requests.post(
            self.endpoint,
            headers=headers,
            json=payload,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        result = response.json()
        # OpenAI-compatible response format
        return result["choices"][0]["message"]["content"].strip()
    
    def shutdown(self):
        """Stop the worker thread."""
        self._stop_event.set()
        if self._worker:
            self._worker.join(timeout=2.0)


def main():
    """Test the AI describer standalone."""
    import argparse
    
    logging.basicConfig(level=logging.INFO)
    
    parser = argparse.ArgumentParser(description="Test AI scene describer")
    parser.add_argument("--test", metavar="IMAGE", help="Describe an image")
    parser.add_argument("--config", default="config.json", help="Config file")
    args = parser.parse_args()
    
    if not args.test:
        print("Usage: python ai_describer.py --test <image_path>")
        return
    
    # Load config
    config_file = Path(args.config)
    if config_file.exists():
        with open(config_file) as f:
            config = json.load(f)
    else:
        config = {}
    
    # Force enable for testing
    config["ai_enabled"] = True
    
    describer = AIDescriber(config)
    
    if not describer.enabled:
        print("AI not configured. Set ai_endpoint in config.json")
        return
    
    print(f"Describing {args.test}...")
    
    result = []
    done = threading.Event()
    
    def on_result(desc):
        result.append(desc)
        done.set()
    
    describer.describe(args.test, on_result)
    done.wait(timeout=describer.timeout + 5)
    
    if result:
        print(f"\nDescription: {result[0]}")
    else:
        print("\nNo description received (timeout or error)")
    
    describer.shutdown()


if __name__ == "__main__":
    main()