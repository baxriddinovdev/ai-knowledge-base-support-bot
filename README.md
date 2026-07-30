# AI Knowledge Base Support Bot

A multilingual AI-powered customer support bot for Telegram with built-in knowledge base, order management, and admin panel. Detects customer language automatically and responds in 50+ languages.

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-green)](https://fastapi.tiangolo.com/)
[![Aiogram](https://img.shields.io/badge/Aiogram-3.7-purple)](https://docs.aiogram.dev/)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## Features

- **🌍 Multi-language Support** — Automatically detects the customer's language and responds in the same language (50+ languages supported)
- **🧠 AI-Powered Responses** — Uses Groq (free), OpenAI, or Google Gemini to answer customer questions
- **📚 Knowledge Base** — Upload product catalogs, FAQs, and business information via CSV/Excel
- **🛒 Order Management** — Semi-automatic order system with payment receipt verification
- **👤 Operator Escalation** — Seamless handoff from AI to human operator
- **🔔 Broadcast System** — Send mass messages to all users
- **📊 Admin Dashboard** — Web-based admin panel with statistics and user management
- **🔐 Secure** — JWT authentication, bcrypt passwords, Fernet encryption for secrets, rate limiting
- **📦 Factory Reset** — Clean slate for new clients while preserving bot settings

## Technologies

| Layer | Technology |
|-------|-----------|
| **Bot Framework** | Aiogram 3.7 |
| **Web Framework** | FastAPI 0.110 |
| **Database** | SQLite / PostgreSQL (SQLAlchemy 2.0) |
| **AI Providers** | Groq (default), OpenAI, Google Gemini |
| **Templates** | Jinja2 |
| **Auth** | JWT (PyJWT), bcrypt |
| **Encryption** | Fernet (cryptography) |
| **Rate Limiting** | Built-in login attempt tracking |

## Architecture

```
                    ┌─────────────┐
                    │  Telegram   │
                    │   Users     │
                    └──────┬──────┘
                           │
              ┌────────────┴────────────┐
              │                         │
     ┌────────▼────────┐     ┌─────────▼─────────┐
     │   Telegram      │     │   FastAPI Web      │
     │   Polling/      │     │   Server (:8000)   │
     │   Webhook       │     │                     │
     └────────┬────────┘     └─────────┬───────────┘
              │                        │
              └───────────┬────────────┘
                          │
              ┌───────────▼───────────┐
              │    Application Core    │
              │  (bot/handlers.py)     │
              └───────────┬───────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                  │
 ┌──────▼──────┐  ┌───────▼───────┐  ┌──────▼──────┐
 │  AI Service  │  │   RAG / KB   │  │   Admin     │
 │  (Groq/     │  │   Search     │  │   Panel     │
 │   OpenAI/   │  │              │  │   Routes    │
 │   Gemini)   │  └──────────────┘  └─────────────┘
 └─────────────┘
```


## Screenshots

### Dashboard

![Dashboard](assets/dashboard.png)

### Knowledge Base

![Knowledge Base](assets/knowledge-base.png)

### Telegram Chat

![Telegram Chat](assets/telegram-chat.png)

### Orders

![Orders](assets/orders.png)

### Settings

![Settings](assets/settings.png)

## Installation

### Prerequisites

- Python 3.12+
- A Telegram bot token (from [@BotFather](https://t.me/botfather))
- An AI API key (Groq recommended — free at [console.groq.com](https://console.groq.com))

### Local Setup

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

# Create configuration
cp .env.example .env
# Edit .env with your Telegram bot token and API keys

# Run the server
python main.py
```

Open `http://localhost:8000/admin/wizard` in your browser to set up the bot.

### Deploy on Railway

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/ai-knowledge-base-bot)

1. Click the deploy button above
2. Add a Volume with mount path `/app/data`
3. Set environment variables in Railway Dashboard
4. Open `https://your-app.up.railway.app/admin/wizard`

## Configuration

Key environment variables (see `.env.example` for full list):

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | Yes | Telegram bot token from @BotFather |
| `OPENAI_API_KEY` | No | Groq/OpenAI API key |
| `ADMIN_CHAT_ID` | No | Admin Telegram user ID |
| `SECRET_KEY` | Yes | JWT signing key (min 32 chars) |
| `DATABASE_URL` | No | Default: `sqlite:///./data/bot.db` |

## Usage

### Setup Wizard

The 5-step wizard at `/admin/wizard` guides you through:

1. **Bot Token** — Enter your Telegram bot token
2. **AI Provider** — Choose Groq (free), OpenAI, or Gemini
3. **Business Info** — Set business name and system prompt
4. **Admin ID** — Enter your Telegram user ID
5. **Done!** — Bot starts automatically

### Adding Knowledge

Upload product information via the Knowledge Base panel at `/admin/knowledge`:

- Add individual entries with title, content, and keywords
- Bulk import via CSV/Excel files (format: `title, content, keywords`)
- The bot searches this database to answer customer questions

### Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Start the bot |
| `/help` | Show help |
| `/clear` | Clear conversation history |
| `/admin` | Admin statistics (admin only) |

## Project Structure

```
ai-knowledge-base-support-bot/
├── admin/                  # FastAPI admin panel
│   ├── routes.py           # Admin routes (auth, settings, orders, etc.)
│   └── templates/          # Jinja2 HTML templates
├── bot/                    # Telegram bot logic
│   ├── handlers.py         # Message handlers
│   ├── keyboards.py        # Keyboard definitions
│   └── states.py           # FSM states
├── database/               # Database layer
│   ├── crud.py             # CRUD operations
│   ├── db.py               # Database connection
│   └── models.py           # SQLAlchemy models
├── services/               # Business logic services
│   ├── ai_provider.py      # AI provider abstraction (Groq/OpenAI/Gemini)
│   ├── openai_service.py   # Legacy OpenAI service
│   ├── rag_service.py      # Knowledge base search
│   ├── broadcast_service.py# Mass mailing
│   └── encryption.py       # Fernet encryption
├── docs/                   # Documentation
├── config.py               # Configuration loader
├── main.py                 # Application entry point
├── requirements.txt        # Python dependencies
└── .env.example            # Example environment file
```

## Future Improvements

- [ ] Embedding-based semantic search for more accurate knowledge retrieval
- [ ] Webhook-based deployment (currently supports both polling and webhook)
- [ ] Rich media support (voice, video, document handling)
- [ ] Analytics dashboard with charts and trends
- [ ] Multi-business support (one bot serving multiple companies)
- [ ] WhatsApp/Telegram dual deployment
- [ ] Automated testing suite

## License

MIT License — see [LICENSE](LICENSE) for details.

---

**Made with ❤️ for the open-source community**
