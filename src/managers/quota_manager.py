"""
Quota and tier management system
Handles daily limits, token counting, and tier-based access control
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class UserTier(Enum):
    """User subscription tiers"""
    FREE = "free"
    STANDARD = "standard"
    PREMIUM = "premium"


class QuotaManager:
    """
    Manages user quotas, tiers, and usage limits
    """
    
    # Tier configurations
    TIER_CONFIG = {
        UserTier.FREE: {
            'name': 'Free',
            'daily_images': 3,
            'daily_tokens': 10000,  # ~10k tokens per day
            'image_cooldown': 300,  # 5 minutes between images
            'priority': 0,
            'price': 0
        },
        UserTier.STANDARD: {
            'name': 'Standard',
            'daily_images': 50,
            'daily_tokens': 100000,  # ~100k tokens per day
            'image_cooldown': 60,  # 1 minute between images
            'priority': 1,
            'price': 9.99  # $9.99/month
        },
        UserTier.PREMIUM: {
            'name': 'Premium',
            'daily_images': -1,  # -1 = unlimited
            'daily_tokens': -1,  # -1 = unlimited
            'image_cooldown': 30,  # 30 seconds between images
            'priority': 2,
            'price': 29.99  # $29.99/month
        }
    }
    
    def __init__(self, db_handler=None):
        self.db = db_handler
        logger.info("QuotaManager initialized")
    
    # ==================== TIER MANAGEMENT ====================
    
    def get_user_tier(self, user_id: int) -> UserTier:
        """Get user's current tier"""
        if not self.db:
            return UserTier.FREE
        
        user = self.db.get_user(user_id)
        if not user:
            return UserTier.FREE
        
        tier_str = user.get('subscription', {}).get('tier', 'free')
        
        try:
            return UserTier(tier_str)
        except ValueError:
            return UserTier.FREE
    
    def set_user_tier(self, user_id: int, tier: UserTier, duration_days: int = 30) -> bool:
        """
        Set user's tier with expiration
        
        Args:
            user_id: Telegram user ID
            tier: New tier to assign
            duration_days: Days until expiration (0 = permanent)
        """
        if not self.db:
            return False
        
        expires_at = None
        if duration_days > 0:
            expires_at = datetime.utcnow() + timedelta(days=duration_days)
        
        subscription = {
            'tier': tier.value,
            'started_at': datetime.utcnow(),
            'expires_at': expires_at,
            'auto_renew': False
        }
        
        result = self.db.update_user(user_id, {'subscription': subscription})
        
        if result:
            logger.info(f"Set user {user_id} to tier {tier.value}")
        
        return result
    
    def check_tier_expiration(self, user_id: int) -> bool:
        """
        Check if user's tier has expired and downgrade if needed
        
        Returns:
            True if tier was downgraded
        """
        if not self.db:
            return False
        
        user = self.db.get_user(user_id)
        if not user:
            return False
        
        subscription = user.get('subscription', {})
        expires_at = subscription.get('expires_at')
        
        if expires_at and isinstance(expires_at, datetime):
            if datetime.utcnow() > expires_at:
                # Tier expired, downgrade to free
                self.set_user_tier(user_id, UserTier.FREE, duration_days=0)
                logger.info(f"User {user_id} tier expired, downgraded to FREE")
                return True
        
        return False
    
    def get_tier_info(self, tier: UserTier) -> Dict:
        """Get configuration for a tier"""
        return self.TIER_CONFIG[tier].copy()
    
    # ==================== QUOTA CHECKING ====================
    
    def _get_daily_usage(self, user_id: int) -> Dict:
        """Get user's usage for current day"""
        if not self.db:
            return {'images_today': 0, 'tokens_today': 0, 'last_reset': datetime.utcnow()}
        
        user = self.db.get_user(user_id)
        if not user:
            return {'images_today': 0, 'tokens_today': 0, 'last_reset': datetime.utcnow()}
        
        usage = user.get('daily_usage', {
            'images_today': 0,
            'tokens_today': 0,
            'last_reset': datetime.utcnow()
        })
        
        # Check if we need to reset (new day)
        last_reset = usage.get('last_reset')
        if isinstance(last_reset, datetime):
            now = datetime.utcnow()
            if now.date() > last_reset.date():
                # New day, reset counters
                usage = {
                    'images_today': 0,
                    'tokens_today': 0,
                    'last_reset': now
                }
                self.db.update_user(user_id, {'daily_usage': usage})
        
        return usage
    
    def check_image_quota(self, user_id: int) -> Tuple[bool, Optional[str]]:
        """
        Check if user can generate an image
        
        Returns:
            (allowed, error_message)
        """
        # Check tier expiration first
        self.check_tier_expiration(user_id)
        
        tier = self.get_user_tier(user_id)
        tier_config = self.TIER_CONFIG[tier]
        daily_limit = tier_config['daily_images']
        
        # Unlimited
        if daily_limit == -1:
            return True, None
        
        # Check daily usage
        usage = self._get_daily_usage(user_id)
        images_used = usage.get('images_today', 0)
        
        if images_used >= daily_limit:
            remaining_time = self._get_time_until_reset()
            return False, (
                f"⚠️ Daily image limit reached!\n\n"
                f"**{tier_config['name']} Tier:** {daily_limit} images/day\n"
                f"Used today: {images_used}/{daily_limit}\n"
                f"Resets in: {remaining_time}\n\n"
                f"Upgrade your tier with /upgrade for more images!"
            )
        
        return True, None
    
    def check_token_quota(self, user_id: int, tokens_needed: int) -> Tuple[bool, Optional[str]]:
        """
        Check if user has enough token quota
        
        Returns:
            (allowed, error_message)
        """
        # Check tier expiration first
        self.check_tier_expiration(user_id)
        
        tier = self.get_user_tier(user_id)
        tier_config = self.TIER_CONFIG[tier]
        daily_limit = tier_config['daily_tokens']
        
        # Unlimited
        if daily_limit == -1:
            return True, None
        
        # Check daily usage
        usage = self._get_daily_usage(user_id)
        tokens_used = usage.get('tokens_today', 0)
        
        if tokens_used + tokens_needed > daily_limit:
            remaining_time = self._get_time_until_reset()
            return False, (
                f"⚠️ Daily token limit reached!\n\n"
                f"**{tier_config['name']} Tier:** {daily_limit:,} tokens/day\n"
                f"Used today: {tokens_used:,}/{daily_limit:,}\n"
                f"This request needs: {tokens_needed:,} tokens\n"
                f"Resets in: {remaining_time}\n\n"
                f"Upgrade your tier with /upgrade for more tokens!"
            )
        
        return True, None
    
    def check_cooldown(self, user_id: int) -> Tuple[bool, Optional[str]]:
        """
        Check if user needs to wait before next image generation
        
        Returns:
            (allowed, error_message)
        """
        if not self.db:
            return True, None
        
        tier = self.get_user_tier(user_id)
        tier_config = self.TIER_CONFIG[tier]
        cooldown_seconds = tier_config['image_cooldown']
        
        user = self.db.get_user(user_id)
        if not user:
            return True, None
        
        last_image_time = user.get('last_image_generation')
        
        if last_image_time and isinstance(last_image_time, datetime):
            time_since = (datetime.utcnow() - last_image_time).total_seconds()
            
            if time_since < cooldown_seconds:
                wait_time = int(cooldown_seconds - time_since)
                return False, (
                    f"⏳ **Cooldown Active**\n\n"
                    f"Please wait **{wait_time} seconds** before generating another image.\n"
                    f"Your tier cooldown: {cooldown_seconds} seconds"
                )
        
        return True, None
    
    # ==================== USAGE TRACKING ====================
    
    def increment_image_usage(self, user_id: int) -> bool:
        """Increment user's daily image count"""
        if not self.db:
            return False
        
        usage = self._get_daily_usage(user_id)
        usage['images_today'] = usage.get('images_today', 0) + 1
        
        # Update last generation time for cooldown
        updates = {
            'daily_usage': usage,
            'last_image_generation': datetime.utcnow()
        }
        
        return self.db.update_user(user_id, updates)
    
    def increment_token_usage(self, user_id: int, tokens: int) -> bool:
        """Increment user's daily token count"""
        if not self.db:
            return False
        
        usage = self._get_daily_usage(user_id)
        usage['tokens_today'] = usage.get('tokens_today', 0) + tokens
        
        return self.db.update_user(user_id, {'daily_usage': usage})
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text
        Rough estimate: ~4 characters per token
        """
        return len(text) // 4 + 1
    
    # ==================== PRIORITY ====================
    
    def get_user_priority(self, user_id: int) -> int:
        """
        Get user's queue priority based on tier
        Higher number = higher priority
        """
        tier = self.get_user_tier(user_id)
        return self.TIER_CONFIG[tier]['priority']
    
    def should_use_priority_slot(self, user_id: int) -> bool:
        """
        Check if user should use priority GPU slot
        Only Standard and Premium tiers get priority slots
        """
        tier = self.get_user_tier(user_id)
        return tier in [UserTier.STANDARD, UserTier.PREMIUM]
    
    # ==================== USER INFO ====================
    
    def get_quota_status(self, user_id: int) -> Dict:
        """Get user's current quota status"""
        tier = self.get_user_tier(user_id)
        tier_config = self.TIER_CONFIG[tier]
        usage = self._get_daily_usage(user_id)
        
        images_used = usage.get('images_today', 0)
        tokens_used = usage.get('tokens_today', 0)
        
        images_limit = tier_config['daily_images']
        tokens_limit = tier_config['daily_tokens']
        
        # Calculate remaining
        images_remaining = "Unlimited" if images_limit == -1 else max(0, images_limit - images_used)
        tokens_remaining = "Unlimited" if tokens_limit == -1 else max(0, tokens_limit - tokens_used)
        
        # Get subscription info
        user = self.db.get_user(user_id) if self.db else None
        subscription = user.get('subscription', {}) if user else {}
        expires_at = subscription.get('expires_at')
        
        return {
            'tier': tier.value,
            'tier_name': tier_config['name'],
            'images_used': images_used,
            'images_limit': images_limit if images_limit != -1 else "Unlimited",
            'images_remaining': images_remaining,
            'tokens_used': tokens_used,
            'tokens_limit': tokens_limit if tokens_limit != -1 else "Unlimited",
            'tokens_remaining': tokens_remaining,
            'cooldown': tier_config['image_cooldown'],
            'priority': tier_config['priority'],
            'expires_at': expires_at,
            'resets_in': self._get_time_until_reset()
        }
    
    def get_all_tiers_info(self) -> str:
        """Get formatted information about all tiers"""
        msg = "💎 **Subscription Tiers**\n\n"
        
        for tier in UserTier:
            config = self.TIER_CONFIG[tier]
            
            msg += f"**{config['name']} Tier**"
            if config['price'] > 0:
                msg += f" - ${config['price']}/month"
            else:
                msg += " - Free"
            msg += "\n"
            
            # Images
            if config['daily_images'] == -1:
                msg += f"  🎨 Images: Unlimited\n"
            else:
                msg += f"  🎨 Images: {config['daily_images']}/day\n"
            
            # Tokens
            if config['daily_tokens'] == -1:
                msg += f"  💬 Tokens: Unlimited\n"
            else:
                msg += f"  💬 Tokens: {config['daily_tokens']:,}/day\n"
            
            # Cooldown
            msg += f"  ⏱️ Cooldown: {config['image_cooldown']}s between images\n"
            
            # Priority
            priority_text = ["Standard", "Priority", "VIP"][config['priority']]
            msg += f"  ⚡ Queue: {priority_text}\n"
            
            msg += "\n"
        
        msg += "Use /upgrade to upgrade your tier!"
        
        return msg
    
    # ==================== HELPERS ====================
    
    def _get_time_until_reset(self) -> str:
        """Get formatted time until daily reset"""
        now = datetime.utcnow()
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        delta = tomorrow - now
        
        hours = delta.seconds // 3600
        minutes = (delta.seconds % 3600) // 60
        
        return f"{hours}h {minutes}m"
    
    # ==================== ADMIN FUNCTIONS ====================
    
    def reset_user_quotas(self, user_id: int) -> bool:
        """Admin: Reset user's daily quotas"""
        if not self.db:
            return False
        
        usage = {
            'images_today': 0,
            'tokens_today': 0,
            'last_reset': datetime.utcnow()
        }
        
        return self.db.update_user(user_id, {'daily_usage': usage})
    
    def get_quota_statistics(self) -> Dict:
        """Admin: Get global quota statistics"""
        if not self.db:
            return {}
        
        users = self.db.get_all_users()
        
        stats = {
            'total_users': len(users),
            'free_users': 0,
            'standard_users': 0,
            'premium_users': 0,
            'total_images_today': 0,
            'total_tokens_today': 0
        }
        
        for user in users:
            tier_str = user.get('subscription', {}).get('tier', 'free')
            stats[f'{tier_str}_users'] += 1
            
            usage = user.get('daily_usage', {})
            stats['total_images_today'] += usage.get('images_today', 0)
            stats['total_tokens_today'] += usage.get('tokens_today', 0)
        
        return stats


class QuotaError(Exception):
    """Raised when quota limit is exceeded"""
    pass


class CooldownError(Exception):
    """Raised when cooldown is active"""
    pass

