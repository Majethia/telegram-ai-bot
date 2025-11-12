# Server Deployment Guide

## Quick Answer
**No, you can't just copy and run.** You need to:
1. Install Python packages (5 min)
2. Configure `.env` file (5 min)
3. Download AI models (30-60 min, one-time)
4. (Optional) Set up MongoDB (10 min)

**Total: ~50 minutes for first deployment**

---

## Step-by-Step Deployment

### 1️⃣ Copy Project to Server

```bash
# Option A: Git clone (recommended)
git clone <your-repo-url>
cd telegram-ai-bot

# Option B: Upload via SCP/SFTP
# Upload the entire project folder
```

---

### 2️⃣ Install System Dependencies (Ubuntu/Debian)

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.10+
sudo apt install python3 python3-pip python3-venv -y

# Install system libraries for image processing
sudo apt install libgl1-mesa-glx libglib2.0-0 -y

# Install FFmpeg (for voice processing)
sudo apt install ffmpeg -y

# Verify installation
python3 --version  # Should be 3.10 or higher
```

---

### 3️⃣ Set Up Python Environment

```bash
# Create virtual environment (recommended)
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate  # Linux/Mac
# OR
venv\Scripts\activate  # Windows

# Install Python packages
pip install --upgrade pip
pip install -r requirements.txt

# This will take 5-10 minutes (downloading PyTorch, etc.)
```

---

### 4️⃣ Configure Environment Variables

```bash
# Copy example env file
cp env_example.txt .env

# Edit .env file
nano .env  # or vim, or any editor
```

**Minimum required:**
```env
# REQUIRED - Get from @BotFather on Telegram
TELEGRAM_BOT_TOKEN=your_token_here

# REQUIRED - Choose AI backend
AI_BACKEND=ollama  # or transformers

# REQUIRED - Choose models
TEXT_MODEL=mistral:7b  # for Ollama
# OR
# TEXT_MODEL=mistralai/Mistral-7B-Instruct-v0.1  # for Transformers

IMAGE_MODEL=stabilityai/stable-diffusion-2-1
```

**Optional but recommended:**
```env
# Admin access
ADMIN_USER_IDS=123456789,987654321  # Your Telegram user ID

# MongoDB (for persistence)
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=telegram_bot
ENABLE_DATABASE=true

# Telegram logging (recommended)
LOG_CHANNEL_ID=-1001234567890  # Create a private channel
ENABLE_TELEGRAM_LOGGING=true

# Voice features
ENABLE_VOICE=true
WHISPER_MODEL=small  # base/small/medium
```

---

### 5️⃣ Install AI Models

This is the **longest step** (30-60 minutes, one-time).

#### **Option A: Ollama (Recommended - Easier)**

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Download models (one-time, ~4GB each)
ollama pull mistral:7b  # Text model (~4GB, 5 min)
ollama pull llama2:7b   # Alternative text model

# Verify
ollama list

# Start Ollama service
ollama serve
# Keep this running, or set up as systemd service (see below)
```

#### **Option B: Transformers/Diffusers (More Control)**

Models download automatically on first use, but you can pre-download:

```bash
# Pre-download models (optional)
python3 -c "
from transformers import AutoTokenizer, AutoModelForCausalLM
from diffusers import StableDiffusionPipeline
import torch

# Download text model
print('Downloading text model...')
model = AutoModelForCausalLM.from_pretrained('mistralai/Mistral-7B-Instruct-v0.1', torch_dtype=torch.float16)

# Download image model
print('Downloading image model...')
pipe = StableDiffusionPipeline.from_pretrained('stabilityai/stable-diffusion-2-1', torch_dtype=torch.float16)

print('Models downloaded!')
"
# This takes 30-60 minutes and uses ~20GB disk space
```

---

### 6️⃣ Set Up MongoDB (Optional but Recommended)

```bash
# Install MongoDB
wget -qO - https://www.mongodb.org/static/pgp/server-6.0.asc | sudo apt-key add -
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu focal/mongodb-org/6.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-6.0.list
sudo apt update
sudo apt install -y mongodb-org

# Start MongoDB
sudo systemctl start mongod
sudo systemctl enable mongod

# Verify
sudo systemctl status mongod

# Update .env
# MONGODB_URI=mongodb://localhost:27017
# ENABLE_DATABASE=true
```

**Alternative: MongoDB Atlas (Cloud, Free Tier)**
1. Sign up at https://www.mongodb.com/atlas
2. Create free cluster
3. Get connection string
4. Add to `.env`: `MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/`

---

### 7️⃣ Test the Setup

```bash
# Activate venv if not already
source venv/bin/activate

# Test configuration
python test_setup.py

# You should see:
# ✓ Python version OK
# ✓ Dependencies installed
# ✓ Bot token valid
# ✓ Models available
# etc.
```

---

### 8️⃣ Run the Bot

```bash
# Simple run (foreground)
python main.py

# You should see:
# INFO - Bot started successfully
# INFO - GPU detected: NVIDIA A4000
# INFO - Total GPU slots: 5
# INFO - Bot is running...
```

**Test in Telegram:**
1. Find your bot: `@YourBotName`
2. Send `/start`
3. Send a message
4. Try `/img a cat` (will queue and generate)

---

### 9️⃣ Run as Background Service (Production)

#### **Option A: Using screen (simple)**

```bash
# Install screen
sudo apt install screen -y

# Start in screen
screen -S telegram-bot
source venv/bin/activate
python main.py

# Detach: Press Ctrl+A, then D
# Reattach: screen -r telegram-bot
# Kill: screen -X -S telegram-bot quit
```

#### **Option B: Using systemd (recommended)**

```bash
# Create service file
sudo nano /etc/systemd/system/telegram-bot.service
```

Add this content:
```ini
[Unit]
Description=Telegram AI Bot
After=network.target mongod.service

[Service]
Type=simple
User=your-username
WorkingDirectory=/home/your-username/telegram-ai-bot
Environment="PATH=/home/your-username/telegram-ai-bot/venv/bin"
ExecStart=/home/your-username/telegram-ai-bot/venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable telegram-bot
sudo systemctl start telegram-bot

# Check status
sudo systemctl status telegram-bot

# View logs
sudo journalctl -u telegram-bot -f

# Control service
sudo systemctl restart telegram-bot
sudo systemctl stop telegram-bot
```

---

### 🔟 Set Up Ollama as Service (if using Ollama)

```bash
# Create Ollama service
sudo nano /etc/systemd/system/ollama.service
```

Add:
```ini
[Unit]
Description=Ollama Service
After=network.target

[Service]
Type=simple
User=your-username
ExecStart=/usr/local/bin/ollama serve
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable ollama
sudo systemctl start ollama
sudo systemctl status ollama
```

---

## ✅ Deployment Checklist

Before going live, verify:

- [ ] Bot responds to `/start`
- [ ] Text chat works
- [ ] Image generation works (try `/img test`)
- [ ] Admin commands work (`/admin` from admin user)
- [ ] MongoDB is connected (check `/admin` stats)
- [ ] GPU is detected (check `/status`)
- [ ] Logs are being sent to Telegram (if enabled)
- [ ] Bot restarts automatically (test: `sudo systemctl restart telegram-bot`)
- [ ] Voice transcription works (if enabled)
- [ ] Rate limiting works (spam messages, should get limited)
- [ ] Quota system works (check `/quota`)

---

## 🔧 Common Issues

### Issue: "No module named 'telegram'"
**Solution:** 
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Issue: "Bot token invalid"
**Solution:** 
- Get new token from @BotFather
- Make sure no spaces in `.env` file
- Format: `TELEGRAM_BOT_TOKEN=123456:ABC-DEF...`

### Issue: "CUDA out of memory"
**Solution:**
- Use smaller models (SD 1.5 instead of SD 2.1)
- Reduce concurrent slots in code
- Check GPU with `nvidia-smi`

### Issue: "Cannot connect to MongoDB"
**Solution:**
```bash
sudo systemctl status mongod
sudo systemctl start mongod
# Or set ENABLE_DATABASE=false in .env
```

### Issue: "Ollama connection refused"
**Solution:**
```bash
sudo systemctl status ollama
sudo systemctl start ollama
# Or run manually: ollama serve
```

### Issue: Bot stops after closing SSH
**Solution:** Use screen or systemd service (see step 9)

---

## 📊 Monitoring

### Check Bot Status
```bash
# If using systemd
sudo systemctl status telegram-bot
sudo journalctl -u telegram-bot -f  # Live logs

# If using screen
screen -r telegram-bot
# Ctrl+A then D to detach

# Check GPU usage
watch -n 1 nvidia-smi
```

### Check Disk Space
```bash
df -h  # Models use ~20GB

# Clean up if needed
docker system prune -a  # If using Docker
pip cache purge
```

### Check Memory
```bash
free -h
htop
```

---

## 🔄 Updates

```bash
# Stop bot
sudo systemctl stop telegram-bot  # or exit screen

# Pull updates
git pull

# Update dependencies (if needed)
source venv/bin/activate
pip install -r requirements.txt --upgrade

# Restart bot
sudo systemctl start telegram-bot
```

---

## 🚀 Quick Deploy Script

Save as `deploy.sh`:
```bash
#!/bin/bash
set -e

echo "=== Telegram AI Bot Deployment ==="

# Install system packages
sudo apt update
sudo apt install -y python3 python3-pip python3-venv libgl1-mesa-glx libglib2.0-0 ffmpeg

# Create venv
python3 -m venv venv
source venv/bin/activate

# Install Python packages
pip install --upgrade pip
pip install -r requirements.txt

# Copy env file
if [ ! -f .env ]; then
    cp env_example.txt .env
    echo "⚠️  Please edit .env file with your bot token!"
    exit 1
fi

# Test setup
python test_setup.py

echo "✅ Setup complete! Run: python main.py"
```

Make executable and run:
```bash
chmod +x deploy.sh
./deploy.sh
```

---

## 📦 Disk Space Requirements

- Python packages: ~5GB
- Text model (Mistral-7B): ~4GB
- Image model (SD 2.1): ~5GB
- Image model (SDXL): ~7GB
- Whisper model: ~500MB-3GB
- MongoDB data: ~100MB (grows with usage)
- **Total: ~20-25GB minimum**

Your 100GB storage is plenty! ✅

---

## 🎯 Minimum vs Recommended Setup

### Minimum (Testing)
- Python packages ✅
- Bot token ✅
- One model (text or image) ✅
- Run with `python main.py` ✅

### Recommended (Production)
- Python packages ✅
- Bot token ✅
- All models (text + image + voice) ✅
- MongoDB for persistence ✅
- Systemd service for auto-restart ✅
- Telegram logging for monitoring ✅
- Firewall configured ✅

---

## 🔐 Security Notes

```bash
# Set proper permissions
chmod 600 .env  # Only you can read .env file
chmod 700 venv  # Only you can access venv

# Set up firewall (allow only needed ports)
sudo ufw enable
sudo ufw allow 22    # SSH
# Bot doesn't need any open ports (it connects out to Telegram)

# Keep system updated
sudo apt update && sudo apt upgrade -y
```

---

## ⏱️ Time Estimates

| Task | First Time | Updates |
|------|-----------|---------|
| System setup | 10 min | - |
| Python packages | 10 min | 2 min |
| Download models | 60 min | - |
| Configure .env | 5 min | 1 min |
| MongoDB setup | 10 min | - |
| Testing | 10 min | 5 min |
| **Total** | **~90 min** | **~10 min** |

---

**Next:** Once deployed, check the README for all bot commands and features!

