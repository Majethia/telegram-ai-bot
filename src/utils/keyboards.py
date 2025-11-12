"""
Keyboard layouts and inline buttons for better UX
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton


class Keyboards:
    """Pre-defined keyboard layouts for the bot"""
    
    @staticmethod
    def main_menu():
        """Main menu with quick actions"""
        keyboard = [
            [
                InlineKeyboardButton("💬 Chat", callback_data="action_chat"),
                InlineKeyboardButton("🎨 Generate Image", callback_data="action_generate")
            ],
            [
                InlineKeyboardButton("📊 My Quota", callback_data="action_quota"),
                InlineKeyboardButton("💎 My Plan", callback_data="action_myplan")
            ],
            [
                InlineKeyboardButton("🖼️ Image Tools", callback_data="action_imagetools"),
                InlineKeyboardButton("⚙️ Preferences", callback_data="action_preferences")
            ],
            [
                InlineKeyboardButton("📈 My Stats", callback_data="action_stats"),
                InlineKeyboardButton("❓ Help", callback_data="action_help")
            ],
            [
                InlineKeyboardButton("🆙 Upgrade", callback_data="action_upgrade")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def image_tools_menu():
        """Image editing tools menu"""
        keyboard = [
            [
                InlineKeyboardButton("⬆️ Upscale Image", callback_data="tool_upscale_info"),
                InlineKeyboardButton("🖼️ Remove Background", callback_data="tool_removebg_info")
            ],
            [
                InlineKeyboardButton("🎨 Transform Style", callback_data="tool_transform_info")
            ],
            [
                InlineKeyboardButton("« Back to Menu", callback_data="action_menu")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def upgrade_tiers():
        """Tier selection buttons"""
        keyboard = [
            [
                InlineKeyboardButton("🆓 Free Tier (Current)", callback_data="tier_info_free")
            ],
            [
                InlineKeyboardButton("💼 Standard - $9.99/mo", callback_data="tier_select_standard")
            ],
            [
                InlineKeyboardButton("👑 Premium - $29.99/mo", callback_data="tier_select_premium")
            ],
            [
                InlineKeyboardButton("« Back to Menu", callback_data="action_menu")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def payment_confirm(tier: str, price: float):
        """Payment confirmation buttons"""
        keyboard = [
            [
                InlineKeyboardButton(f"✅ Pay ${price}", callback_data=f"payment_confirm_{tier}")
            ],
            [
                InlineKeyboardButton("❌ Cancel", callback_data="action_upgrade")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def preferences_menu():
        """Preferences adjustment buttons"""
        keyboard = [
            [
                InlineKeyboardButton("🖼️ Image Quality", callback_data="pref_image_quality"),
                InlineKeyboardButton("💬 Context Length", callback_data="pref_context")
            ],
            [
                InlineKeyboardButton("🚫 Negative Prompt", callback_data="pref_negative"),
                InlineKeyboardButton("🔔 Notifications", callback_data="pref_notifications")
            ],
            [
                InlineKeyboardButton("« Back to Menu", callback_data="action_menu")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def image_quality_options():
        """Image quality preset buttons"""
        keyboard = [
            [
                InlineKeyboardButton("⚡ Fast (20 steps)", callback_data="quality_fast"),
                InlineKeyboardButton("⚖️ Balanced (30 steps)", callback_data="quality_balanced")
            ],
            [
                InlineKeyboardButton("✨ High (50 steps)", callback_data="quality_high"),
                InlineKeyboardButton("🎨 Ultra (80 steps)", callback_data="quality_ultra")
            ],
            [
                InlineKeyboardButton("« Back", callback_data="action_preferences")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def context_length_options():
        """Context length buttons"""
        keyboard = [
            [
                InlineKeyboardButton("3 messages", callback_data="context_3"),
                InlineKeyboardButton("5 messages", callback_data="context_5"),
                InlineKeyboardButton("10 messages", callback_data="context_10")
            ],
            [
                InlineKeyboardButton("15 messages", callback_data="context_15"),
                InlineKeyboardButton("20 messages", callback_data="context_20")
            ],
            [
                InlineKeyboardButton("« Back", callback_data="action_preferences")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def notifications_toggle(current_state: bool):
        """Notification toggle buttons"""
        keyboard = [
            [
                InlineKeyboardButton(
                    "🔔 On" if not current_state else "✅ On",
                    callback_data="notifications_on"
                ),
                InlineKeyboardButton(
                    "🔕 Off" if current_state else "✅ Off",
                    callback_data="notifications_off"
                )
            ],
            [
                InlineKeyboardButton("« Back", callback_data="action_preferences")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def admin_menu():
        """Admin control panel"""
        keyboard = [
            [
                InlineKeyboardButton("📊 Global Stats", callback_data="admin_stats"),
                InlineKeyboardButton("💎 Quota Stats", callback_data="admin_quota")
            ],
            [
                InlineKeyboardButton("👥 List Users", callback_data="admin_users"),
                InlineKeyboardButton("🏆 Top Users", callback_data="admin_top")
            ],
            [
                InlineKeyboardButton("🖥️ System Status", callback_data="admin_system"),
                InlineKeyboardButton("⚙️ Rate Limits", callback_data="admin_limits")
            ],
            [
                InlineKeyboardButton("🧹 Cleanup", callback_data="admin_cleanup"),
                InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def quick_actions():
        """Quick action buttons for main chat"""
        keyboard = [
            [
                KeyboardButton("💬 Chat"),
                KeyboardButton("🎨 Generate")
            ],
            [
                KeyboardButton("📊 Quota"),
                KeyboardButton("💎 My Plan")
            ],
            [
                KeyboardButton("⚙️ Settings"),
                KeyboardButton("📋 Menu")
            ]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    @staticmethod
    def confirm_action(action: str, action_text: str):
        """Generic confirmation buttons"""
        keyboard = [
            [
                InlineKeyboardButton(f"✅ {action_text}", callback_data=f"confirm_{action}"),
                InlineKeyboardButton("❌ Cancel", callback_data="cancel")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def back_button(callback_data: str = "action_menu"):
        """Simple back button"""
        keyboard = [[InlineKeyboardButton("« Back", callback_data=callback_data)]]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def tier_comparison():
        """Side-by-side tier comparison"""
        keyboard = [
            [
                InlineKeyboardButton("🆓 Free", callback_data="tier_info_free"),
                InlineKeyboardButton("💼 Standard", callback_data="tier_info_standard"),
                InlineKeyboardButton("👑 Premium", callback_data="tier_info_premium")
            ],
            [
                InlineKeyboardButton("💳 Upgrade Now", callback_data="action_upgrade")
            ],
            [
                InlineKeyboardButton("« Back to Menu", callback_data="action_menu")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)

