"""
Telegram log handler - sends logs to a Telegram channel
Useful for remote monitoring and error tracking
"""

import logging
import asyncio
from datetime import datetime
from telegram import Bot
from telegram.error import TelegramError


class TelegramLogHandler(logging.Handler):
    """
    Custom logging handler that sends logs to a Telegram channel
    """
    
    def __init__(self, bot_token: str, channel_id: str, level=logging.WARNING):
        """
        Initialize Telegram log handler
        
        Args:
            bot_token: Telegram bot token
            channel_id: Channel ID (e.g., -1001234567890 or @channelname)
            level: Minimum log level to send (default: WARNING)
        """
        super().__init__(level)
        self.bot = Bot(token=bot_token)
        self.channel_id = channel_id
        self.enabled = True
        
        # Buffer for rate limiting
        self.last_send_time = {}
        self.min_interval = 2  # Minimum 2 seconds between same messages
        
        # Format for Telegram messages
        formatter = logging.Formatter(
            '%(levelname)s - %(name)s\n%(message)s'
        )
        self.setFormatter(formatter)
    
    def emit(self, record):
        """Send log record to Telegram channel"""
        if not self.enabled:
            return
        
        try:
            # Format the log message
            log_entry = self.format(record)
            
            # Add emoji based on level
            emoji_map = {
                'DEBUG': '🔍',
                'INFO': 'ℹ️',
                'WARNING': '⚠️',
                'ERROR': '❌',
                'CRITICAL': '🚨'
            }
            emoji = emoji_map.get(record.levelname, '📝')
            
            # Create message
            timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
            message = f"{emoji} **{record.levelname}**\n"
            message += f"🕐 {timestamp}\n"
            message += f"📍 {record.name}\n\n"
            message += f"{record.getMessage()}"
            
            # Truncate if too long (Telegram limit is 4096 chars)
            if len(message) > 4000:
                message = message[:3950] + "\n\n... (truncated)"
            
            # Add exception info if present
            if record.exc_info:
                import traceback
                exc_text = ''.join(traceback.format_exception(*record.exc_info))
                if len(message) + len(exc_text) < 3900:
                    message += f"\n\n```\n{exc_text}\n```"
            
            # Rate limiting - avoid spam
            msg_hash = hash(f"{record.levelname}{record.getMessage()[:100]}")
            current_time = datetime.now().timestamp()
            
            if msg_hash in self.last_send_time:
                if current_time - self.last_send_time[msg_hash] < self.min_interval:
                    return  # Skip duplicate message
            
            self.last_send_time[msg_hash] = current_time
            
            # Send to channel asynchronously
            asyncio.create_task(self._send_message(message))
            
        except Exception as e:
            # Don't let logging errors crash the bot
            print(f"Error sending log to Telegram: {e}")
    
    async def _send_message(self, message: str):
        """Send message to Telegram channel"""
        try:
            await self.bot.send_message(
                chat_id=self.channel_id,
                text=message,
                parse_mode='Markdown',
                disable_notification=False
            )
        except TelegramError as e:
            # If channel send fails, just log locally (don't create loop)
            print(f"Failed to send log to Telegram channel: {e}")
        except Exception as e:
            print(f"Unexpected error in Telegram logger: {e}")
    
    def disable(self):
        """Disable sending logs to Telegram"""
        self.enabled = False
    
    def enable(self):
        """Enable sending logs to Telegram"""
        self.enabled = True


def setup_telegram_logging(bot_token: str, channel_id: str, log_level: str = "WARNING"):
    """
    Set up Telegram logging
    
    Args:
        bot_token: Telegram bot token
        channel_id: Channel ID to send logs to
        log_level: Minimum level to log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    if not bot_token or not channel_id:
        return None
    
    level_map = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    
    level = level_map.get(log_level.upper(), logging.WARNING)
    
    # Create Telegram handler
    telegram_handler = TelegramLogHandler(bot_token, channel_id, level=level)
    
    # Add to root logger
    root_logger = logging.getLogger()
    root_logger.addHandler(telegram_handler)
    
    logging.info(f"Telegram logging enabled - sending to channel {channel_id}")
    
    return telegram_handler

