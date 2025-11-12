"""
Load management and rate limiting for the Telegram bot
Handles concurrent requests, GPU resource management, and user rate limits
"""

import logging
import asyncio
import time
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass, field
from collections import defaultdict, deque
from enum import Enum

logger = logging.getLogger(__name__)


class RequestType(Enum):
    """Types of requests that can be rate limited"""
    TEXT_CHAT = "text_chat"
    IMAGE_GENERATION = "image_generation"
    IMAGE_TRANSFORMATION = "image_transformation"


@dataclass
class RateLimitConfig:
    """Rate limit configuration per request type"""
    max_requests: int  # Maximum requests in time window
    time_window: int   # Time window in seconds
    cooldown: int      # Cooldown after hitting limit (seconds)


@dataclass
class UserRateLimit:
    """Track rate limit for a user"""
    timestamps: deque = field(default_factory=deque)
    cooldown_until: float = 0.0
    
    def is_in_cooldown(self) -> bool:
        """Check if user is in cooldown period"""
        return time.time() < self.cooldown_until
    
    def add_request(self):
        """Add a request timestamp"""
        self.timestamps.append(time.time())
    
    def get_recent_count(self, window: int) -> int:
        """Get count of requests in the time window"""
        cutoff = time.time() - window
        # Remove old timestamps
        while self.timestamps and self.timestamps[0] < cutoff:
            self.timestamps.popleft()
        return len(self.timestamps)
    
    def set_cooldown(self, duration: int):
        """Set cooldown period"""
        self.cooldown_until = time.time() + duration


class LoadManager:
    """
    Manages load, rate limiting, and request queuing for the bot
    """
    
    def __init__(
        self,
        max_concurrent_text: int = 5,
        max_concurrent_image: int = 2,
        max_queue_size: int = 10,
        enable_rate_limiting: bool = True
    ):
        """
        Initialize load manager
        
        Args:
            max_concurrent_text: Max concurrent text generation requests
            max_concurrent_image: Max concurrent image generation requests
            max_queue_size: Maximum queue size for requests
            enable_rate_limiting: Enable rate limiting per user
        """
        self.max_concurrent_text = max_concurrent_text
        self.max_concurrent_image = max_concurrent_image
        self.max_queue_size = max_queue_size
        self.enable_rate_limiting = enable_rate_limiting
        
        # Semaphores for concurrency control
        self.text_semaphore = asyncio.Semaphore(max_concurrent_text)
        self.image_semaphore = asyncio.Semaphore(max_concurrent_image)
        
        # Request queues
        self.image_queue_size = 0
        self.text_queue_size = 0
        
        # Rate limiting per user
        self.user_rate_limits: Dict[int, Dict[RequestType, UserRateLimit]] = defaultdict(
            lambda: {
                RequestType.TEXT_CHAT: UserRateLimit(),
                RequestType.IMAGE_GENERATION: UserRateLimit(),
                RequestType.IMAGE_TRANSFORMATION: UserRateLimit()
            }
        )
        
        # Rate limit configurations
        self.rate_limits = {
            RequestType.TEXT_CHAT: RateLimitConfig(
                max_requests=20,   # 20 messages
                time_window=60,    # per minute
                cooldown=30        # 30 second cooldown
            ),
            RequestType.IMAGE_GENERATION: RateLimitConfig(
                max_requests=5,    # 5 images
                time_window=300,   # per 5 minutes
                cooldown=60        # 1 minute cooldown
            ),
            RequestType.IMAGE_TRANSFORMATION: RateLimitConfig(
                max_requests=10,   # 10 transformations
                time_window=300,   # per 5 minutes
                cooldown=60        # 1 minute cooldown
            )
        }
        
        # Statistics
        self.stats = {
            'total_text_requests': 0,
            'total_image_requests': 0,
            'total_rate_limited': 0,
            'total_queue_full': 0,
            'active_text_requests': 0,
            'active_image_requests': 0
        }
    
    def check_rate_limit(self, user_id: int, request_type: RequestType) -> tuple[bool, Optional[str]]:
        """
        Check if user has exceeded rate limit
        
        Returns:
            (allowed, error_message) tuple
        """
        if not self.enable_rate_limiting:
            return True, None
        
        user_limits = self.user_rate_limits[user_id][request_type]
        config = self.rate_limits[request_type]
        
        # Check cooldown
        if user_limits.is_in_cooldown():
            remaining = int(user_limits.cooldown_until - time.time())
            return False, f"⏳ Please wait {remaining} seconds before trying again."
        
        # Check rate limit
        recent_count = user_limits.get_recent_count(config.time_window)
        if recent_count >= config.max_requests:
            user_limits.set_cooldown(config.cooldown)
            self.stats['total_rate_limited'] += 1
            
            return False, (
                f"⚠️ Rate limit reached! You've made {recent_count} "
                f"{request_type.value} requests in the last {config.time_window}s. "
                f"Please wait {config.cooldown} seconds."
            )
        
        return True, None
    
    def record_request(self, user_id: int, request_type: RequestType):
        """Record a successful request"""
        self.user_rate_limits[user_id][request_type].add_request()
    
    async def process_text_request(
        self,
        user_id: int,
        handler: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Process a text generation request with rate limiting and concurrency control
        
        Args:
            user_id: User ID for rate limiting
            handler: Async function to execute
            *args, **kwargs: Arguments to pass to handler
        """
        # Check rate limit
        allowed, error_msg = self.check_rate_limit(user_id, RequestType.TEXT_CHAT)
        if not allowed:
            raise RateLimitError(error_msg)
        
        # Check queue size
        if self.text_queue_size >= self.max_queue_size:
            self.stats['total_queue_full'] += 1
            raise QueueFullError(
                f"⚠️ Server is busy. Queue is full ({self.max_queue_size} requests). "
                "Please try again in a moment."
            )
        
        self.text_queue_size += 1
        self.stats['total_text_requests'] += 1
        
        try:
            async with self.text_semaphore:
                self.stats['active_text_requests'] += 1
                logger.info(
                    f"Processing text request for user {user_id}. "
                    f"Active: {self.stats['active_text_requests']}"
                )
                
                result = await handler(*args, **kwargs)
                self.record_request(user_id, RequestType.TEXT_CHAT)
                return result
        finally:
            self.text_queue_size -= 1
            self.stats['active_text_requests'] -= 1
    
    async def process_image_request(
        self,
        user_id: int,
        request_type: RequestType,
        handler: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Process an image generation/transformation request with rate limiting and concurrency control
        
        Args:
            user_id: User ID for rate limiting
            request_type: IMAGE_GENERATION or IMAGE_TRANSFORMATION
            handler: Function to execute (can be sync or async)
            *args, **kwargs: Arguments to pass to handler
        """
        # Check rate limit
        allowed, error_msg = self.check_rate_limit(user_id, request_type)
        if not allowed:
            raise RateLimitError(error_msg)
        
        # Check queue size
        if self.image_queue_size >= self.max_queue_size:
            self.stats['total_queue_full'] += 1
            raise QueueFullError(
                f"⚠️ Server is busy. {self.image_queue_size} image requests in queue. "
                "Please try again in a moment."
            )
        
        self.image_queue_size += 1
        self.stats['total_image_requests'] += 1
        
        try:
            async with self.image_semaphore:
                self.stats['active_image_requests'] += 1
                queue_pos = self.image_queue_size
                logger.info(
                    f"Processing {request_type.value} for user {user_id}. "
                    f"Queue position: {queue_pos}, Active: {self.stats['active_image_requests']}"
                )
                
                # Run handler (support both sync and async)
                if asyncio.iscoroutinefunction(handler):
                    result = await handler(*args, **kwargs)
                else:
                    # Run sync function in thread pool to avoid blocking
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(None, handler, *args, **kwargs)
                
                self.record_request(user_id, request_type)
                return result
        finally:
            self.image_queue_size -= 1
            self.stats['active_image_requests'] -= 1
    
    def get_user_stats(self, user_id: int) -> dict:
        """Get rate limit statistics for a user"""
        stats = {}
        for req_type in RequestType:
            user_limits = self.user_rate_limits[user_id][req_type]
            config = self.rate_limits[req_type]
            
            recent_count = user_limits.get_recent_count(config.time_window)
            remaining = config.max_requests - recent_count
            
            stats[req_type.value] = {
                'used': recent_count,
                'remaining': max(0, remaining),
                'limit': config.max_requests,
                'window': config.time_window,
                'in_cooldown': user_limits.is_in_cooldown()
            }
        
        return stats
    
    def get_queue_status(self) -> dict:
        """Get current queue status"""
        return {
            'text_queue': self.text_queue_size,
            'image_queue': self.image_queue_size,
            'active_text': self.stats['active_text_requests'],
            'active_image': self.stats['active_image_requests'],
            'max_text_concurrent': self.max_concurrent_text,
            'max_image_concurrent': self.max_concurrent_image,
            'max_queue_size': self.max_queue_size
        }
    
    def get_global_stats(self) -> dict:
        """Get global statistics"""
        return {
            **self.stats,
            **self.get_queue_status()
        }
    
    def cleanup_old_data(self, max_age_hours: int = 24):
        """Clean up old rate limit data"""
        cutoff = time.time() - (max_age_hours * 3600)
        users_to_remove = []
        
        for user_id, limits in self.user_rate_limits.items():
            # Check if user has any recent activity
            has_recent = any(
                limit.timestamps and limit.timestamps[-1] > cutoff
                for limit in limits.values()
            )
            if not has_recent:
                users_to_remove.append(user_id)
        
        for user_id in users_to_remove:
            del self.user_rate_limits[user_id]
        
        if users_to_remove:
            logger.info(f"Cleaned up rate limit data for {len(users_to_remove)} inactive users")


class RateLimitError(Exception):
    """Raised when rate limit is exceeded"""
    pass


class QueueFullError(Exception):
    """Raised when request queue is full"""
    pass

