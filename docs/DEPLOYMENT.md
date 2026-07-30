# Deployment Guide

This project is designed to be deployed on **Railway** (or any platform supporting Python/FastAPI).

## Deploy to Railway (Recommended)

1. **Create a Railway account** at [railway.app](https://railway.app)

2. **Install Railway CLI** (optional):
   ```bash
   npm install -g @railway/cli
   ```

3. **Connect your GitHub repository** to Railway

4. **Set environment variables** in Railway Dashboard:
   ```
   BOT_TOKEN=your_telegram_bot_token
   OPENAI_API_KEY=your_groq_or_openai_api_key
   ADMIN_CHAT_ID=your_telegram_id
   ADMIN_PANEL_USERNAME=admin
   ADMIN_PANEL_PASSWORD=your_secure_password
   SECRET_KEY=your_random_32_char_secret
   ENCRYPTION_KEY=your_fernet_encryption_key
   RAILWAY_PUBLIC_DOMAIN=your-app.up.railway.app (auto-set)
   ```

5. **Add a Volume** in Railway project settings (for SQLite persistence):
   - Mount path: `/app/data`

6. **Deploy** — Railway automatically detects `Procfile` and starts the server

## Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | Yes | Telegram bot token from @BotFather |
| `OPENAI_API_KEY` | No | Groq/OpenAI API key (can set via admin panel) |
| `ADMIN_CHAT_ID` | No | Admin Telegram user ID (can set via wizard) |
| `SECRET_KEY` | Yes | JWT signing key (min 32 chars) |
| `ENCRYPTION_KEY` | No | Fernet key for encrypting stored secrets |
| `DATABASE_URL` | No | Default: `sqlite:///./data/bot.db` |
| `PORT` | No | Server port (auto-set by Railway) |

## First Run

1. Open `https://your-app.up.railway.app/admin/wizard`
2. Follow the 5-step setup wizard:
   - **Step 1:** Enter your Telegram bot token
   - **Step 2:** Choose AI provider (Groq recommended — free)
   - **Step 3:** Set your business name and system prompt
   - **Step 4:** Enter your admin Telegram ID
   - **Step 5:** Done! Bot is running.

## Local Development

```bash
# Clone the repository
git clone https://github.com/baxriddinovdev/ai-knowledge-base-support-bot.git
cd ai-knowledge-base-support-bot

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Create .env file with your settings
cp .env.example .env
# Edit .env with your actual values

# Run the server
python main.py
```

The server starts at `http://localhost:8000`. Open `http://localhost:8000/admin/wizard` to set up the bot.

## Reset for New Client

Use the **Factory Reset** feature in the admin panel or run:

```bash
python reset_template.py
```

This clears all user data while preserving bot settings.
