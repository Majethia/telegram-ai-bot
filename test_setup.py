"""
Test script to verify the bot setup is correct
Run this before starting the bot to check if everything is configured properly
"""

import os
import sys

def print_status(message, status):
    """Print colored status message"""
    symbols = {"ok": "✅", "error": "❌", "warning": "⚠️", "info": "ℹ️"}
    print(f"{symbols.get(status, '•')} {message}")

def check_python_version():
    """Check Python version"""
    print("\n📋 Checking Python Version...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print_status(f"Python {version.major}.{version.minor}.{version.micro}", "ok")
        return True
    else:
        print_status(f"Python {version.major}.{version.minor}.{version.micro} - Need 3.8+", "error")
        return False

def check_env_file():
    """Check if .env file exists and has required variables"""
    print("\n📋 Checking Environment Configuration...")
    
    if not os.path.exists('.env'):
        print_status(".env file not found", "error")
        print("   Run 'python setup.py' or copy 'env_example.txt' to '.env'")
        return False
    
    print_status(".env file exists", "ok")
    
    # Read .env and check for bot token
    with open('.env', 'r') as f:
        content = f.read()
    
    if 'your_telegram_bot_token_here' in content or 'TELEGRAM_BOT_TOKEN=' not in content:
        print_status("Bot token not configured", "warning")
        print("   Get your token from @BotFather and add it to .env")
        return False
    
    print_status("Bot token configured", "ok")
    return True

def check_dependencies():
    """Check if required packages are installed"""
    print("\n📋 Checking Dependencies...")
    
    required_packages = [
        ('telegram', 'python-telegram-bot'),
        ('torch', 'PyTorch'),
        ('transformers', 'Transformers'),
        ('diffusers', 'Diffusers'),
        ('PIL', 'Pillow'),
        ('dotenv', 'python-dotenv')
    ]
    
    all_installed = True
    
    for import_name, package_name in required_packages:
        try:
            __import__(import_name)
            print_status(f"{package_name} installed", "ok")
        except ImportError:
            print_status(f"{package_name} not installed", "error")
            all_installed = False
    
    if not all_installed:
        print("\n   Install missing packages with: pip install -r requirements.txt")
    
    return all_installed

def check_gpu():
    """Check GPU availability"""
    print("\n📋 Checking GPU...")
    
    try:
        import torch
        
        if torch.cuda.is_available():
            print_status(f"CUDA available - {torch.cuda.get_device_name(0)}", "ok")
            print(f"   CUDA Version: {torch.version.cuda}")
            print(f"   GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
            return "cuda"
        else:
            print_status("CUDA not available - will use CPU", "info")
            return "cpu"
    except ImportError:
        print_status("PyTorch not installed", "warning")
        return None

def check_disk_space():
    """Check available disk space"""
    print("\n📋 Checking Disk Space...")
    
    try:
        import shutil
        total, used, free = shutil.disk_usage(".")
        free_gb = free / (2**30)
        
        if free_gb > 10:
            print_status(f"{free_gb:.1f} GB free", "ok")
            return True
        else:
            print_status(f"{free_gb:.1f} GB free - need at least 10 GB", "warning")
            print("   Models require ~8-10 GB of disk space")
            return False
    except Exception:
        print_status("Could not check disk space", "warning")
        return True

def test_imports():
    """Test if all modules can be imported"""
    print("\n📋 Testing Module Imports...")
    
    try:
        from src.config import Config
        print_status("config.py", "ok")
        
        # Test config
        try:
            Config.validate()
            print_status("Configuration valid", "ok")
        except ValueError as e:
            print_status(f"Configuration error: {e}", "error")
            return False
        
    except Exception as e:
        print_status(f"Error importing config: {e}", "error")
        return False
    
    return True

def print_summary(checks):
    """Print summary and recommendations"""
    print("\n" + "="*60)
    print("  SUMMARY")
    print("="*60 + "\n")
    
    passed = sum(checks.values())
    total = len(checks)
    
    for check, result in checks.items():
        status = "ok" if result else "error"
        print_status(check, status)
    
    print(f"\n{passed}/{total} checks passed\n")
    
    if all(checks.values()):
        print("🎉 All checks passed! You're ready to start the bot:")
        print("   python bot.py\n")
    else:
        print("⚠️  Some checks failed. Please fix the issues above before starting the bot.\n")

def main():
    """Run all checks"""
    print("="*60)
    print("  Telegram AI Bot - Setup Verification")
    print("="*60)
    
    checks = {
        "Python Version": check_python_version(),
        "Environment File": check_env_file(),
        "Dependencies": check_dependencies(),
        "Module Imports": True,  # Will update
        "Disk Space": check_disk_space()
    }
    
    # Check GPU (informational only)
    check_gpu()
    
    # Test imports last
    checks["Module Imports"] = test_imports()
    
    # Print summary
    print_summary(checks)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {e}")
        sys.exit(1)

