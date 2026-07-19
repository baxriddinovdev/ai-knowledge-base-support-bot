# 🤖 AI Support Bot — Multi-Client Shablon

Telegram AI Support/Sales Bot. Ko'p mijozlarga sotish uchun shablon sifatida tayyorlangan.  
Har yangi mijoz uchun faqat sozlamalar o'zgaradi — kod o'zgarmaydi.

**Stack:** Python 3.11+ · aiogram 3.7 · FastAPI · SQLite/PostgreSQL · Groq AI (bepul)

---

## 📁 Loyiha strukturasi

```
project/
├── bot/              ← Telegram handler'lar (O'ZGARMAYDI)
├── database/         ← DB modellari va CRUD (O'ZGARMAYDI)
├── services/         ← AI va RAG xizmatlari (O'ZGARMAYDI)
├── admin/            ← Web admin panel (O'ZGARMAYDI)
├── sozlamalar/       ← Har mijoz uchun to'ldiriladi ⭐
│   ├── BOT_SOZLAMALARI.env     ← 4 ta qiymat to'ldirish kerak
│   ├── namuna_mahsulotlar.csv  ← Mijozga berish uchun namuna
│   ├── YANGI_MIJOZ_UCHUN.md    ← Mijoz uchun qo'llanma
│   └── YANGI_BOT_YASASH.md     ← Dasturchi uchun qo'llanma
├── .env              ← Haqiqiy tokenlar (GitHub'ga YUKLANMAYDI)
├── .env.example      ← Shablon (GitHub'ga yuklanadi)
├── config.py         ← Sozlamalar o'qiladi (O'ZGARMAYDI)
├── main.py           ← Kirish nuqtasi (O'ZGARMAYDI)
├── requirements.txt
├── Procfile
└── railway.json
```

---

## 👨‍💻 MEN (DASTURCHI) QILADIGAN ISH

Yangi mijoz uchun yangi bot yasashda:

### 1. Loyihani nusxalash
```bash
git clone https://github.com/SIZNING/ai-support-bot.git mijoz-nomi-bot
cd mijoz-nomi-bot
```

### 2. Sozlamalarni to'ldirish
`sozlamalar/BOT_SOZLAMALARI.env` faylini oching, 4 ta qiymatni to'ldiring,  
keyin `.env` fayliga ko'chiring.

### 3. GitHub'ga yuklash
```bash
git init
git add .
git commit -m "Mijoz: [Kompaniya nomi]"
git remote add origin https://github.com/SIZNING/yangi-repo.git
git push -u origin main
```

### 4. Railway'ga deploy
1. [railway.app](https://railway.app) → "New Project" → "Deploy from GitHub"
2. Reponi tanlang
3. **Variables** bo'limiga `.env` dagi qiymatlarni kiriting
4. **Volume** qo'shing: mount path `/app/data`
5. `DATABASE_URL=sqlite:////app/data/bot.db` kiriting
6. **Domain** oling → webhook avtomatik o'rnatiladi

### 5. Mijozga topshirish
- Admin panel URL va loginni bering
- `sozlamalar/YANGI_MIJOZ_UCHUN.md` ni yuboring
- `sozlamalar/namuna_mahsulotlar.csv` ni yuboring

---

## 👤 MIJOZ QILADIGAN ISH

Dasturchi hamma narsani sozlab bergandan keyin mijoz o'zi:

### 1. Admin panelga kirish
```
https://sizning-bot.railway.app/admin/
```
Login va parolni dasturchi beradi.

### 2. Mahsulotlarni yuklash
- "Knowledge Base" → "CSV orqali import"
- `namuna_mahsulotlar.csv` faylini Excel/Google Sheets da to'ldiradi
- Yuklab import qiladi

### 3. System promptni tasdiqlash
- "Sozlamalar" bo'limida bot haqidagi matnni ko'radi
- Kerak bo'lsa o'zgartiradi

### 4. Ishlashini sinab ko'rish
- Telegramda botiga yozadi
- Savollar to'g'ri javob berishini tekshiradi

### 5. Operatorga kelgan murojaatlar
- "Murojаatlar" bo'limida foydalanuvchilar so'rovlarini ko'radi
- Javob beradi → bot foydalanuvchiga avtomatik yetkazadi

---

## 🖥️ Local ishga tushirish (test uchun)

```bash
# 1. Virtual muhit
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux/Mac

# 2. Kutubxonalar
pip install -r requirements.txt

# 3. .env faylini to'ldirish
copy .env.example .env
# .env ni oching va qiymatlarni kiriting

# 4. Ishga tushirish
python main.py
```

Admin panel: `http://localhost:8000/admin/`  
Login: `.env` dagi `ADMIN_PANEL_USERNAME` / `ADMIN_PANEL_PASSWORD`

---

## ⚙️ Konfiguratsiya xatolarini tushunish

Bot ishga tushganda konsolda xatolar ko'rinsa:

```
❌ BOT_TOKEN to'ldirilmagan.
   → Telegram'da @BotFather ga /newbot yuboring.
   → .env da: BOT_TOKEN=1234567890:ABCdef...
```

Bu xatolarni hal qiling va botni qayta ishga tushiring.

---

## 🗄️ Ma'lumotlar bazasi

**SQLite (default):** Railway'da Volume kerak!
```
DATABASE_URL=sqlite:////app/data/bot.db   # 4 ta slash!
```

**PostgreSQL (tavsiya, ishonchli):**
Railway → "+ New" → "Database" → "PostgreSQL" → bog'lang, tamom.

---

## 📊 Jadvallar

| Jadval | Maqsad |
|---|---|
| `conversations` | Foydalanuvchi suhbat tarixi |
| `knowledge_base` | Mahsulot/xizmat ma'lumotlari |
| `escalations` | Operatorga uzatilgan murojаatlar |
| `admin_settings` | System prompt va sozlamalar |
