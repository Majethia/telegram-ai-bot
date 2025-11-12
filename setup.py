"""
Quick setup script for the Telegram AI Bot
This script helps with initial setup and configuration
"""

import os
import sys
import subprocess

def print_header(text):
    print("\n" + "="*60)
    print(f"  {text}")
    print("="*60 + "\n")

def check_python_version():
    """Check if Python version is 3.8 or higher"""
    print_header("Checking Python Version")
    
    version = sys.version_info
    print(f"Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ Error: Python 3.8 or higher is required")
        sys.exit(1)
    else:
        print("✅ Python version is compatible")

def create_env_file():
    """Create .env file from template"""
    print_header("Setting Up Environment File")
    
    if os.path.exists('.env'):
        response = input(".env file already exists. Overwrite? (y/N): ")
        if response.lower() != 'y':
            print("Keeping existing .env file")
            return
    
    # Read template
    with open('env_example.txt', 'r') as f:
        template = f.read()
    
    print("\nPlease provide the following information:")
    print("(Press Enter to use default values)\n")
    
    # Get bot token
    bot_token = input("Telegram Bot Token (from @BotFather): ").strip()
    if not bot_token:
        print("⚠️  Warning: Bot token is required! Get it from @BotFather on Telegram")
        bot_token = "your_telegram_bot_token_here"
    
    # Ask for AI backend
    print("\nAI Backend:")
    print("  1. transformers (local models, default)")
    print("  2. ollama (requires Ollama installed)")
    backend_choice = input("Choose (1/2) [1]: ").strip() or "1"
    ai_backend = "transformers" if backend_choice == "1" else "ollama"
    
    # Ask for device
    print("\nDevice:")
    print("  1. cuda (NVIDIA GPU, fastest)")
    print("  2. cpu (works on any system)")
    print("  3. mps (Apple Silicon M1/M2)")
    device_choice = input("Choose (1/2/3) [2]: ").strip() or "2"
    device_map = {"1": "cuda", "2": "cpu", "3": "mps"}
    device = device_map.get(device_choice, "cpu")
    
    # Create .env content
    env_content = f"""# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN={bot_token}

# AI Model Configuration
AI_BACKEND={ai_backend}

# For transformers backend
TEXT_MODEL=facebook/opt-350m

# For Ollama backend
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama2

# Image Model Configuration
IMAGE_MODEL=stabilityai/stable-diffusion-2-1

# Device Configuration
DEVICE={device}

# Model Cache Directory
CACHE_DIR=./models_cache
"""
    
    # Write .env file
    with open('.env', 'w') as f:
        f.write(env_content)
    
    print("\n✅ .env file created successfully!")

def install_dependencies():
    """Install Python dependencies"""
    print_header("Installing Dependencies")
    
    response = input("Install dependencies from requirements.txt? (Y/n): ")
    if response.lower() == 'n':
        print("Skipping dependency installation")
        return
    
    print("\nInstalling packages... This may take a few minutes.\n")
    
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("\n✅ Dependencies installed successfully!")
    except subprocess.CalledProcessError:
        print("\n❌ Error installing dependencies. Please run manually:")
        print("   pip install -r requirements.txt")

def check_gpu():
    """Check if CUDA is available"""
    print_header("Checking GPU Availability")
    
    try:
        import torch
        if torch.cuda.is_available():
            print(f"✅ CUDA is available!")
            print(f"   GPU: {torch.cuda.get_device_name(0)}")
            print(f"   CUDA Version: {torch.version.cuda}")
        else:
            print("ℹ️  CUDA not available. Will use CPU (slower but works fine)")
    except ImportError:
        print("⚠️  PyTorch not installed yet. Run after installing dependencies.")

def show_next_steps():
    """Show next steps to the user"""
    print_header("Setup Complete!")
    
    print("Next steps:\n")
    print("1. If you haven't already, get your bot token from @BotFather on Telegram")
    print("   and update it in the .env file\n")
    print("2. Run the bot:")
    print("   python bot.py\n")
    print("3. The first run will download models (~8GB), which may take 5-15 minutes\n")
    print("4. Once running, find your bot on Telegram and send /start\n")
    print("For more information, see README.md\n")
    print("Happy chatting! 🤖🎨")

def main():
    print_header("Telegram AI Bot - Setup Wizard")
    print("This script will help you set up the bot\n")
    
    try:
        check_python_version()
        create_env_file()
        install_dependencies()
        check_gpu()
        show_next_steps()
        
    except KeyboardInterrupt:
        print("\n\n❌ Setup cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Error during setup: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

