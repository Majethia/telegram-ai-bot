import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for the Telegram bot"""
    
    # Telegram Configuration
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    
    # AI Backend Configuration
    AI_BACKEND = os.getenv('AI_BACKEND', 'transformers')
    TEXT_MODEL = os.getenv('TEXT_MODEL', 'facebook/opt-350m')
    
    # Ollama Configuration
    OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')
    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama2')
    
    # Image Model Configuration
    IMAGE_MODEL = os.getenv('IMAGE_MODEL', 'stabilityai/stable-diffusion-2-1')
    
    # Device Configuration
    DEVICE = os.getenv('DEVICE', 'cpu')
    
    # Cache Directory
    CACHE_DIR = os.getenv('CACHE_DIR', './models_cache')
    
    # MongoDB Configuration
    MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
    MONGODB_DATABASE = os.getenv('MONGODB_DATABASE', 'telegram_ai_bot')
    ENABLE_DATABASE = os.getenv('ENABLE_DATABASE', 'true').lower() == 'true'
    
    # Admin Configuration
    ADMIN_USER_IDS = os.getenv('ADMIN_USER_IDS', '')  # Comma-separated Telegram user IDs
    
    # GPU/Queue Configuration
    # Set to 0 for auto-detection, or specify manually
    TOTAL_GPU_SLOTS = int(os.getenv('TOTAL_GPU_SLOTS', '0'))
    PRIORITY_GPU_SLOTS = int(os.getenv('PRIORITY_GPU_SLOTS', '0'))
    
    # Telegram Logging Configuration
    LOG_CHANNEL_ID = os.getenv('LOG_CHANNEL_ID', '')  # Telegram channel ID for logs
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'WARNING')  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    ENABLE_TELEGRAM_LOGGING = os.getenv('ENABLE_TELEGRAM_LOGGING', 'false').lower() == 'true'
    
    # Voice Configuration
    WHISPER_MODEL = os.getenv('WHISPER_MODEL', 'base')  # tiny, base, small, medium, large
    ENABLE_VOICE = os.getenv('ENABLE_VOICE', 'true').lower() == 'true'
    
    @classmethod
    def validate(cls):
        """Validate required configuration"""
        if not cls.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN is required. Please set it in .env file")
        
        # Create cache directory if it doesn't exist
        os.makedirs(cls.CACHE_DIR, exist_ok=True)
        
        return True

