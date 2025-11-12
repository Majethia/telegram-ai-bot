"""
Admin handler for bot owner commands
Provides system management, user administration, and analytics
"""

import logging
from typing import List, Optional
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes
from src.config import Config
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)


class AdminHandler:
    """Handle admin-only commands and operations"""
    
    def __init__(self, db_handler=None, load_manager=None, quota_manager=None):
        self.config = Config()
        self.db = db_handler
        self.load_manager = load_manager
        self.quota = quota_manager
        self.admin_ids = self._parse_admin_ids()
        
        logger.info(f"AdminHandler initialized with {len(self.admin_ids)} admin(s)")
    
    def _parse_admin_ids(self) -> List[int]:
        """Parse admin IDs from config"""
        admin_str = self.config.ADMIN_USER_IDS
        if not admin_str:
            return []
        
        try:
            # Split by comma and convert to integers
            admin_ids = [int(id.strip()) for id in admin_str.split(',') if id.strip()]
            return admin_ids
        except ValueError as e:
            logger.error(f"Error parsing admin IDs: {e}")
            return []
    
    def is_admin(self, user_id: int) -> bool:
        """Check if user is an admin"""
        return user_id in self.admin_ids
    
    async def check_admin(self, update: Update) -> bool:
        """Check if user is admin and send error if not"""
        user_id = update.effective_user.id
        if not self.is_admin(user_id):
            await update.message.reply_text("❌ This command is only available to bot administrators.")
            return False
        return True
    
    # ==================== ADMIN COMMANDS ====================
    
    async def admin_menu_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show admin menu"""
        if not await self.check_admin(update):
            return
        
        keyboard = [
            [
                InlineKeyboardButton("📊 Global Stats", callback_data="admin_globalstats"),
                InlineKeyboardButton("💎 Quota Stats", callback_data="admin_quotastats")
            ],
            [
                InlineKeyboardButton("👥 Users", callback_data="admin_usermenu"),
                InlineKeyboardButton("🏆 Top Users", callback_data="admin_topusers")
            ],
            [
                InlineKeyboardButton("⚙️ Tiers", callback_data="admin_tiermenu"),
                InlineKeyboardButton("🖥️ System", callback_data="admin_systemmenu")
            ],
            [
                InlineKeyboardButton("🧹 Cleanup", callback_data="admin_cleanup_confirm"),
                InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast_prompt")
            ],
            [
                InlineKeyboardButton("⚡ Rate Limits", callback_data="admin_ratelimits"),
                InlineKeyboardButton("⚙️ Config", callback_data="admin_config")
            ]
        ]
        
        msg = "🔐 **Admin Control Panel**\n\n"
        msg += "Choose an action below:"
        
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
    
    async def admin_help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Detailed admin help"""
        if not await self.check_admin(update):
            return
        
        help_text = """
🔐 **Admin Commands Help**

**Statistics Commands:**
• `/adminstats` - Show global statistics including total users, messages, images generated
• `/activeusers [days]` - Count users active in last N days (default: 7)
• `/topusers` - Show users with most activity

**User Management:**
• `/listusers [limit]` - List all users (default limit: 20)
• `/userinfo <user_id>` - Get detailed info about a user
• `/banuser <user_id>` - Ban user from using the bot
• `/unbanuser <user_id>` - Unban a user
• `/bannedusers` - List all banned users

**System Commands:**
• `/systemstatus` - Show server status, queue sizes, active requests
• `/ratelimits` - Display current rate limit settings
• `/adjustlimit <type> <value>` - Adjust rate limits (text/image)
• `/cleanup [days]` - Remove data older than N days (default: 30)
• `/broadcast <message>` - Send announcement to all active users

**Configuration:**
• `/getconfig` - View current configuration settings
• `/enabledb` - Enable database features
• `/disabledb` - Disable database features

**Examples:**
`/activeusers 7` - Active users in last week
`/userinfo 123456789` - Info about user 123456789
`/banuser 123456789` - Ban user 123456789
`/adjustlimit text 30` - Allow 30 texts/minute
`/cleanup 60` - Remove data older than 60 days
`/broadcast Hello everyone!` - Broadcast message
        """
        await update.message.reply_text(help_text)
    
    # ==================== STATISTICS ====================
    
    async def admin_stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show global statistics"""
        if not await self.check_admin(update):
            return
        
        stats_msg = "📊 **Global Bot Statistics**\n\n"
        
        # Database stats
        if self.db:
            db_stats = self.db.get_global_statistics()
            stats_msg += f"👥 Total Users: {db_stats['total_users']}\n"
            stats_msg += f"✅ Active Users: {db_stats['active_users']}\n"
            stats_msg += f"💬 Total Messages: {db_stats['total_messages']}\n"
            stats_msg += f"🎨 Images Generated: {db_stats['total_images_generated']}\n"
            stats_msg += f"🖼️ Images Transformed: {db_stats['total_images_transformed']}\n\n"
            
            # Active users breakdown
            active_1d = self.db.get_active_users_last_days(1)
            active_7d = self.db.get_active_users_last_days(7)
            active_30d = self.db.get_active_users_last_days(30)
            
            stats_msg += "**Active Users:**\n"
            stats_msg += f"📅 Last 24 hours: {active_1d}\n"
            stats_msg += f"📅 Last 7 days: {active_7d}\n"
            stats_msg += f"📅 Last 30 days: {active_30d}\n\n"
        else:
            stats_msg += "⚠️ Database not available\n\n"
        
        # Load manager stats
        if self.load_manager:
            load_stats = self.load_manager.get_global_stats()
            stats_msg += "**Request Statistics:**\n"
            stats_msg += f"📝 Total Text Requests: {load_stats['total_text_requests']}\n"
            stats_msg += f"🎨 Total Image Requests: {load_stats['total_image_requests']}\n"
            stats_msg += f"⚠️ Rate Limited: {load_stats['total_rate_limited']}\n"
            stats_msg += f"🚫 Queue Full: {load_stats['total_queue_full']}\n\n"
            
            stats_msg += "**Current Status:**\n"
            stats_msg += f"⚡ Active Text: {load_stats['active_text_requests']}/{load_stats['max_text_concurrent']}\n"
            stats_msg += f"⚡ Active Image: {load_stats['active_image_requests']}/{load_stats['max_image_concurrent']}\n"
            stats_msg += f"📋 Text Queue: {load_stats['text_queue']}\n"
            stats_msg += f"📋 Image Queue: {load_stats['image_queue']}\n"
        
        await update.message.reply_text(stats_msg)
    
    async def active_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show active users count"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        days = 7
        if context.args and context.args[0].isdigit():
            days = int(context.args[0])
        
        count = self.db.get_active_users_last_days(days)
        total = self.db.get_user_count(active_only=False)
        
        msg = f"📊 **Active Users Report**\n\n"
        msg += f"Active in last {days} days: **{count}**\n"
        msg += f"Total users: {total}\n"
        msg += f"Activity rate: {(count/total*100):.1f}%"
        
        await update.message.reply_text(msg)
    
    async def top_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show most active users"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        # Get all users and sort by activity
        users = self.db.get_all_users(active_only=True)
        
        # Sort by total messages
        sorted_users = sorted(
            users,
            key=lambda u: u.get('statistics', {}).get('total_messages', 0),
            reverse=True
        )[:10]
        
        msg = "🏆 **Top 10 Most Active Users**\n\n"
        
        for i, user in enumerate(sorted_users, 1):
            username = user.get('username', 'Unknown')
            stats = user.get('statistics', {})
            msg += f"{i}. @{username}\n"
            msg += f"   💬 {stats.get('total_messages', 0)} messages\n"
            msg += f"   🎨 {stats.get('total_images_generated', 0)} images\n\n"
        
        await update.message.reply_text(msg)
    
    # ==================== USER MANAGEMENT ====================
    
    async def list_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """List all users"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        limit = 20
        if context.args and context.args[0].isdigit():
            limit = int(context.args[0])
        
        users = self.db.get_all_users(active_only=False)
        total = len(users)
        
        msg = f"👥 **User List** (showing {min(limit, total)}/{total})\n\n"
        
        for user in users[:limit]:
            user_id = user['user_id']
            username = user.get('username', 'N/A')
            status = "🚫 Banned" if user.get('is_banned') else "✅ Active"
            last_active = user.get('last_active', datetime.min)
            
            if isinstance(last_active, datetime):
                days_ago = (datetime.utcnow() - last_active).days
                last_active_str = f"{days_ago}d ago"
            else:
                last_active_str = "Never"
            
            msg += f"ID: `{user_id}` | @{username}\n"
            msg += f"Status: {status} | Last: {last_active_str}\n\n"
        
        if total > limit:
            msg += f"\n_Use `/listusers {limit+20}` to see more_"
        
        await update.message.reply_text(msg)
    
    async def user_info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Get detailed user info"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("Usage: /userinfo <user_id>")
            return
        
        user_id = int(context.args[0])
        user = self.db.get_user(user_id)
        
        if not user:
            await update.message.reply_text(f"❌ User {user_id} not found")
            return
        
        # Build detailed info
        msg = f"👤 **User Information**\n\n"
        msg += f"**Profile:**\n"
        msg += f"ID: `{user['user_id']}`\n"
        msg += f"Username: @{user.get('username', 'N/A')}\n"
        msg += f"Name: {user.get('first_name', '')} {user.get('last_name', '')}\n"
        msg += f"Status: {'🚫 Banned' if user.get('is_banned') else '✅ Active'}\n\n"
        
        msg += f"**Activity:**\n"
        created = user.get('created_at')
        if isinstance(created, datetime):
            msg += f"Joined: {created.strftime('%Y-%m-%d')}\n"
        last_active = user.get('last_active')
        if isinstance(last_active, datetime):
            msg += f"Last Active: {last_active.strftime('%Y-%m-%d %H:%M')}\n"
        
        stats = user.get('statistics', {})
        msg += f"\n**Statistics:**\n"
        msg += f"💬 Messages: {stats.get('total_messages', 0)}\n"
        msg += f"🎨 Images Generated: {stats.get('total_images_generated', 0)}\n"
        msg += f"🖼️ Images Transformed: {stats.get('total_images_transformed', 0)}\n"
        msg += f"❌ Errors: {stats.get('total_errors', 0)}\n"
        
        prefs = user.get('preferences', {})
        msg += f"\n**Preferences:**\n"
        msg += f"Image Steps: {prefs.get('image_steps', 30)}\n"
        msg += f"Image Guidance: {prefs.get('image_guidance', 7.5)}\n"
        msg += f"Context Length: {prefs.get('context_length', 5)}\n"
        
        await update.message.reply_text(msg)
    
    async def ban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Ban a user"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("Usage: /banuser <user_id>")
            return
        
        user_id = int(context.args[0])
        
        # Don't allow banning admins
        if self.is_admin(user_id):
            await update.message.reply_text("❌ Cannot ban an administrator")
            return
        
        if self.db.ban_user(user_id):
            await update.message.reply_text(f"✅ User {user_id} has been banned")
            logger.warning(f"Admin {update.effective_user.id} banned user {user_id}")
        else:
            await update.message.reply_text(f"❌ Failed to ban user {user_id}")
    
    async def unban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Unban a user"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("Usage: /unbanuser <user_id>")
            return
        
        user_id = int(context.args[0])
        
        if self.db.unban_user(user_id):
            await update.message.reply_text(f"✅ User {user_id} has been unbanned")
            logger.info(f"Admin {update.effective_user.id} unbanned user {user_id}")
        else:
            await update.message.reply_text(f"❌ Failed to unban user {user_id}")
    
    async def banned_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """List banned users"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        # Get all banned users
        all_users = self.db.get_all_users(active_only=False)
        banned = [u for u in all_users if u.get('is_banned', False)]
        
        if not banned:
            await update.message.reply_text("✅ No banned users")
            return
        
        msg = f"🚫 **Banned Users** ({len(banned)})\n\n"
        
        for user in banned[:20]:
            user_id = user['user_id']
            username = user.get('username', 'N/A')
            msg += f"ID: `{user_id}` | @{username}\n"
        
        if len(banned) > 20:
            msg += f"\n_And {len(banned)-20} more..._"
        
        await update.message.reply_text(msg)
    
    # ==================== SYSTEM ====================
    
    async def system_status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show system status"""
        if not await self.check_admin(update):
            return
        
        msg = "🖥️ **System Status**\n\n"
        
        # Database status
        if self.db:
            try:
                user_count = self.db.get_user_count()
                msg += f"✅ Database: Connected\n"
                msg += f"👥 Users in DB: {user_count}\n"
            except Exception as e:
                msg += f"⚠️ Database: Error - {str(e)[:50]}\n"
        else:
            msg += "❌ Database: Disabled\n"
        
        msg += "\n"
        
        # Load manager status
        if self.load_manager:
            queue = self.load_manager.get_queue_status()
            msg += "**Queue Status:**\n"
            msg += f"📝 Text: {queue['active_text']}/{queue['max_text_concurrent']}"
            if queue['text_queue'] > 0:
                msg += f" ({queue['text_queue']} queued)"
            msg += "\n"
            msg += f"🎨 Image: {queue['active_image']}/{queue['max_image_concurrent']}"
            if queue['image_queue'] > 0:
                msg += f" ({queue['image_queue']} queued)"
            msg += "\n\n"
            
            stats = self.load_manager.get_global_stats()
            msg += "**Request Stats:**\n"
            msg += f"Total Requests: {stats['total_text_requests'] + stats['total_image_requests']}\n"
            msg += f"Rate Limited: {stats['total_rate_limited']}\n"
            msg += f"Queue Full: {stats['total_queue_full']}\n"
        
        await update.message.reply_text(msg)
    
    async def rate_limits_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show current rate limits"""
        if not await self.check_admin(update):
            return
        
        if not self.load_manager:
            await update.message.reply_text("❌ Load manager not available")
            return
        
        msg = "⚙️ **Rate Limit Settings**\n\n"
        
        for req_type, config in self.load_manager.rate_limits.items():
            msg += f"**{req_type.value.replace('_', ' ').title()}:**\n"
            msg += f"  Max Requests: {config.max_requests}\n"
            msg += f"  Time Window: {config.time_window}s\n"
            msg += f"  Cooldown: {config.cooldown}s\n\n"
        
        msg += "**Concurrency Limits:**\n"
        msg += f"  Text: {self.load_manager.max_concurrent_text}\n"
        msg += f"  Image: {self.load_manager.max_concurrent_image}\n"
        msg += f"  Queue Size: {self.load_manager.max_queue_size}\n"
        
        await update.message.reply_text(msg)
    
    async def cleanup_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Clean up old data"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        days = 30
        if context.args and context.args[0].isdigit():
            days = int(context.args[0])
        
        # Clean up old conversations
        count = self.db.cleanup_old_conversations(days)
        
        # Clean up load manager data
        if self.load_manager:
            self.load_manager.cleanup_old_data(24)
        
        msg = f"✅ **Cleanup Complete**\n\n"
        msg += f"Removed {count} conversation records older than {days} days\n"
        msg += f"Cleaned up rate limit data"
        
        await update.message.reply_text(msg)
        logger.info(f"Admin {update.effective_user.id} ran cleanup: {count} records removed")
    
    async def broadcast_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Broadcast message to all users"""
        if not await self.check_admin(update):
            return
        
        if not self.db:
            await update.message.reply_text("❌ Database not available")
            return
        
        if not context.args:
            await update.message.reply_text("Usage: /broadcast <message>")
            return
        
        message = ' '.join(context.args)
        
        # Get all active users
        users = self.db.get_all_users(active_only=True)
        
        await update.message.reply_text(
            f"📢 Broadcasting to {len(users)} users...\n"
            f"This may take a few minutes."
        )
        
        success_count = 0
        fail_count = 0
        
        broadcast_msg = f"📢 **Announcement from Bot Admin**\n\n{message}"
        
        for user in users:
            try:
                await context.bot.send_message(
                    chat_id=user['user_id'],
                    text=broadcast_msg
                )
                success_count += 1
            except Exception as e:
                fail_count += 1
                logger.warning(f"Failed to send broadcast to {user['user_id']}: {e}")
        
        result_msg = f"✅ **Broadcast Complete**\n\n"
        result_msg += f"Sent: {success_count}\n"
        result_msg += f"Failed: {fail_count}"
        
        await update.message.reply_text(result_msg)
        logger.info(f"Admin {update.effective_user.id} broadcast to {success_count} users")
    
    # ==================== CONFIGURATION ====================
    
    async def get_config_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show current configuration"""
        if not await self.check_admin(update):
            return
        
        msg = "⚙️ **Current Configuration**\n\n"
        msg += f"**Bot:**\n"
        msg += f"Token: {self.config.TELEGRAM_BOT_TOKEN[:10]}...\n\n"
        
        msg += f"**AI:**\n"
        msg += f"Backend: {self.config.AI_BACKEND}\n"
        msg += f"Text Model: {self.config.TEXT_MODEL}\n"
        msg += f"Image Model: {self.config.IMAGE_MODEL}\n"
        msg += f"Device: {self.config.DEVICE}\n\n"
        
        msg += f"**Database:**\n"
        msg += f"Enabled: {self.config.ENABLE_DATABASE}\n"
        msg += f"URI: {self.config.MONGODB_URI[:30]}...\n"
        msg += f"Database: {self.config.MONGODB_DATABASE}\n\n"
        
        msg += f"**Admin:**\n"
        msg += f"Admin Count: {len(self.admin_ids)}\n"
        msg += f"Your ID: `{update.effective_user.id}`\n"
        
        await update.message.reply_text(msg)
    
    # ==================== TIER MANAGEMENT ====================
    
    async def set_tier_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Set user's tier"""
        if not await self.check_admin(update):
            return
        
        if not self.quota:
            await update.message.reply_text("❌ Quota manager not available")
            return
        
        if len(context.args) < 3:
            await update.message.reply_text(
                "Usage: /settier <user_id> <tier> <days>\n"
                "Example: /settier 123456789 standard 30\n"
                "Tiers: free, standard, premium"
            )
            return
        
        try:
            user_id = int(context.args[0])
            tier_str = context.args[1].lower()
            days = int(context.args[2])
            
            # Import UserTier
            from src.managers.quota_manager import UserTier
            
            tier_map = {
                'free': UserTier.FREE,
                'standard': UserTier.STANDARD,
                'premium': UserTier.PREMIUM
            }
            
            if tier_str not in tier_map:
                await update.message.reply_text("❌ Invalid tier. Choose: free, standard, or premium")
                return
            
            tier = tier_map[tier_str]
            
            if self.quota.set_user_tier(user_id, tier, days):
                await update.message.reply_text(
                    f"✅ Set user {user_id} to {tier.value} tier for {days} days"
                )
                logger.info(f"Admin {update.effective_user.id} set user {user_id} to {tier.value}")
            else:
                await update.message.reply_text("❌ Failed to set tier")
                
        except ValueError:
            await update.message.reply_text("❌ Invalid user_id or days (must be numbers)")
    
    async def list_tiers_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """List all tier information"""
        if not await self.check_admin(update):
            return
        
        if not self.quota:
            await update.message.reply_text("❌ Quota manager not available")
            return
        
        msg = self.quota.get_all_tiers_info()
        await update.message.reply_text(msg)
    
    async def quota_stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show global quota statistics"""
        if not await self.check_admin(update):
            return
        
        if not self.quota:
            await update.message.reply_text("❌ Quota manager not available")
            return
        
        stats = self.quota.get_quota_statistics()
        
        msg = "📊 **Quota Statistics**\n\n"
        msg += f"**Total Users:** {stats['total_users']}\n"
        msg += f"  ├─ Free: {stats['free_users']}\n"
        msg += f"  ├─ Standard: {stats['standard_users']}\n"
        msg += f"  └─ Premium: {stats['premium_users']}\n\n"
        
        msg += f"**Today's Usage:**\n"
        msg += f"  🎨 Images Generated: {stats['total_images_today']}\n"
        msg += f"  💬 Tokens Used: {stats['total_tokens_today']:,}\n\n"
        
        # Calculate revenue
        revenue = (stats['standard_users'] * 9.99) + (stats['premium_users'] * 29.99)
        msg += f"**Estimated Monthly Revenue:** ${revenue:.2f}\n"
        
        await update.message.reply_text(msg)
    
    async def reset_quota_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Reset user's daily quota"""
        if not await self.check_admin(update):
            return
        
        if not self.quota:
            await update.message.reply_text("❌ Quota manager not available")
            return
        
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("Usage: /resetquota <user_id>")
            return
        
        user_id = int(context.args[0])
        
        if self.quota.reset_user_quotas(user_id):
            await update.message.reply_text(f"✅ Reset quota for user {user_id}")
            logger.info(f"Admin {update.effective_user.id} reset quota for user {user_id}")
        else:
            await update.message.reply_text(f"❌ Failed to reset quota for user {user_id}")
    
    # ==================== CALLBACK HANDLERS ====================
    
    async def handle_admin_callback(self, query, data: str):
        """Handle admin button clicks"""
        user_id = query.from_user.id
        
        if not self.is_admin(user_id):
            await query.answer("❌ Admin only", show_alert=True)
            return
        
        try:
            # Statistics menus
            if data == "admin_globalstats":
                if self.db:
                    db_stats = self.db.get_global_statistics()
                    msg = "📊 **Global Statistics**\n\n"
                    msg += f"👥 Total Users: {db_stats['total_users']}\n"
                    msg += f"✅ Active: {db_stats['active_users']}\n"
                    msg += f"💬 Messages: {db_stats['total_messages']}\n"
                    msg += f"🎨 Images: {db_stats['total_images_generated']}"
                    
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_menu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Database not available", show_alert=True)
            
            elif data == "admin_quotastats":
                if self.quota:
                    stats = self.quota.get_quota_statistics()
                    msg = "💎 **Quota Statistics**\n\n"
                    msg += f"Total: {stats['total_users']}\n"
                    msg += f"├─ Free: {stats['free_users']}\n"
                    msg += f"├─ Standard: {stats['standard_users']}\n"
                    msg += f"└─ Premium: {stats['premium_users']}\n\n"
                    msg += f"📊 Today's Usage:\n"
                    msg += f"Images: {stats['total_images_today']}\n"
                    msg += f"Tokens: {stats['total_tokens_today']:,}\n\n"
                    revenue = (stats['standard_users'] * 9.99) + (stats['premium_users'] * 29.99)
                    msg += f"💰 Est. Revenue: ${revenue:.2f}/mo"
                    
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_menu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Quota manager not available", show_alert=True)
            
            elif data == "admin_usermenu":
                keyboard = [
                    [
                        InlineKeyboardButton("📋 List Users", callback_data="admin_listusers"),
                        InlineKeyboardButton("🔍 Search User", callback_data="admin_searchuser")
                    ],
                    [
                        InlineKeyboardButton("🚫 Banned Users", callback_data="admin_bannedlist"),
                        InlineKeyboardButton("📊 Active Users", callback_data="admin_activecount")
                    ],
                    [
                        InlineKeyboardButton("« Back", callback_data="admin_menu")
                    ]
                ]
                await query.edit_message_text(
                    "👥 **User Management**\n\nChoose action:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            
            elif data == "admin_tiermenu":
                keyboard = [
                    [
                        InlineKeyboardButton("📋 List Tiers", callback_data="admin_listtiers"),
                        InlineKeyboardButton("💎 Set Tier", callback_data="admin_settier_prompt")
                    ],
                    [
                        InlineKeyboardButton("🔄 Reset Quota", callback_data="admin_resetquota_prompt"),
                        InlineKeyboardButton("📊 Stats", callback_data="admin_quotastats")
                    ],
                    [
                        InlineKeyboardButton("« Back", callback_data="admin_menu")
                    ]
                ]
                await query.edit_message_text(
                    "⚙️ **Tier Management**\n\nChoose action:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            
            elif data == "admin_systemmenu":
                keyboard = [
                    [
                        InlineKeyboardButton("🖥️ System Status", callback_data="admin_systemstatus"),
                        InlineKeyboardButton("⚙️ Rate Limits", callback_data="admin_ratelimits")
                    ],
                    [
                        InlineKeyboardButton("📊 Global Stats", callback_data="admin_globalstats"),
                        InlineKeyboardButton("⚙️ Config", callback_data="admin_config")
                    ],
                    [
                        InlineKeyboardButton("« Back", callback_data="admin_menu")
                    ]
                ]
                await query.edit_message_text(
                    "🖥️ **System Management**\n\nChoose action:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            
            elif data == "admin_topusers":
                if self.db:
                    users = self.db.get_all_users(active_only=True)
                    sorted_users = sorted(
                        users,
                        key=lambda u: u.get('statistics', {}).get('total_messages', 0),
                        reverse=True
                    )[:5]
                    
                    msg = "🏆 **Top 5 Users**\n\n"
                    for i, user in enumerate(sorted_users, 1):
                        username = user.get('username', 'Unknown')
                        stats = user.get('statistics', {})
                        msg += f"{i}. @{username}\n"
                        msg += f"   💬 {stats.get('total_messages', 0)} msgs\n\n"
                    
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_menu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Database not available", show_alert=True)
            
            elif data == "admin_systemstatus":
                msg = "🖥️ **System Status**\n\n"
                
                if self.db:
                    user_count = self.db.get_user_count()
                    msg += f"✅ Database: Connected\n"
                    msg += f"👥 Users: {user_count}\n\n"
                else:
                    msg += "❌ Database: Disabled\n\n"
                
                if self.load_manager:
                    queue = self.load_manager.get_queue_status()
                    msg += f"📝 Text: {queue['active_text']}/{queue['max_text_concurrent']}\n"
                    msg += f"🎨 Image: {queue['active_image']}/{queue['max_image_concurrent']}"
                
                keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_systemmenu")]]
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
            
            elif data == "admin_ratelimits":
                msg = "⚙️ **Rate Limits**\n\n"
                if self.load_manager:
                    for req_type, config in self.load_manager.rate_limits.items():
                        msg += f"**{req_type.value.replace('_', ' ').title()}:**\n"
                        msg += f"  Max: {config.max_requests}/{config.time_window}s\n\n"
                
                keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_systemmenu")]]
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
            
            elif data == "admin_config":
                msg = "⚙️ **Configuration**\n\n"
                msg += f"AI Backend: {self.config.AI_BACKEND}\n"
                msg += f"Text Model: {self.config.TEXT_MODEL}\n"
                msg += f"Image Model: {self.config.IMAGE_MODEL}\n"
                msg += f"Device: {self.config.DEVICE}\n"
                msg += f"Database: {'Enabled' if self.config.ENABLE_DATABASE else 'Disabled'}"
                
                keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_systemmenu")]]
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
            
            elif data == "admin_listtiers":
                msg = self.quota.get_all_tiers_info() if self.quota else "Not available"
                keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_tiermenu")]]
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
            
            elif data == "admin_cleanup_confirm":
                keyboard = [
                    [
                        InlineKeyboardButton("✅ Cleanup 30 days", callback_data="admin_cleanup_30"),
                        InlineKeyboardButton("✅ Cleanup 60 days", callback_data="admin_cleanup_60")
                    ],
                    [
                        InlineKeyboardButton("❌ Cancel", callback_data="admin_menu")
                    ]
                ]
                await query.edit_message_text(
                    "🧹 **Cleanup Old Data**\n\nRemove conversations older than:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            
            elif data.startswith("admin_cleanup_"):
                days = int(data.replace("admin_cleanup_", ""))
                if self.db:
                    count = self.db.cleanup_old_conversations(days)
                    if self.load_manager:
                        self.load_manager.cleanup_old_data(24)
                    
                    msg = f"✅ **Cleanup Complete**\n\n"
                    msg += f"Removed {count} records older than {days} days"
                    logger.info(f"Admin {user_id} ran cleanup: {count} records")
                else:
                    msg = "❌ Database not available"
                
                keyboard = [[InlineKeyboardButton("« Back to Menu", callback_data="admin_menu")]]
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
            
            elif data == "admin_listusers":
                if self.db:
                    users = self.db.get_all_users(active_only=False)[:10]
                    msg = f"👥 **Users** (showing {len(users)})\n\n"
                    for user in users:
                        username = user.get('username', 'N/A')
                        status = "✅" if not user.get('is_banned') else "🚫"
                        msg += f"{status} @{username}\n"
                    
                    msg += f"\nTotal: {self.db.get_user_count(active_only=False)}"
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_usermenu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Database not available", show_alert=True)
            
            elif data == "admin_bannedlist":
                if self.db:
                    all_users = self.db.get_all_users(active_only=False)
                    banned = [u for u in all_users if u.get('is_banned', False)]
                    
                    if not banned:
                        msg = "✅ No banned users"
                    else:
                        msg = f"🚫 **Banned Users** ({len(banned)})\n\n"
                        for user in banned[:10]:
                            username = user.get('username', 'N/A')
                            msg += f"@{username}\n"
                    
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_usermenu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Database not available", show_alert=True)
            
            elif data == "admin_activecount":
                if self.db:
                    active_1d = self.db.get_active_users_last_days(1)
                    active_7d = self.db.get_active_users_last_days(7)
                    active_30d = self.db.get_active_users_last_days(30)
                    
                    msg = "📊 **Active Users**\n\n"
                    msg += f"📅 Last 24h: {active_1d}\n"
                    msg += f"📅 Last 7d: {active_7d}\n"
                    msg += f"📅 Last 30d: {active_30d}"
                    
                    keyboard = [[InlineKeyboardButton("« Back", callback_data="admin_usermenu")]]
                    await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await query.answer("Database not available", show_alert=True)
            
            elif data == "admin_menu":
                keyboard = [
                    [
                        InlineKeyboardButton("📊 Stats", callback_data="admin_globalstats"),
                        InlineKeyboardButton("💎 Quota", callback_data="admin_quotastats")
                    ],
                    [
                        InlineKeyboardButton("👥 Users", callback_data="admin_usermenu"),
                        InlineKeyboardButton("🏆 Top", callback_data="admin_topusers")
                    ],
                    [
                        InlineKeyboardButton("⚙️ Tiers", callback_data="admin_tiermenu"),
                        InlineKeyboardButton("🖥️ System", callback_data="admin_systemmenu")
                    ],
                    [
                        InlineKeyboardButton("🧹 Cleanup", callback_data="admin_cleanup_confirm"),
                        InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast_prompt")
                    ]
                ]
                await query.edit_message_text(
                    "🔐 **Admin Control Panel**\n\nChoose action:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            
            # Tier management prompts (still need text input)
            elif data == "admin_settier_prompt":
                await query.edit_message_text(
                    "⚙️ **Set User Tier**\n\n"
                    "Use command: `/settier <user_id> <tier> <days>`\n"
                    "Example: `/settier 123456789 premium 30`\n\n"
                    "Tiers: free, standard, premium",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("« Back", callback_data="admin_tiermenu")
                    ]])
                )
            
            elif data == "admin_resetquota_prompt":
                await query.edit_message_text(
                    "🔄 **Reset User Quota**\n\n"
                    "Use command: `/resetquota <user_id>`\n"
                    "Example: `/resetquota 123456789`",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("« Back", callback_data="admin_tiermenu")
                    ]])
                )
            
            elif data == "admin_broadcast_prompt":
                await query.edit_message_text(
                    "📢 **Broadcast Message**\n\n"
                    "Use command: `/broadcast <message>`\n"
                    "Example: `/broadcast New features added!`",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("« Back", callback_data="admin_menu")
                    ]])
                )
            
            else:
                await query.answer("Not implemented yet", show_alert=True)
        
        except Exception as e:
            logger.error(f"Error in admin callback: {e}")
            await query.answer(f"Error: {str(e)}", show_alert=True)

