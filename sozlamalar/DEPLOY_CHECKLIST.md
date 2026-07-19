# ✅ Railway Deploy Oldidan Tekshirish Ro'yxati

Har yangi bot deploy qilishdan oldin shu ro'yxatni bajaring.

---

## 1. Kod tekshiruvi

- [ ] `requirements.txt` da barcha versiyalar aniq ko'rsatilgan (==, >=~ emas)
- [ ] `Procfile` da: `web: uvicorn main:app --host 0.0.0.0 --port $PORT`
- [ ] `railway.json` da `healthcheckPath: "/health"` bor
- [ ] `.gitignore` da `.env` fayli bor (haqiqiy tokenlar yuklanmasin)
- [ ] `sozlamalar/BOT_SOZLAMALARI.env` da haqiqiy tokenlar YO'Q (placeholder bor)

## 2. Environment Variables (Railway Dashboard)

- [ ] `BOT_TOKEN` — BotFather'dan olingan, placeholder emas
- [ ] `OPENAI_API_KEY` — Groq yoki OpenAI key, placeholder emas
- [ ] `ADMIN_CHAT_ID` — haqiqiy Telegram ID (raqam)
- [ ] `SYSTEM_PROMPT` — mijoz uchun maxsus prompt yozilgan
- [ ] `ADMIN_PANEL_USERNAME` — belgilangan (default: admin)
- [ ] `ADMIN_PANEL_PASSWORD` — kuchli parol (changeme123 emas!)
- [ ] `SECRET_KEY` — 32+ belgili tasodifiy matn
- [ ] `DATABASE_URL` — volume qo'shilgandan keyin: `sqlite:////app/data/bot.db`

## 3. Railway Volume

- [ ] Volume yaratildi ("+New" → "Volume")
- [ ] Mount path: `/app/data` (aniq shu)
- [ ] `DATABASE_URL=sqlite:////app/data/bot.db` Variable'ga kiritildi (4 ta slash!)

## 4. Domain va Webhook

- [ ] Railway domain generatsiya qilindi (`xxxx.railway.app`)
- [ ] Deploy loglarida `✅ Webhook o'rnatildi` ko'rinadi
- [ ] `/health` endpoint ishlaydi: `https://xxxx.railway.app/health` → `{"status":"ok"}`

## 5. Bot sinovi

- [ ] Telegramda `/start` yuborganda javob keladi
- [ ] Oddiy savol yuborganda AI javob beradi
- [ ] Admin panelga kirish ishlaydi: `https://xxxx.railway.app/admin/`
- [ ] Knowledge base yozuv qo'shish ishlaydi
- [ ] "operator" so'zi yozganda escalation ishlaydi va ADMIN_CHAT_ID ga xabar keladi

## 6. Xavfsizlik

- [ ] `ADMIN_PANEL_PASSWORD` kuchli (8+ belgi, aralash)
- [ ] `SECRET_KEY` tasodifiy va uzun
- [ ] `.env` fayli GitHub'da ko'rinmaydi

---

## Tez tekshirish buyruqlari

```bash
# Webhook holati
curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo

# Health check
curl https://sizning-bot.railway.app/health
```

## Keng tarqalgan xatolar

| Xato | Sabab | Yechim |
|---|---|---|
| "Unauthorized" | Token noto'g'ri yoki bekor qilingan | BotFather'dan yangi token oling |
| "Application startup failed" | Token bo'sh | Railway Variables'ni tekshiring |
| Ma'lumotlar yo'qoldi | Volume yo'q | `/app/data` ga Volume qo'shing |
| "/health" 503 qaytaradi | Bot konfiguratsiya xatosi | Railway loglarini tekshiring |
| Webhook ishlamaydi | Domain yo'q | Railway'da Generate Domain bosing |
