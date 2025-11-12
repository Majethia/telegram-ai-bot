# Quick Start Guide ⚡

Get your Telegram AI bot running in 10 minutes!

## Step 1: Get Credentials (3 min)

### Bot Token
1. Telegram → Search `@BotFather`
2. Send `/newbot`
3. Name: "My AI Bot", Username: "my_ai_bot"
4. Copy token: `1234567890:ABCdef...`

### Your User ID (for admin)
1. Telegram → Search `@userinfobot`
2. Send `/start`
3. Copy ID: `123456789`

## Step 2: Install (2 min)

```bash
# Create venv
python -m venv venv

# Activate
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Install
pip install -r requirements.txt
```

## Step 3: Configure (2 min)

Create `.env` file:

```env
# Required
TELEGRAM_BOT_TOKEN=your_token_here
ADMIN_USER_IDS=your_user_id_here

# Database (for tier system)
MONGODB_URI=mongodb://localhost:27017/
ENABLE_DATABASE=true

# GPU or CPU
DEVICE=cuda
```

## Step 4: MongoDB (3 min)

### Option A: Local
```bash
# Install
sudo apt-get install mongodb  # Ubuntu
brew install mongodb-community  # Mac

# Start
sudo systemctl start mongod
```

### Option B: Atlas (Free Cloud)
1. [mongodb.com/cloud/atlas](https://www.mongodb.com/cloud/atlas) → Sign up
2. Create free cluster
3. Get connection string
4. Update .env

### Option C: Skip
```env
ENABLE_DATABASE=false
# Bot works but no tiers/preferences
```

## Step 5: Run (30 sec)

```bash
python main.py

# Or use startup scripts
start_bot.bat  # Windows
./start_bot.sh # Linux/Mac
```

**First run:** Downloads models (~8GB, 10-15 min)
**After that:** Starts in seconds!

## Step 6: Test! (2 min)

In Telegram:

```
/start

You'll see a beautiful menu with buttons:
[💬 Chat] [🎨 Generate]
[📊 Quota] [💎 My Plan]
[⚙️ Settings] [🆙 Upgrade]

Just click buttons - no typing needed!

Also try:
- Voice messages
- /generate sunset
- Send photo + "upscale"
- Send photo + "remove background"
- Send PDF with caption
```

As admin:
```
/admin
/adminstats
```

## 🎯 That's It!

You now have:
- ✅ AI chat
- ✅ Image generation
- ✅ 3-tier system
- ✅ Admin panel
- ✅ Everything working!

## 💎 Tiers

**FREE:** 3 img/day, 10k tokens/day
**STANDARD:** 50 img/day, 100k tokens/day ($9.99)
**PREMIUM:** Unlimited ($29.99)

## 🔧 Quick Commands

**Users:**
- `/quota` - Check usage
- `/upgrade` - See plans
- `/payment standard` - Subscribe (dummy)

**Admins:**
- `/admin` - Menu
- `/adminstats` - Stats
- `/settier <id> <tier> <days>` - Set tier

## 🚨 Troubleshooting

**Bot doesn't start:**
→ Check token in `.env`

**No admin access:**
→ Add your ID to `ADMIN_USER_IDS`

**MongoDB error:**
→ Start MongoDB or set `ENABLE_DATABASE=false`

**Slow images:**
→ Normal on CPU. Use GPU or wait.

## 📖 Full Documentation

See **README.md** for:
- Complete feature list
- All commands
- Configuration options
- Admin guide
- Payment integration
- Deployment guide

---

**That's it! Your bot is ready!** 🚀

Questions? Everything is in **README.md**
