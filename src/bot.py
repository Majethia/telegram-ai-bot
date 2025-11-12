import logging
import asyncio
from io import BytesIO
from PIL import Image
from telegram import Update, BotCommand, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from src.config import Config
from src.handlers.ai_handler import AIHandler
from src.handlers.image_handler import ImageHandler
from src.handlers.admin_handler import AdminHandler
from src.handlers.document_handler import DocumentHandler
from src.handlers.voice_handler import VoiceHandler
from src.handlers.image_effects_handler import ImageEffectsHandler
from src.managers.load_manager import LoadManager, RateLimitError, QueueFullError, RequestType
from src.managers.db_handler import DatabaseHandler
from src.managers.quota_manager import QuotaManager, QuotaError, CooldownError, UserTier
from src.managers.priority_queue_manager import PriorityQueueManager
from src.utils.gpu_detector import GPUDetector
from src.utils.telegram_logger import setup_telegram_logging
from src.utils.keyboards import Keyboards

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Will be set up after config is loaded
telegram_log_handler = None

class TelegramAIBot:
    """Main Telegram bot class"""
    
    def __init__(self):
        self.config = Config()
        self.config.validate()
        
        # Set up Telegram logging if enabled
        if self.config.ENABLE_TELEGRAM_LOGGING and self.config.LOG_CHANNEL_ID:
            global telegram_log_handler
            telegram_log_handler = setup_telegram_logging(
                self.config.TELEGRAM_BOT_TOKEN,
                self.config.LOG_CHANNEL_ID,
                self.config.LOG_LEVEL
            )
            logger.info("Telegram channel logging enabled")
        
        self.ai_handler = None
        self.image_handler = None
        self.image_effects = None
        self.document_handler = None
        self.voice_handler = None
        self.app = None
        self.db = None
        self.admin = None
        
        # Initialize database if enabled
        if self.config.ENABLE_DATABASE:
            try:
                self.db = DatabaseHandler()
                logger.info("Database initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize database: {e}")
                logger.warning("Bot will run without database features")
                self.db = None
        
        # Initialize load manager
        self.load_manager = LoadManager(
            max_concurrent_text=5,      # Max 5 concurrent text requests
            max_concurrent_image=2,     # Max 2 concurrent image requests (GPU intensive)
            max_queue_size=10,          # Max 10 requests in queue
            enable_rate_limiting=True   # Enable per-user rate limiting
        )
        
        # Initialize quota manager
        self.quota = QuotaManager(db_handler=self.db)
        logger.info("Quota manager initialized")
        
        # Auto-detect GPU or use manual configuration
        gpu_detector = GPUDetector()
        gpu_info = gpu_detector.get_gpu_info()
        
        logger.info(f"GPU Detection: {gpu_info['device']}")
        if gpu_info['available']:
            logger.info(f"VRAM: {gpu_info['vram_total_gb']}GB total, {gpu_info['vram_available_gb']}GB available")
            logger.info(f"Recommendation: {gpu_info['recommendation']}")
        
        # Determine slots - use env vars if set, otherwise auto-detect
        if self.config.TOTAL_GPU_SLOTS > 0:
            # Manual configuration from .env
            total_slots = self.config.TOTAL_GPU_SLOTS
            priority_slots = self.config.PRIORITY_GPU_SLOTS
            logger.info("Using manual GPU configuration from .env")
        else:
            # Auto-detect based on GPU
            model_type = gpu_detector.get_model_type_from_name(self.config.IMAGE_MODEL)
            capacity = gpu_detector.calculate_optimal_slots(model_type)
            total_slots = capacity['total_slots']
            priority_slots = capacity['priority_slots']
            logger.info(f"Auto-detected GPU capacity: {capacity['reason']}")
        
        # Initialize priority queue manager
        self.priority_queue = PriorityQueueManager(
            total_slots=total_slots,
            priority_slots=priority_slots,
            quota_manager=self.quota
        )
        logger.info(
            f"Priority queue initialized: "
            f"{total_slots} total ({priority_slots} priority, {total_slots - priority_slots} shared)"
        )
        
        # Initialize admin handler
        self.admin = AdminHandler(
            db_handler=self.db,
            load_manager=self.load_manager,
            quota_manager=self.quota
        )
        if self.admin.admin_ids:
            logger.info(f"Admin features enabled for {len(self.admin.admin_ids)} admin(s)")
        
        # User states for conversation context (fallback if no DB)
        self.user_contexts = {}
    
    async def initialize_models(self):
        """Initialize AI and Image models"""
        logger.info("Initializing AI models...")
        
        try:
            # Initialize AI handler
            self.ai_handler = AIHandler()
            logger.info("AI Handler initialized")
            
            # Initialize Image handler
            self.image_handler = ImageHandler()
            logger.info("Image Handler initialized")
            
            # Initialize Image Effects handler
            self.image_effects = ImageEffectsHandler()
            logger.info("Image Effects Handler initialized")
            
            # Initialize Document handler
            self.document_handler = DocumentHandler()
            logger.info("Document Handler initialized")
            
            # Initialize Voice handler if enabled
            if self.config.ENABLE_VOICE:
                self.voice_handler = VoiceHandler()
                logger.info("Voice Handler initialized")
            else:
                logger.info("Voice support disabled")
            
        except Exception as e:
            logger.error(f"Error initializing models: {e}")
            raise
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user_id = update.effective_user.id
        username = update.effective_user.username
        first_name = update.effective_user.first_name
        last_name = update.effective_user.last_name
        
        # Register user in database
        if self.db:
            self.db.get_or_create_user(user_id, username, first_name, last_name)
        
        welcome_message = """
👋 Welcome to AI Bot!

I can help you with:
🤖 AI-powered conversations
🎨 Generate images from text descriptions
🖼️ Transform images based on your prompts

**Commands:**
/start - Show this welcome message
/help - Get help on how to use the bot
/chat [message] - Chat with AI
/generate [prompt] - Generate an image from text
/status - Check your usage and queue status
/quota - Check your quota status
/preferences - View and update your preferences
/mystats - View your usage statistics
/clear - Clear conversation context

**How to use:**
1. For text chat: Just send me a message or use /chat
2. For voice chat: Send a voice message
3. For image generation: Use /generate followed by your description
4. For image transformation: Send an image with a caption
5. For image upscaling: Send image with caption "upscale" or "upscale 4x"
6. For background removal: Send image with caption "remove background"
7. For document analysis: Send a PDF, TXT, or DOCX file with your question

Let's get started! 🚀
        """
        await update.message.reply_text(
            welcome_message,
            reply_markup=Keyboards.main_menu()
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_message = """
📚 **Help & Examples**

**Text Chat:**
- Just send a message: "Tell me a joke"
- Or use: /chat What's the weather like?

**Image Generation:**
- /generate a beautiful sunset over mountains
- /generate cyberpunk city at night with neon lights
- /generate cute cat wearing a space helmet

**Image Transformation:**
- Send an image with caption: "make it look like a painting"
- Send an image with caption: "convert to black and white"
- Send an image with caption: "add a sunset background"

**Usage Limits:**
- Text: 20 messages per minute
- Images: 5 generations per 5 minutes
- Transformations: 10 per 5 minutes
- Max 2 concurrent image requests

**Other Commands:**
- /status - Check your usage and queue status
- /clear - Clear conversation context

**Tips:**
- Be specific in your descriptions for better results
- Image generation may take 30-60 seconds
- If server is busy, requests are queued
        """
        await update.message.reply_text(help_message)
    
    async def clear_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Clear user conversation context"""
        user_id = update.effective_user.id
        
        # Clear in-memory context
        if user_id in self.user_contexts:
            del self.user_contexts[user_id]
        
        # Clear database conversation history
        if self.db:
            count = self.db.clear_conversation_history(user_id)
            await update.message.reply_text(
                f"✅ Conversation context cleared! ({count} messages removed from history)"
            )
        else:
            await update.message.reply_text("✅ Conversation context cleared!")
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user rate limit status and queue info"""
        user_id = update.effective_user.id
        
        # Get user stats
        user_stats = self.load_manager.get_user_stats(user_id)
        queue_status = self.load_manager.get_queue_status()
        
        status_msg = "📊 **Your Status**\n\n"
        
        # Rate limits
        status_msg += "**Rate Limits:**\n"
        for req_type, stats in user_stats.items():
            emoji = "💬" if "text" in req_type else "🎨"
            status_msg += (
                f"{emoji} {req_type.replace('_', ' ').title()}: "
                f"{stats['used']}/{stats['limit']} used "
                f"({stats['remaining']} remaining)\n"
            )
            if stats['in_cooldown']:
                status_msg += f"   ⏳ Currently in cooldown\n"
        
        # Queue status
        status_msg += f"\n**Server Status:**\n"
        status_msg += f"📝 Text Queue: {queue_status['active_text']}/{queue_status['max_text_concurrent']} active\n"
        status_msg += f"🖼️ Image Queue: {queue_status['active_image']}/{queue_status['max_image_concurrent']} active"
        
        if queue_status['image_queue'] > 0:
            status_msg += f" ({queue_status['image_queue']} waiting)"
        
        await update.message.reply_text(status_msg)
    
    async def preferences_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show and update user preferences"""
        user_id = update.effective_user.id
        
        if not self.db:
            await update.message.reply_text("Database not available. Preferences feature is disabled.")
            return
        
        # Get or create user
        self.db.get_or_create_user(
            user_id,
            update.effective_user.username,
            update.effective_user.first_name,
            update.effective_user.last_name
        )
        
        # If no arguments, show current preferences
        if not context.args:
            prefs = self.db.get_preferences(user_id)
            
            prefs_msg = "⚙️ **Your Preferences:**\n\n"
            prefs_msg += f"🖼️ Image Steps: {prefs['image_steps']}\n"
            prefs_msg += f"📊 Image Guidance: {prefs['image_guidance']}\n"
            prefs_msg += f"💬 Context Length: {prefs['context_length']} messages\n"
            prefs_msg += f"🚫 Negative Prompt: {prefs['negative_prompt'][:50]}...\n"
            prefs_msg += f"🔔 Notifications: {'On' if prefs['notifications'] else 'Off'}\n\n"
            prefs_msg += "**To update:**\n"
            prefs_msg += "\n**Quick Settings:**"
            
            await update.message.reply_text(prefs_msg, reply_markup=Keyboards.preferences_menu())
            return
        
        # Update preference
        if len(context.args) >= 2:
            key = context.args[0]
            value_str = ' '.join(context.args[1:])
            
            # Parse value based on key
            try:
                if key == "image_steps":
                    value = int(value_str)
                    if value < 10 or value > 100:
                        raise ValueError("Image steps must be between 10 and 100")
                elif key == "image_guidance":
                    value = float(value_str)
                    if value < 1 or value > 20:
                        raise ValueError("Guidance must be between 1 and 20")
                elif key == "context_length":
                    value = int(value_str)
                    if value < 1 or value > 20:
                        raise ValueError("Context length must be between 1 and 20")
                elif key == "notifications":
                    value = value_str.lower() in ['on', 'true', '1', 'yes']
                elif key == "negative_prompt":
                    value = value_str
                else:
                    await update.message.reply_text(f"❌ Unknown preference: {key}")
                    return
                
                # Update in database
                if self.db.set_preference(user_id, key, value):
                    await update.message.reply_text(f"✅ Updated {key} to: {value}")
                else:
                    await update.message.reply_text("❌ Failed to update preference")
                    
            except ValueError as e:
                await update.message.reply_text(f"❌ Invalid value: {e}")
        else:
            await update.message.reply_text("❌ Usage: /preferences [key] [value]")
    
    async def mystats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user statistics"""
        user_id = update.effective_user.id
        
        if not self.db:
            await update.message.reply_text("Database not available. Statistics feature is disabled.")
            return
        
        # Get user stats
        stats = self.db.get_statistics(user_id)
        gen_stats = self.db.get_generation_stats(user_id, days=30)
        
        stats_msg = "📊 **Your Statistics:**\n\n"
        stats_msg += f"💬 Total Messages: {stats['total_messages']}\n"
        stats_msg += f"🎨 Images Generated: {stats['total_images_generated']}\n"
        stats_msg += f"🖼️ Images Transformed: {stats['total_images_transformed']}\n"
        stats_msg += f"❌ Errors: {stats['total_errors']}\n\n"
        
        if stats.get('first_message'):
            stats_msg += f"📅 First Message: {stats['first_message'].strftime('%Y-%m-%d')}\n"
        if stats.get('last_message'):
            stats_msg += f"📅 Last Message: {stats['last_message'].strftime('%Y-%m-%d')}\n"
        
        stats_msg += "\n**Last 30 Days:**\n"
        stats_msg += f"🎨 Text-to-Image: {gen_stats['text_to_image']['total']} "
        stats_msg += f"({gen_stats['text_to_image']['successes']} successful)\n"
        stats_msg += f"🖼️ Image-to-Image: {gen_stats['image_to_image']['total']} "
        stats_msg += f"({gen_stats['image_to_image']['successes']} successful)\n"
        
        await update.message.reply_text(stats_msg)
    
    async def formats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show supported document formats"""
        msg = "📄 **Supported Document Formats**\n\n"
        msg += "I can read and analyze the following file types:\n\n"
        msg += "📕 PDF (.pdf)\n"
        msg += "📝 Text files (.txt)\n"
        msg += "📘 Word documents (.docx, .doc)\n\n"
        msg += "**How to use:**\n\n"
        msg += "1. **View document info:**\n"
        msg += "   Send file without caption\n\n"
        msg += "2. **Ask questions:**\n"
        msg += "   Send file with caption like:\n"
        msg += "   • \"Summarize this document\"\n"
        msg += "   • \"What are the main points?\"\n"
        msg += "   • \"Extract key information\"\n"
        msg += "   • \"Translate to Spanish\"\n\n"
        msg += "**Examples:**\n"
        msg += "• Contract.pdf + \"What are the payment terms?\"\n"
        msg += "• Report.docx + \"Summarize in 3 bullet points\"\n"
        msg += "• Notes.txt + \"What's the main idea?\"\n\n"
        msg += "💡 Tip: For long documents, ask specific questions for better results!"
        
        await update.message.reply_text(msg)
    
    async def handle_upscale(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle image upscaling"""
        user_id = update.effective_user.id
        
        # Check image quota (upscaling counts as image operation)
        allowed, error_msg = self.quota.check_image_quota(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Check cooldown
        allowed, error_msg = self.quota.check_cooldown(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        status_msg = await update.message.reply_text("⬆️ Upscaling image...")
        
        try:
            # Get the photo
            photo = update.message.photo[-1]
            file = await context.bot.get_file(photo.file_id)
            
            # Download image
            image_bytes = await file.download_as_bytearray()
            image = Image.open(BytesIO(image_bytes))
            
            # Determine scale from caption
            caption = update.message.caption or ""
            scale = 4 if '4x' in caption.lower() else 2
            
            # Check if safe to upscale
            safe_scale = self.image_effects.detect_scale_limit(image)
            if scale > safe_scale:
                scale = safe_scale
                await status_msg.edit_text(
                    f"⚠️ Image too large for {scale}x upscaling.\n"
                    f"Using {safe_scale}x instead..."
                )
            
            # Upscale
            def upscale():
                return self.image_effects.upscale_image(image, scale)
            
            result_bytes = await self.priority_queue.process_request(user_id, upscale)
            
            # Increment usage
            self.quota.increment_image_usage(user_id)
            
            # Save to database
            if self.db:
                self.db.save_generation(
                    user_id,
                    "upscale",
                    f"Upscale {scale}x",
                    success=True,
                    metadata={"scale": scale}
                )
            
            # Send result
            await update.message.reply_photo(
                photo=result_bytes,
                caption=f"⬆️ Upscaled {scale}x - Resolution increased!"
            )
            
            await status_msg.delete()
            
        except Exception as e:
            logger.error(f"Error upscaling image: {e}")
            if self.db:
                self.db.increment_stat(user_id, "total_errors")
            await status_msg.edit_text(f"❌ Error upscaling image: {str(e)}")
    
    async def handle_remove_bg(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle background removal"""
        user_id = update.effective_user.id
        
        # Check image quota
        allowed, error_msg = self.quota.check_image_quota(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Check cooldown
        allowed, error_msg = self.quota.check_cooldown(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        status_msg = await update.message.reply_text("🖼️ Removing background...")
        
        try:
            # Get the photo
            photo = update.message.photo[-1]
            file = await context.bot.get_file(photo.file_id)
            
            # Download image
            image_bytes = await file.download_as_bytearray()
            image = Image.open(BytesIO(image_bytes))
            
            # Remove background
            def remove_bg():
                return self.image_effects.remove_background(image)
            
            result_bytes = await self.priority_queue.process_request(user_id, remove_bg)
            
            # Increment usage
            self.quota.increment_image_usage(user_id)
            
            # Save to database
            if self.db:
                self.db.save_generation(
                    user_id,
                    "background_removal",
                    "Remove background",
                    success=True
                )
            
            # Send result
            await update.message.reply_document(
                document=result_bytes,
                filename="no_background.png",
                caption="🖼️ Background removed! (Transparent PNG)"
            )
            
            await status_msg.delete()
            
        except Exception as e:
            logger.error(f"Error removing background: {e}")
            if self.db:
                self.db.increment_stat(user_id, "total_errors")
            await status_msg.edit_text(f"❌ Error removing background: {str(e)}")
    
    async def handle_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle voice messages"""
        user_id = update.effective_user.id
        
        # Check if user is banned
        if self.db and self.db.is_banned(user_id):
            await update.message.reply_text("❌ You have been banned from using this bot.")
            return
        
        # Check if voice is enabled
        if not self.voice_handler:
            await update.message.reply_text(
                "🎤 Voice support is currently disabled.\n"
                "Please send text messages instead."
            )
            return
        
        # Send processing message
        status_msg = await update.message.reply_text("🎤 Transcribing voice message...")
        
        try:
            # Get voice message
            voice = update.message.voice
            file = await context.bot.get_file(voice.file_id)
            
            # Download voice file
            voice_bytes = await file.download_as_bytearray()
            
            # Transcribe
            result = self.voice_handler.transcribe(bytes(voice_bytes))
            
            if not result['success']:
                await status_msg.edit_text(
                    f"❌ Failed to transcribe voice message:\n{result.get('error', 'Unknown error')}"
                )
                return
            
            transcribed_text = result['text']
            
            if not transcribed_text:
                await status_msg.edit_text(
                    "❌ Could not transcribe audio. Please try again or send text."
                )
                return
            
            # Show transcription
            await status_msg.edit_text(
                f"🎤 **Transcribed:**\n_{transcribed_text}_\n\n"
                f"Processing your request..."
            )
            
            # Check token quota
            tokens_needed = self.quota.estimate_tokens(transcribed_text)
            allowed, error_msg = self.quota.check_token_quota(user_id, tokens_needed)
            if not allowed:
                await update.message.reply_text(error_msg)
                return
            
            # Process as text message
            # Get user preferences
            context_length = 5
            if self.db:
                context_length = self.db.get_preference(user_id, "context_length", 5)
            
            # Save transcribed message to database
            if self.db:
                self.db.save_message(user_id, "user", f"[Voice] {transcribed_text}")
                self.db.increment_stat(user_id, "total_messages")
                self.db.update_message_timestamp(user_id)
            
            # Get context from database if available
            if self.db:
                history = self.db.get_conversation_history(user_id, limit=context_length)
                context_messages = [msg["content"] for msg in history if msg["role"] == "user"]
                context_messages.append(transcribed_text)
            else:
                if user_id not in self.user_contexts:
                    self.user_contexts[user_id] = []
                self.user_contexts[user_id].append(transcribed_text)
                context_messages = self.user_contexts[user_id][-context_length:]
            
            prompt = "\n".join(context_messages)
            
            # Generate response
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self.ai_handler.generate_response,
                prompt
            )
            
            # Count tokens and update
            response_tokens = self.quota.estimate_tokens(response)
            total_tokens = tokens_needed + response_tokens
            self.quota.increment_token_usage(user_id, total_tokens)
            
            # Save assistant response
            if self.db:
                self.db.save_message(user_id, "assistant", response)
            else:
                self.user_contexts[user_id].append(response)
            
            # Send response
            final_msg = f"🎤 **You said:** _{transcribed_text}_\n\n**Response:**\n{response}"
            await status_msg.edit_text(final_msg)
            
        except Exception as e:
            logger.error(f"Error handling voice message: {e}")
            if self.db:
                self.db.increment_stat(user_id, "total_errors")
            await status_msg.edit_text(
                f"❌ Error processing voice message: {str(e)}"
            )
    
    async def quota_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user's quota status"""
        user_id = update.effective_user.id
        
        status = self.quota.get_quota_status(user_id)
        
        msg = "📊 **Your Quota Status**\n\n"
        msg += f"**Current Plan:** {status['tier_name']} Tier\n"
        
        if status['expires_at']:
            msg += f"Expires: {status['expires_at'].strftime('%Y-%m-%d')}\n"
        
        msg += f"\n**Today's Usage:**\n"
        msg += f"🎨 Images: {status['images_used']}/{status['images_limit']}"
        if status['images_remaining'] != "Unlimited":
            msg += f" ({status['images_remaining']} remaining)"
        msg += "\n"
        
        msg += f"💬 Tokens: {status['tokens_used']:,}/{status['tokens_limit']}"
        if status['tokens_remaining'] != "Unlimited":
            tokens_rem = status['tokens_remaining']
            msg += f" ({tokens_rem:,} remaining)" if isinstance(tokens_rem, int) else f" ({tokens_rem})"
        msg += "\n\n"
        
        msg += f"⏱️ Image Cooldown: {status['cooldown']} seconds\n"
        
        priority_text = ["Standard", "Priority", "VIP"][status['priority']]
        msg += f"⚡ Queue Priority: {priority_text}\n\n"
        
        msg += f"Resets in: {status['resets_in']}\n\n"
        msg += "Use /upgrade to see premium plans!"
        
        await update.message.reply_text(msg, reply_markup=Keyboards.main_menu())
    
    async def myplan_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user's subscription details"""
        user_id = update.effective_user.id
        
        tier = self.quota.get_user_tier(user_id)
        tier_info = self.quota.get_tier_info(tier)
        status = self.quota.get_quota_status(user_id)
        
        msg = "💎 **Your Subscription**\n\n"
        msg += f"**Plan:** {tier_info['name']}\n"
        msg += f"**Status:** Active\n"
        
        if self.db:
            user = self.db.get_user(user_id)
            subscription = user.get('subscription', {})
            
            started = subscription.get('started_at')
            if started:
                msg += f"**Started:** {started.strftime('%Y-%m-%d')}\n"
            
            expires = subscription.get('expires_at')
            if expires:
                msg += f"**Expires:** {expires.strftime('%Y-%m-%d')}\n"
            else:
                msg += f"**Expires:** Never\n"
        
        msg += f"\n**Benefits:**\n"
        
        if tier_info['daily_images'] == -1:
            msg += f"✅ Unlimited images per day\n"
        else:
            msg += f"✅ {tier_info['daily_images']} images per day\n"
        
        if tier_info['daily_tokens'] == -1:
            msg += f"✅ Unlimited tokens per day\n"
        else:
            msg += f"✅ {tier_info['daily_tokens']:,} tokens per day\n"
        
        msg += f"✅ {tier_info['image_cooldown']}s cooldown\n"
        
        priority_text = ["Standard", "Priority", "VIP"][tier_info['priority']]
        msg += f"✅ {priority_text} queue access\n\n"
        
        if tier != UserTier.PREMIUM:
            msg += "Want more? Use /upgrade to see premium plans!"
        
        await update.message.reply_text(msg)
    
    async def upgrade_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show upgrade options"""
        user_id = update.effective_user.id
        current_tier = self.quota.get_user_tier(user_id)
        
        msg = self.quota.get_all_tiers_info()
        msg += f"\n\n**Your Current Plan:** {self.quota.get_tier_info(current_tier)['name']}"
        
        await update.message.reply_text(msg, reply_markup=Keyboards.upgrade_tiers())
    
    async def payment_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle payment (dummy payment system)"""
        user_id = update.effective_user.id
        
        if not context.args:
            await update.message.reply_text(
                "Usage: /payment <tier>\n"
                "Example: /payment standard or /payment premium"
            )
            return
        
        tier_str = context.args[0].lower()
        
        # Map string to tier
        tier_map = {
            'free': UserTier.FREE,
            'standard': UserTier.STANDARD,
            'premium': UserTier.PREMIUM
        }
        
        if tier_str not in tier_map:
            await update.message.reply_text(
                "❌ Invalid tier. Choose: free, standard, or premium"
            )
            return
        
        new_tier = tier_map[tier_str]
        tier_info = self.quota.get_tier_info(new_tier)
        
        if new_tier == UserTier.FREE:
            await update.message.reply_text("You're already on the free plan!")
            return
        
        # DUMMY PAYMENT - Replace with real payment gateway
        msg = "💳 **DUMMY PAYMENT SYSTEM**\n\n"
        msg += f"**Selected Plan:** {tier_info['name']}\n"
        msg += f"**Price:** ${tier_info['price']}/month\n\n"
        msg += "⚠️ **This is a dummy payment system for testing.**\n"
        msg += "In production, this would redirect to a real payment gateway.\n\n"
        msg += "For now, your tier has been upgraded automatically!\n"
        msg += f"Use /myplan to see your new subscription."
        
        # Auto-upgrade (dummy - in production this happens after payment)
        duration = 30 if new_tier == UserTier.STANDARD else 30
        self.quota.set_user_tier(user_id, new_tier, duration_days=duration)
        
        await update.message.reply_text(msg)
        
        logger.info(f"DUMMY PAYMENT: User {user_id} upgraded to {new_tier.value}")
    
    async def chat_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /chat command"""
        if not context.args:
            await update.message.reply_text("Please provide a message. Example: /chat Hello!")
            return
        
        message = ' '.join(context.args)
        await self.handle_text_message(update, message)
    
    async def generate_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /generate command for text-to-image"""
        if not context.args:
            await update.message.reply_text(
                "Please provide a description. Example: /generate a beautiful landscape"
            )
            return
        
        prompt = ' '.join(context.args)
        await self.generate_image(update, prompt)
    
    async def handle_text_message(self, update: Update, message: str = None):
        """Handle regular text messages"""
        user_id = update.effective_user.id
        message = message or update.message.text
        
        # Check if user is banned
        if self.db and self.db.is_banned(user_id):
            await update.message.reply_text("❌ You have been banned from using this bot.")
            return
        
        # Check token quota
        tokens_needed = self.quota.estimate_tokens(message)
        allowed, error_msg = self.quota.check_token_quota(user_id, tokens_needed)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Send typing indicator
        await update.message.chat.send_action(action="typing")
        
        # Get user preferences
        context_length = 5
        if self.db:
            context_length = self.db.get_preference(user_id, "context_length", 5)
        
        try:
            # Process with load manager
            async def generate_text():
                # Save user message to database
                if self.db:
                    self.db.save_message(user_id, "user", message)
                    self.db.increment_stat(user_id, "total_messages")
                    self.db.update_message_timestamp(user_id)
                
                # Get context from database if available, otherwise use in-memory
                if self.db:
                    history = self.db.get_conversation_history(user_id, limit=context_length)
                    context_messages = [msg["content"] for msg in history if msg["role"] == "user"]
                    context_messages.append(message)
                else:
                    # Fallback to in-memory context
                    if user_id not in self.user_contexts:
                        self.user_contexts[user_id] = []
                    self.user_contexts[user_id].append(message)
                    context_messages = self.user_contexts[user_id][-context_length:]
                
                prompt = "\n".join(context_messages)
                
                # Generate response (run in executor since it's CPU bound)
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None, 
                    self.ai_handler.generate_response, 
                    prompt
                )
                
                # Save assistant response
                if self.db:
                    self.db.save_message(user_id, "assistant", response)
                else:
                    self.user_contexts[user_id].append(response)
                
                return response
            
            response = await self.load_manager.process_text_request(
                user_id, 
                generate_text
            )
            
            # Count tokens in response and increment usage
            response_tokens = self.quota.estimate_tokens(response)
            total_tokens = tokens_needed + response_tokens
            self.quota.increment_token_usage(user_id, total_tokens)
            
            await update.message.reply_text(response)
            
        except RateLimitError as e:
            await update.message.reply_text(str(e))
        except QueueFullError as e:
            await update.message.reply_text(str(e))
        except Exception as e:
            logger.error(f"Error handling text message: {e}")
            if self.db:
                self.db.increment_stat(user_id, "total_errors")
            await update.message.reply_text(
                f"Sorry, I encountered an error: {str(e)}"
            )
    
    async def generate_image(self, update: Update, prompt: str):
        """Generate image from text prompt"""
        user_id = update.effective_user.id
        
        # Check image quota
        allowed, error_msg = self.quota.check_image_quota(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Check cooldown
        allowed, error_msg = self.quota.check_cooldown(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Get user preferences
        image_steps = 30
        image_guidance = 7.5
        negative_prompt = "blurry, low quality, distorted"
        
        if self.db:
            image_steps = self.db.get_preference(user_id, "image_steps", 30)
            image_guidance = self.db.get_preference(user_id, "image_guidance", 7.5)
            negative_prompt = self.db.get_preference(user_id, "negative_prompt", negative_prompt)
        
        # Send initial message
        status_message = await update.message.reply_text(
            "🎨 Generating image... This may take 30-60 seconds."
        )
        
        try:
            # Get queue position
            queue_pos = self.load_manager.image_queue_size
            if queue_pos > 0:
                await status_message.edit_text(
                    f"🎨 Image generation queued (position: {queue_pos}). "
                    f"Processing will start soon..."
                )
            
            # Process with priority queue manager (tier-based)
            def generate():
                return self.image_handler.generate_from_text(
                    prompt,
                    negative_prompt=negative_prompt,
                    num_inference_steps=image_steps,
                    guidance_scale=image_guidance
                )
            
            image_bytes = await self.priority_queue.process_request(
                user_id,
                generate
            )
            
            # Increment image usage
            self.quota.increment_image_usage(user_id)
            
            # Save to database
            if self.db:
                self.db.save_generation(
                    user_id,
                    "text_to_image",
                    prompt,
                    success=True,
                    metadata={"steps": image_steps, "guidance": image_guidance}
                )
            
            # Send image
            await update.message.reply_photo(
                photo=image_bytes,
                caption=f"Generated image for: {prompt}"
            )
            
            # Delete status message
            await status_message.delete()
            
        except RateLimitError as e:
            await status_message.edit_text(str(e))
        except QueueFullError as e:
            await status_message.edit_text(str(e))
        except Exception as e:
            logger.error(f"Error generating image: {e}")
            if self.db:
                self.db.save_generation(user_id, "text_to_image", prompt, success=False)
                self.db.increment_stat(user_id, "total_errors")
            await status_message.edit_text(
                f"Sorry, I couldn't generate the image. Error: {str(e)}"
            )
    
    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle photo messages for image-to-image transformation"""
        user_id = update.effective_user.id
        caption = update.message.caption
        
        if not caption:
            # Show options with buttons
            keyboard = [
                [
                    InlineKeyboardButton("🎨 Transform", callback_data="photo_transform"),
                    InlineKeyboardButton("⬆️ Upscale", callback_data="photo_upscale")
                ],
                [
                    InlineKeyboardButton("🖼️ Remove BG", callback_data="photo_removebg"),
                    InlineKeyboardButton("❌ Cancel", callback_data="photo_cancel")
                ]
            ]
            await update.message.reply_text(
                "📷 **Image Options**\n\n"
                "Send the image again with a caption:\n\n"
                "• `upscale` or `upscale 4x` - Increase resolution\n"
                "• `remove background` - Remove background\n"
                "• `make it watercolor` - Transform style\n\n"
                "Or use /generate to create a new image",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        caption_lower = caption.lower()
        
        # Check for upscale command BEFORE quota check
        if 'upscale' in caption_lower:
            await self.handle_upscale(update, context)
            return
        
        # Check for background removal BEFORE quota check
        if 'remove background' in caption_lower or 'remove bg' in caption_lower or 'no background' in caption_lower:
            await self.handle_remove_bg(update, context)
            return
        
        # For regular transformation - check quota and cooldown
        allowed, error_msg = self.quota.check_image_quota(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Check cooldown
        allowed, error_msg = self.quota.check_cooldown(user_id)
        if not allowed:
            await update.message.reply_text(error_msg)
            return
        
        # Get user preferences
        image_steps = 30
        image_guidance = 7.5
        negative_prompt = "blurry, low quality, distorted"
        
        if self.db:
            image_steps = self.db.get_preference(user_id, "image_steps", 30)
            image_guidance = self.db.get_preference(user_id, "image_guidance", 7.5)
            negative_prompt = self.db.get_preference(user_id, "negative_prompt", negative_prompt)
        
        # Send initial message
        status_message = await update.message.reply_text(
            "🖼️ Transforming image... This may take 30-60 seconds."
        )
        
        try:
            # Get queue position
            queue_pos = self.load_manager.image_queue_size
            if queue_pos > 0:
                await status_message.edit_text(
                    f"🖼️ Image transformation queued (position: {queue_pos}). "
                    f"Processing will start soon..."
                )
            
            # Get the photo
            photo = update.message.photo[-1]  # Get highest resolution
            file = await context.bot.get_file(photo.file_id)
            
            # Download image
            image_bytes = await file.download_as_bytearray()
            image = Image.open(BytesIO(image_bytes))
            
            # Process with priority queue manager (tier-based)
            def transform():
                return self.image_handler.transform_image(
                    image, 
                    caption,
                    negative_prompt=negative_prompt,
                    num_inference_steps=image_steps,
                    guidance_scale=image_guidance
                )
            
            result_bytes = await self.priority_queue.process_request(
                user_id,
                transform
            )
            
            # Increment image usage
            self.quota.increment_image_usage(user_id)
            
            # Save to database
            if self.db:
                self.db.save_generation(
                    user_id,
                    "image_to_image",
                    caption,
                    success=True,
                    metadata={"steps": image_steps, "guidance": image_guidance}
                )
            
            # Send transformed image
            await update.message.reply_photo(
                photo=result_bytes,
                caption=f"Transformed with: {caption}"
            )
            
            # Delete status message
            await status_message.delete()
            
        except RateLimitError as e:
            await status_message.edit_text(str(e))
        except QueueFullError as e:
            await status_message.edit_text(str(e))
        except Exception as e:
            logger.error(f"Error transforming image: {e}")
            if self.db:
                self.db.save_generation(user_id, "image_to_image", caption, success=False)
                self.db.increment_stat(user_id, "total_errors")
            await status_message.edit_text(
                f"Sorry, I couldn't transform the image. Error: {str(e)}"
            )
    
    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle document uploads"""
        user_id = update.effective_user.id
        document = update.message.document
        caption = update.message.caption or ""
        
        # Check if user is banned
        if self.db and self.db.is_banned(user_id):
            await update.message.reply_text("❌ You have been banned from using this bot.")
            return
        
        # Check if supported
        if not self.document_handler.is_supported(document.file_name):
            supported = self.document_handler.get_supported_formats()
            await update.message.reply_text(
                f"❌ Unsupported file type.\n\n"
                f"Supported formats: {supported}"
            )
            return
        
        # Send processing message
        status_msg = await update.message.reply_text(
            f"📄 Processing document: {document.file_name}..."
        )
        
        try:
            # Download document
            file = await context.bot.get_file(document.file_id)
            file_bytes = await file.download_as_bytearray()
            
            # Extract text
            result = self.document_handler.extract_text(bytes(file_bytes), document.file_name)
            
            if not result['success']:
                await status_msg.edit_text(
                    f"❌ Failed to process document:\n{result['error']}"
                )
                return
            
            text = result['text']
            metadata = result['metadata']
            
            # If no caption, just show document info
            if not caption.strip():
                response = f"📄 **Document Processed**\n\n"
                response += f"**File:** {document.file_name}\n"
                response += f"**Format:** {metadata.get('format', 'Unknown')}\n"
                
                if 'pages' in metadata:
                    response += f"**Pages:** {metadata['pages']}\n"
                if 'paragraphs' in metadata:
                    response += f"**Paragraphs:** {metadata['paragraphs']}\n"
                
                response += f"**Words:** {result['word_count']:,}\n"
                response += f"**Characters:** {result['char_count']:,}\n\n"
                
                # Show preview
                preview = self.document_handler.summarize_text(text, max_length=300)
                response += f"**Preview:**\n{preview}\n\n"
                
                response += "💡 Send the document again with a caption to ask questions about it!\n"
                response += "Example: \"Summarize this\" or \"What are the main points?\""
                
                await status_msg.edit_text(response)
                return
            
            # User has a question - use AI to answer
            await status_msg.edit_text("🤔 Analyzing document and preparing answer...")
            
            # Check token quota
            # Estimate tokens for document + question
            doc_preview = self.document_handler.summarize_text(text, max_length=2000)
            prompt = f"Document content:\n{doc_preview}\n\nUser question: {caption}\n\nAnswer:"
            
            tokens_needed = self.quota.estimate_tokens(prompt)
            allowed, error_msg = self.quota.check_token_quota(user_id, tokens_needed)
            if not allowed:
                await status_msg.edit_text(error_msg)
                return
            
            # Generate response
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self.ai_handler.generate_response,
                prompt
            )
            
            # Increment token usage
            response_tokens = self.quota.estimate_tokens(response)
            self.quota.increment_token_usage(user_id, tokens_needed + response_tokens)
            
            # Save to database
            if self.db:
                self.db.save_message(user_id, "user", f"[Document: {document.file_name}] {caption}")
                self.db.save_message(user_id, "assistant", response)
                self.db.increment_stat(user_id, "total_messages")
            
            # Send response
            final_response = f"📄 **{document.file_name}**\n\n"
            final_response += f"**Your question:** {caption}\n\n"
            final_response += f"**Answer:**\n{response}"
            
            await status_msg.edit_text(final_response)
            
        except Exception as e:
            logger.error(f"Error processing document: {e}")
            if self.db:
                self.db.increment_stat(user_id, "total_errors")
            await status_msg.edit_text(
                f"❌ Error processing document: {str(e)}"
            )
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle button clicks (callback queries)"""
        query = update.callback_query
        await query.answer()  # Acknowledge the button click
        
        user_id = update.effective_user.id
        data = query.data
        
        # Route to appropriate handler based on callback_data
        try:
            # Main menu actions
            if data == "action_menu":
                await query.edit_message_text(
                    "📋 **Main Menu**\n\nChoose an action:",
                    reply_markup=Keyboards.main_menu()
                )
            
            elif data == "action_quota":
                status = self.quota.get_quota_status(user_id)
                msg = f"📊 **Your Quota**\n\n{status['tier_name']} Tier\n"
                msg += f"🎨 Images: {status['images_used']}/{status['images_limit']}\n"
                msg += f"💬 Tokens: {status['tokens_used']:,}/{status['tokens_limit']}"
                await query.edit_message_text(msg, reply_markup=Keyboards.main_menu())
            
            elif data == "action_myplan":
                tier = self.quota.get_user_tier(user_id)
                tier_info = self.quota.get_tier_info(tier)
                msg = f"💎 **Your Plan**\n\n{tier_info['name']} Tier"
                if tier_info['daily_images'] == -1:
                    msg += "\n✅ Unlimited images"
                else:
                    msg += f"\n✅ {tier_info['daily_images']} images/day"
                await query.edit_message_text(msg, reply_markup=Keyboards.main_menu())
            
            elif data == "action_upgrade":
                msg = self.quota.get_all_tiers_info()
                await query.edit_message_text(msg, reply_markup=Keyboards.upgrade_tiers())
            
            elif data == "action_preferences":
                await query.edit_message_text(
                    "⚙️ **Preferences**\n\nChoose what to adjust:",
                    reply_markup=Keyboards.preferences_menu()
                )
            
            elif data == "action_stats":
                if self.db:
                    stats = self.db.get_statistics(user_id)
                    msg = f"📊 **Your Statistics**\n\n"
                    msg += f"💬 Messages: {stats['total_messages']}\n"
                    msg += f"🎨 Images: {stats['total_images_generated']}"
                    await query.edit_message_text(msg, reply_markup=Keyboards.main_menu())
                else:
                    await query.edit_message_text(
                        "Database not available",
                        reply_markup=Keyboards.main_menu()
                    )
            
            elif data == "action_help":
                await query.edit_message_text(
                    "📚 **Quick Help**\n\n"
                    "Send text, voice, images, or documents.\n"
                    "Use /generate to create images.\n"
                    "Check /quota for your limits.",
                    reply_markup=Keyboards.main_menu()
                )
            
            elif data == "action_imagetools":
                await query.edit_message_text(
                    "🖼️ **Image Tools**\n\n"
                    "Choose an image editing tool:",
                    reply_markup=Keyboards.image_tools_menu()
                )
            
            elif data == "tool_upscale_info":
                await query.edit_message_text(
                    "⬆️ **Image Upscaling**\n\n"
                    "Increase image resolution by 2x or 4x!\n\n"
                    "**How to use:**\n"
                    "1. Send an image\n"
                    "2. Add caption: `upscale` or `upscale 4x`\n\n"
                    "**Example:**\n"
                    "• Send photo + \"upscale\" → 2x larger\n"
                    "• Send photo + \"upscale 4x\" → 4x larger\n\n"
                    "💡 Automatically sharpens for better quality!",
                    reply_markup=Keyboards.back_button("action_imagetools")
                )
            
            elif data == "tool_removebg_info":
                await query.edit_message_text(
                    "🖼️ **Background Removal**\n\n"
                    "Remove image background for transparent PNG!\n\n"
                    "**How to use:**\n"
                    "1. Send an image\n"
                    "2. Add caption: `remove background`\n\n"
                    "**Example:**\n"
                    "• Product photo + \"remove background\"\n"
                    "• Portrait + \"remove bg\"\n"
                    "• Any image + \"no background\"\n\n"
                    "💡 Perfect for logos, products, portraits!",
                    reply_markup=Keyboards.back_button("action_imagetools")
                )
            
            elif data == "tool_transform_info":
                await query.edit_message_text(
                    "🎨 **Style Transformation**\n\n"
                    "Transform your image with AI!\n\n"
                    "**How to use:**\n"
                    "Send image + caption like:\n"
                    "• \"make it watercolor\"\n"
                    "• \"convert to anime style\"\n"
                    "• \"make it look like a painting\"\n\n"
                    "💡 Be creative with your descriptions!",
                    reply_markup=Keyboards.back_button("action_imagetools")
                )
            
            # Tier selection
            elif data.startswith("tier_select_"):
                tier_name = data.replace("tier_select_", "")
                tier_map = {'standard': UserTier.STANDARD, 'premium': UserTier.PREMIUM}
                if tier_name in tier_map:
                    tier = tier_map[tier_name]
                    tier_info = self.quota.get_tier_info(tier)
                    msg = f"💳 **{tier_info['name']} Tier**\n\n"
                    msg += f"Price: ${tier_info['price']}/month\n"
                    msg += f"Images: {tier_info['daily_images']}/day\n"
                    msg += f"Tokens: {tier_info['daily_tokens']:,}/day\n\n"
                    msg += "Ready to upgrade?"
                    await query.edit_message_text(
                        msg,
                        reply_markup=Keyboards.payment_confirm(tier_name, tier_info['price'])
                    )
            
            # Payment confirmation
            elif data.startswith("payment_confirm_"):
                tier_name = data.replace("payment_confirm_", "")
                tier_map = {'standard': UserTier.STANDARD, 'premium': UserTier.PREMIUM}
                tier = tier_map.get(tier_name)
                
                if tier:
                    # DUMMY PAYMENT - Auto upgrade
                    self.quota.set_user_tier(user_id, tier, duration_days=30)
                    tier_info = self.quota.get_tier_info(tier)
                    
                    msg = f"✅ **Payment Successful!** (DUMMY)\n\n"
                    msg += f"You're now on {tier_info['name']} tier!\n"
                    msg += f"Use /myplan to see your benefits."
                    
                    await query.edit_message_text(msg, reply_markup=Keyboards.main_menu())
                    logger.info(f"DUMMY PAYMENT: User {user_id} upgraded to {tier_name}")
            
            # Preferences
            elif data == "pref_image_quality":
                await query.edit_message_text(
                    "🖼️ **Image Quality**\n\nSelect quality preset:",
                    reply_markup=Keyboards.image_quality_options()
                )
            
            elif data == "pref_context":
                await query.edit_message_text(
                    "💬 **Context Length**\n\nHow many messages to remember:",
                    reply_markup=Keyboards.context_length_options()
                )
            
            elif data == "pref_notifications":
                prefs = self.db.get_preferences(user_id) if self.db else {}
                current = prefs.get('notifications', True)
                await query.edit_message_text(
                    "🔔 **Notifications**\n\nEnable or disable:",
                    reply_markup=Keyboards.notifications_toggle(current)
                )
            
            # Quality presets
            elif data.startswith("quality_"):
                quality_map = {
                    'quality_fast': (20, 7.0),
                    'quality_balanced': (30, 7.5),
                    'quality_high': (50, 8.5),
                    'quality_ultra': (80, 9.5)
                }
                if data in quality_map:
                    steps, guidance = quality_map[data]
                    if self.db:
                        self.db.update_preferences(user_id, {
                            'image_steps': steps,
                            'image_guidance': guidance
                        })
                    await query.edit_message_text(
                        f"✅ Quality updated!\n\nSteps: {steps}\nGuidance: {guidance}",
                        reply_markup=Keyboards.preferences_menu()
                    )
            
            # Context length
            elif data.startswith("context_"):
                length = int(data.replace("context_", ""))
                if self.db:
                    self.db.set_preference(user_id, 'context_length', length)
                await query.edit_message_text(
                    f"✅ Context length set to {length} messages!",
                    reply_markup=Keyboards.preferences_menu()
                )
            
            # Notifications
            elif data.startswith("notifications_"):
                enabled = data == "notifications_on"
                if self.db:
                    self.db.set_preference(user_id, 'notifications', enabled)
                await query.edit_message_text(
                    f"✅ Notifications {'enabled' if enabled else 'disabled'}!",
                    reply_markup=Keyboards.preferences_menu()
                )
            
            # Admin actions
            elif data.startswith("admin_") and self.admin.is_admin(user_id):
                await self.admin.handle_admin_callback(query, data)
            
            else:
                await query.edit_message_text(
                    "❌ Unknown action",
                    reply_markup=Keyboards.main_menu()
                )
        
        except Exception as e:
            logger.error(f"Error handling callback: {e}")
            await query.edit_message_text(
                f"❌ Error: {str(e)}",
                reply_markup=Keyboards.main_menu()
            )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle regular text messages (not commands)"""
        await self.handle_text_message(update)
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors"""
        logger.error(f"Update {update} caused error {context.error}")
        
        if update and update.message:
            await update.message.reply_text(
                "An error occurred while processing your request. Please try again."
            )
    
    async def post_init(self, application: Application):
        """Set bot commands after initialization"""
        commands = [
            BotCommand("start", "Start the bot"),
            BotCommand("help", "Get help"),
            BotCommand("chat", "Chat with AI"),
            BotCommand("generate", "Generate image from text"),
            BotCommand("status", "Check usage and queue status"),
            BotCommand("quota", "Check your quota status"),
            BotCommand("myplan", "View your subscription"),
            BotCommand("upgrade", "View premium plans"),
            BotCommand("preferences", "View/update preferences"),
            BotCommand("mystats", "View your statistics"),
            BotCommand("clear", "Clear conversation context"),
            BotCommand("formats", "Show supported document formats"),
        ]
        
        # Add admin commands if user is admin
        # (Note: Telegram doesn't allow per-user command lists, these are global)
        # Admin commands will be protected by AdminHandler.check_admin()
        
        await application.bot.set_my_commands(commands)
    
    def run(self):
        """Run the bot"""
        logger.info("Starting Telegram AI Bot...")
        
        # Build application
        self.app = Application.builder().token(self.config.TELEGRAM_BOT_TOKEN).build()
        
        # Register handlers
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("chat", self.chat_command))
        self.app.add_handler(CommandHandler("generate", self.generate_command))
        self.app.add_handler(CommandHandler("status", self.status_command))
        self.app.add_handler(CommandHandler("quota", self.quota_command))
        self.app.add_handler(CommandHandler("myplan", self.myplan_command))
        self.app.add_handler(CommandHandler("upgrade", self.upgrade_command))
        self.app.add_handler(CommandHandler("payment", self.payment_command))
        self.app.add_handler(CommandHandler("preferences", self.preferences_command))
        self.app.add_handler(CommandHandler("mystats", self.mystats_command))
        self.app.add_handler(CommandHandler("clear", self.clear_command))
        self.app.add_handler(CommandHandler("formats", self.formats_command))
        
        # Register admin handlers
        self.app.add_handler(CommandHandler("admin", self.admin.admin_menu_command))
        self.app.add_handler(CommandHandler("adminhelp", self.admin.admin_help_command))
        self.app.add_handler(CommandHandler("adminstats", self.admin.admin_stats_command))
        self.app.add_handler(CommandHandler("activeusers", self.admin.active_users_command))
        self.app.add_handler(CommandHandler("topusers", self.admin.top_users_command))
        self.app.add_handler(CommandHandler("listusers", self.admin.list_users_command))
        self.app.add_handler(CommandHandler("userinfo", self.admin.user_info_command))
        self.app.add_handler(CommandHandler("banuser", self.admin.ban_user_command))
        self.app.add_handler(CommandHandler("unbanuser", self.admin.unban_user_command))
        self.app.add_handler(CommandHandler("bannedusers", self.admin.banned_users_command))
        self.app.add_handler(CommandHandler("systemstatus", self.admin.system_status_command))
        self.app.add_handler(CommandHandler("ratelimits", self.admin.rate_limits_command))
        self.app.add_handler(CommandHandler("cleanup", self.admin.cleanup_command))
        self.app.add_handler(CommandHandler("broadcast", self.admin.broadcast_command))
        self.app.add_handler(CommandHandler("getconfig", self.admin.get_config_command))
        
        # Register admin tier management handlers
        self.app.add_handler(CommandHandler("settier", self.admin.set_tier_command))
        self.app.add_handler(CommandHandler("listtiers", self.admin.list_tiers_command))
        self.app.add_handler(CommandHandler("quotastats", self.admin.quota_stats_command))
        self.app.add_handler(CommandHandler("resetquota", self.admin.reset_quota_command))
        
        # Handle photos
        self.app.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        
        # Handle documents
        self.app.add_handler(MessageHandler(filters.Document.ALL, self.handle_document))
        
        # Handle voice messages
        self.app.add_handler(MessageHandler(filters.VOICE, self.handle_voice))
        
        # Handle callback queries (button clicks)
        self.app.add_handler(CallbackQueryHandler(self.handle_callback_query))
        
        # Handle text messages
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        
        # Error handler
        self.app.add_error_handler(self.error_handler)
        
        # Post init
        self.app.post_init = self.post_init
        
        # Initialize models before starting
        logger.info("Initializing AI models (this may take a few minutes)...")
        asyncio.get_event_loop().run_until_complete(self.initialize_models())
        
        logger.info("Bot is ready! Starting polling...")
        # Start the bot
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)

def main():
    """Main entry point"""
    try:
        bot = TelegramAIBot()
        bot.run()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise

if __name__ == '__main__':
    main()

