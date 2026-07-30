# Setup Guide

Complete walkthrough for setting up the AI Knowledge Base Support Bot.

---

## Prerequisites

- A **Telegram account** (to create the bot)
- An **AI API key** (Groq is free and recommended)
- A **server** (Railway, Heroku, or any VPS)

---

## Step 1: Create a Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` command
3. Enter a name for your bot (e.g., "My Store Assistant")
4. Enter a username ending with `bot` (e.g., `my_store_bot`)
5. BotFather will give you a **token** — save it securely

## Step 2: Get an AI API Key

**Option A: Groq (Free, Recommended)**
1. Visit [console.groq.com](https://console.groq.com)
2. Sign up with Google or email
3. Go to **API Keys** → **Create API Key**
4. Copy the key (starts with `gsk_`)

**Option B: OpenAI**
1. Visit [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Create a new secret key
3. Copy the key (starts with `sk-`)

**Option C: Google Gemini**
1. Visit [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. Create an API key
3. Copy the key

## Step 3: Get Your Telegram User ID

1. Search for **@userinfobot** on Telegram
2. Send `/start`
3. Note the number next to **Id:**

## Step 4: Set Up the Bot

Use the **Setup Wizard** at `/admin/wizard`:

1. **Bot Token** — Paste the token from @BotFather
2. **AI Provider** — Choose Groq (free) and paste your API key
3. **Business Info** — Enter your business name and customize the system prompt
4. **Admin ID** — Enter your Telegram user ID
5. **Done!** — The bot starts automatically

## Step 5: Add Knowledge Base Content

1. Go to `/admin/knowledge`
2. Click **Add Entry**
3. Enter:
   - **Title** — Short name (e.g., "Python Book")
   - **Content** — Description, price, author, availability
   - **Keywords** — Search terms (e.g., "python, programming, book")
4. You can also **import CSV/XLSX** files with bulk data

Required CSV format:
```csv
title,content,keywords
"Product Name","Full description with price and details","keyword1, keyword2"
```

---

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Start the bot |
| `/help` | Show help |
| `/clear` | Clear conversation history |
| `/admin` | Admin statistics (admin only) |

**Admin Telegram Commands:**

| Command | Description |
|---------|-------------|
| `/reply USER_ID text` | Reply to a user |
| `/tasdiqla ORDER_ID` | Approve order |
| `/radet ORDER_ID [reason]` | Reject order |
| `/block USER_ID [reason]` | Block a user |
| `/unblock USER_ID` | Unblock a user |

---

## Sample Products CSV

```csv
title,content,keywords
"Business Hours","Monday–Saturday: 08:00–20:00, Sunday: 10:00–18:00","hours, work time, schedule"
"Delivery","Free delivery within the city. International shipping available. Delivery time: 3-7 business days.","delivery, shipping, courier"
"Returns","Items can be returned within 14 days. Product must be unused with original packaging.","return, refund, exchange"
```
