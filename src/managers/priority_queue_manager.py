"""
Priority-based queue manager for tier-based GPU allocation
Reserves slots for higher-tier users
"""

import logging
import asyncio
from typing import Callable, Any
from datetime import datetime
import heapq
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class PriorityRequest:
    """Request with priority for queue"""
    priority: int  # Higher = more priority
    timestamp: datetime
    user_id: int
    handler: Callable
    args: tuple = ()
    kwargs: dict = field(default_factory=dict)
    
    def __lt__(self, other):
        # Higher priority first, then earlier timestamp
        if self.priority != other.priority:
            return self.priority > other.priority
        return self.timestamp < other.timestamp


class PriorityQueueManager:
    """
    Manages GPU requests with priority queues for different tiers
    
    GPU Allocation:
    - Total slots: 6
    - Priority slots: 2 (for Standard/Premium)
    - Shared slots: 4 (for all users)
    """
    
    def __init__(
        self,
        total_slots: int = 6,
        priority_slots: int = 2,
        quota_manager=None
    ):
        """
        Initialize priority queue manager
        
        Args:
            total_slots: Total concurrent GPU operations
            priority_slots: Reserved for Standard/Premium users
            quota_manager: QuotaManager instance
        """
        self.total_slots = total_slots
        self.priority_slots = priority_slots
        self.shared_slots = total_slots - priority_slots
        self.quota_manager = quota_manager
        
        # Semaphores for slot management
        self.priority_semaphore = asyncio.Semaphore(priority_slots)
        self.shared_semaphore = asyncio.Semaphore(total_slots)
        
        # Priority queue (heap)
        self.request_queue = []
        self.queue_lock = asyncio.Lock()
        
        # Statistics
        self.stats = {
            'priority_requests': 0,
            'shared_requests': 0,
            'priority_active': 0,
            'shared_active': 0,
            'queue_size': 0
        }
        
        logger.info(
            f"PriorityQueueManager initialized: "
            f"{total_slots} total ({priority_slots} priority, {self.shared_slots} shared)"
        )
    
    async def process_request(
        self,
        user_id: int,
        handler: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Process request with priority based on user tier
        
        Args:
            user_id: Telegram user ID
            handler: Function to execute
            *args, **kwargs: Arguments for handler
        """
        # Get user priority
        priority = 0
        use_priority_slot = False
        
        if self.quota_manager:
            priority = self.quota_manager.get_user_priority(user_id)
            use_priority_slot = self.quota_manager.should_use_priority_slot(user_id)
        
        # Create priority request
        request = PriorityRequest(
            priority=priority,
            timestamp=datetime.utcnow(),
            user_id=user_id,
            handler=handler,
            args=args,
            kwargs=kwargs
        )
        
        # Add to queue
        async with self.queue_lock:
            heapq.heappush(self.request_queue, request)
            self.stats['queue_size'] = len(self.request_queue)
        
        try:
            if use_priority_slot:
                # Use priority slot
                return await self._process_priority_request(request)
            else:
                # Use shared slot
                return await self._process_shared_request(request)
        finally:
            # Remove from queue
            async with self.queue_lock:
                try:
                    self.request_queue.remove(request)
                    heapq.heapify(self.request_queue)
                except ValueError:
                    pass  # Already removed
                self.stats['queue_size'] = len(self.request_queue)
    
    async def _process_priority_request(self, request: PriorityRequest) -> Any:
        """Process request using priority slot"""
        async with self.priority_semaphore:
            self.stats['priority_active'] += 1
            self.stats['priority_requests'] += 1
            
            try:
                logger.info(
                    f"Processing priority request for user {request.user_id} "
                    f"(priority: {request.priority})"
                )
                
                # Execute handler
                if asyncio.iscoroutinefunction(request.handler):
                    result = await request.handler(*request.args, **request.kwargs)
                else:
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(
                        None,
                        request.handler,
                        *request.args,
                        **request.kwargs
                    )
                
                return result
                
            finally:
                self.stats['priority_active'] -= 1
    
    async def _process_shared_request(self, request: PriorityRequest) -> Any:
        """Process request using shared slot"""
        async with self.shared_semaphore:
            self.stats['shared_active'] += 1
            self.stats['shared_requests'] += 1
            
            try:
                logger.info(
                    f"Processing shared request for user {request.user_id} "
                    f"(priority: {request.priority})"
                )
                
                # Execute handler
                if asyncio.iscoroutinefunction(request.handler):
                    result = await request.handler(*request.args, **request.kwargs)
                else:
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(
                        None,
                        request.handler,
                        *request.args,
                        **request.kwargs
                    )
                
                return result
                
            finally:
                self.stats['shared_active'] -= 1
    
    def get_queue_position(self, user_id: int) -> int:
        """Get user's position in queue"""
        position = 0
        for req in sorted(self.request_queue):
            if req.user_id == user_id:
                return position
            position += 1
        return -1
    
    def get_stats(self) -> dict:
        """Get current statistics"""
        return {
            **self.stats,
            'priority_available': self.priority_semaphore._value,
            'shared_available': self.shared_semaphore._value - self.stats['priority_active'],
            'total_available': self.shared_semaphore._value
        }
    
    def get_status_message(self, user_id: int = None) -> str:
        """Get formatted status message"""
        stats = self.get_stats()
        
        msg = "🖥️ **GPU Status**\n\n"
        msg += f"**Priority Slots:** {stats['priority_active']}/{self.priority_slots} in use\n"
        msg += f"**Shared Slots:** {stats['shared_active']}/{self.total_slots} in use\n"
        msg += f"**Queue:** {stats['queue_size']} waiting\n\n"
        
        if user_id and self.quota_manager:
            use_priority = self.quota_manager.should_use_priority_slot(user_id)
            if use_priority:
                msg += f"✨ **Your Access:** Priority Slots\n"
            else:
                msg += f"📋 **Your Access:** Shared Slots\n"
            
            position = self.get_queue_position(user_id)
            if position >= 0:
                msg += f"**Your Position:** #{position + 1} in queue\n"
        
        return msg

