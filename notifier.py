"""
Notification sender for detection alerts.
Supports Discord webhooks and local logging.

Usage:
    python notifier.py --test

Requires: requests library
"""

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

import requests

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


class Notifier:
    """Sends notifications via configured channels."""
    
    def __init__(self, config_path="config.json"):
        self.config = self._load_config(config_path)
        self.method = self.config.get("notification_method", "console")
        
        # Lazy-load notification methods based on config
        self._discord_webhook = None
        self._discord_bot = None
        self._telegram = None
        self._ntfy = None
    
    def _load_config(self, config_path):
        """Load configuration from JSON file."""
        config_file = Path(config_path)
        if not config_file.exists():
            log.warning(f"Config file not found: {config_path}, using defaults")
            return {}
        
        try:
            with open(config_file, "r") as f:
                return json.load(f)
        except Exception as e:
            log.error(f"Failed to load config: {e}")
            return {}
    
    def _get_discord_webhook(self):
        """Lazy-load Discord webhook sender."""
        if self._discord_webhook is None:
            url = self.config.get("discord_webhook_url", "")
            if url:
                self._discord_webhook = DiscordWebhookNotifier(url)
            else:
                log.warning("Discord webhook URL not configured")
        return self._discord_webhook
    
    def _get_discord_bot(self):
        """Lazy-load Discord bot sender."""
        if self._discord_bot is None:
            token = self.config.get("discord_bot_token", "")
            channel_id = self.config.get("discord_bot_channel_id", "")
            if token and channel_id:
                self._discord_bot = DiscordBotNotifier(token, channel_id)
            else:
                log.warning("Discord bot token or channel_id not configured")
        return self._discord_bot
    
    def _get_telegram(self):
        """Lazy-load Telegram sender."""
        if self._telegram is None:
            token = self.config.get("telegram_bot_token", "")
            chat_id = self.config.get("telegram_chat_id", "")
            if token and chat_id:
                self._telegram = TelegramNotifier(token, chat_id)
            else:
                log.warning("Telegram bot token or chat_id not configured")
        return self._telegram
    
    def _get_ntfy(self):
        """Lazy-load ntfy sender."""
        if self._ntfy is None:
            topic = self.config.get("ntfy_topic", "")
            if topic:
                self._ntfy = NtfyNotifier(topic)
            else:
                log.warning("ntfy topic not configured")
        return self._ntfy
    
    def send(self, title, message, image_path=None):
        """Send notification via configured method."""
        if self.method == "discord_webhook":
            notifier = self._get_discord_webhook()
            if notifier:
                notifier.send(title, message, image_path)
        elif self.method == "discord_bot":
            notifier = self._get_discord_bot()
            if notifier:
                notifier.send(title, message, image_path)
        elif self.method == "telegram":
            notifier = self._get_telegram()
            if notifier:
                notifier.send(title, message, image_path)
        elif self.method == "ntfy":
            notifier = self._get_ntfy()
            if notifier:
                notifier.send(title, message, image_path)
        elif self.method == "console":
            log.info(f"[NOTIFICATION] {title}: {message}")
        else:
            log.warning(f"Unknown notification method: {self.method}")
    
    def log_detection(self, camera_name, label, confidence):
        """Log detection to console."""
        log.info(f"[{camera_name}] {label} detected ({confidence:.2f})")
    
    def log_detection(self, camera_name, label, confidence):
        """Log detection to console."""
        log.info(f"[{camera_name}] {label} detected ({confidence:.2f})")


class DiscordWebhookNotifier:
    """Sends notifications via Discord webhook."""
    
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url
    
    def send(self, title, message, image_path=None):
        try:
            if image_path and Path(image_path).exists():
                embed = {
                    "title": title,
                    "description": message,
                    "color": 0x00ff00,
                }
                
                with open(image_path, "rb") as f:
                    files = {"file": (Path(image_path).name, f, "image/jpeg")}
                    data = {
                        "payload_json": json.dumps({
                            "embeds": [embed],
                            "username": "Frame Analyzer"
                        })
                    }
                    
                    response = requests.post(
                        self.webhook_url,
                        data=data,
                        files=files,
                        timeout=10
                    )
                    response.raise_for_status()
            else:
                embed = {
                    "title": title,
                    "description": message,
                    "color": 0x00ff00,
                }
                
                payload = {
                    "embeds": [embed],
                    "username": "Frame Analyzer"
                }
                
                response = requests.post(
                    self.webhook_url,
                    json=payload,
                    timeout=10
                )
            
            response.raise_for_status()
            log.info(f"Discord webhook notification sent: {title}")
        except requests.RequestException as e:
            log.error(f"Failed to send Discord webhook notification: {e}")


class DiscordBotNotifier:
    """Sends notifications via Discord bot."""
    
    def __init__(self, bot_token, channel_id):
        self.bot_token = bot_token
        self.channel_id = channel_id
        self.api_base = f"https://discord.com/api/v10/channels/{channel_id}/messages"
        self.headers = {
            "Authorization": f"Bot {bot_token}",
            "Content-Type": "application/json"
        }
    
    def send(self, title, message, image_path=None):
        try:
            embed = {
                "title": title,
                "description": message,
                "color": 0x00ff00,
            }
            
            payload = {
                "embeds": [embed]
            }
            
            # Send text message first
            response = requests.post(
                self.api_base,
                headers=self.headers,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            # If image provided, send as separate message with attachment
            if image_path and Path(image_path).exists():
                with open(image_path, "rb") as f:
                    files = {"file": (Path(image_path).name, f, "image/jpeg")}
                    # Remove auth header for multipart (requests handles it)
                    headers = {k: v for k, v in self.headers.items() if k != "Content-Type"}
                    response = requests.post(
                        self.api_base,
                        headers=headers,
                        files=files,
                        timeout=10
                    )
                    response.raise_for_status()
            
            log.info(f"Discord bot notification sent: {title}")
        except requests.RequestException as e:
            log.error(f"Failed to send Discord bot notification: {e}")


class TelegramNotifier:
    """Sends notifications via Telegram bot."""
    
    def __init__(self, bot_token, chat_id):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_base = f"https://api.telegram.org/bot{bot_token}"
    
    def send(self, title, message, image_path=None):
        try:
            text = f"{title}\n\n{message}"
            
            if image_path and Path(image_path).exists():
                # Send photo with caption
                url = f"{self.api_base}/sendPhoto"
                with open(image_path, "rb") as f:
                    files = {"photo": f}
                    data = {
                        "chat_id": self.chat_id,
                        "caption": text
                    }
                    response = requests.post(url, files=files, data=data, timeout=10)
            else:
                # Send text message
                url = f"{self.api_base}/sendMessage"
                data = {
                    "chat_id": self.chat_id,
                    "text": text
                }
                response = requests.post(url, json=data, timeout=10)
            
            response.raise_for_status()
            log.info(f"Telegram notification sent: {title}")
        except requests.RequestException as e:
            log.error(f"Failed to send Telegram notification: {e}")


class NtfyNotifier:
    """Sends notifications via ntfy.sh."""
    
    def __init__(self, topic):
        self.topic = topic
        self.url = f"https://ntfy.sh/{topic}"
    
    def send(self, title, message, image_path=None):
        try:
            headers = {
                "Title": title,
                "Priority": "high",
                "Tags": "warning,house"
            }
            
            if image_path and Path(image_path).exists():
                # ntfy supports file attachments
                with open(image_path, "rb") as f:
                    response = requests.post(
                        self.url,
                        headers=headers,
                        data=message.encode("utf-8"),
                        files={"file": f},
                        timeout=10
                    )
            else:
                response = requests.post(
                    self.url,
                    headers=headers,
                    data=message.encode("utf-8"),
                    timeout=10
                )
            
            response.raise_for_status()
            log.info(f"ntfy notification sent: {title}")
        except requests.RequestException as e:
            log.error(f"Failed to send ntfy notification: {e}")


def main():
    """Test the notifier."""
    parser = argparse.ArgumentParser(description="Test notification system")
    parser.add_argument("--test", action="store_true", help="Send test notification")
    args = parser.parse_args()
    
    notifier = Notifier()
    
    if args.test:
        print(f"Testing notification method: {notifier.method}")
        print("Sending test notification...")
        notifier.send(
            "Test Notification",
            "This is a test from the frame analyzer"
        )
        print("Done. Check your configured notification channel.")
    else:
        print("Notifier module loaded successfully")
        print(f"Configured method: {notifier.method}")


if __name__ == "__main__":
    main()