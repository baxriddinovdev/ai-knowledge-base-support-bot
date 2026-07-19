# 🔁 Yangi Mijoz Uchun Bot Yasash — Dasturchi Uchun

> Mijozga yangi bot yasashda faqat shu 5 qadamni bajaring.
> Kodga tegmang — faqat sozlamalar o'zgaradi.

---

## Dasturchi qiladigan ish (siz)

### Qadam 1 — Loyihani nusxalash
```bash
# GitHub'da "Use this template" yoki qo'lda nusxalash:
git clone https://github.com/SIZNING/ai-support-bot.git mijoz-nomi-bot
cd mijoz-nomi-bot
```

### Qadam 2 — .env faylini to'ldirish
`sozlamalar/BOT_SOZLAMALARI.env` faylini oching va 4 ta qiymatni to'ldiring:

```env
BOT_TOKEN=mijoz_bot_tokeni
OPENAI_API_KEY=mijoz_yoki_umumiy_api_key
ADMIN_CHAT_ID=mijoz_telegram_id
SYSTEM_PROMPT=Mijoz uchun maxsus prompt (quyida namunalar)
ADMIN_PANEL_USERNAME=admin
ADMIN_PANEL_PASSWORD=kuchli_parol
SECRET_KEY=tasodifiy_32_belgili_matn
```

Keyin shu qiymatlarni `.env` fayliga ko'chiring.

### Qadam 3 — Railway'ga deploy
1. GitHub'ga yangi repo yarating, push qiling
2. Railway'da "Deploy from GitHub" → reponi tanlang
3. Variables bo'limiga `.env` dagi qiymatlarni kiriting
4. Volume qo'shing → mount path: `/app/data`
5. `DATABASE_URL=sqlite:////app/data/bot.db` kiriting
6. Domain oling

### Qadam 4 — Knowledge base to'ldirish
1. `sozlamalar/namuna_mahsulotlar.csv` ni mijozga bering
2. Mijoz to'ldirib qaytaradi
3. Admin panelga kiring → Knowledge Base → CSV import

### Qadam 5 — Topshirish
1. Admin panel URL va loginni mijozga bering
2. `YANGI_MIJOZ_UCHUN.md` ni mijozga yuboring
3. Telegram'da bot ishlashini birga tekshiring

---

## Mijoz qiladigan ish

Mijozga quyidagilarni bering:
1. **Admin panel URL** — `https://xxxx.railway.app/admin/`
2. **Admin panel login/parol**
3. **`sozlamalar/namuna_mahsulotlar.csv`** fayli
4. **`sozlamalar/YANGI_MIJOZ_UCHUN.md`** fayli

Mijoz o'zi:
- CSV to'ldiradi va import qiladi
- System promptni tasdiqlaydi yoki o'zgartiradi
- Operatorga kelgan murojaatlarga javob beradi

---

## Tez sozlash uchun tayyor promptlar

### Restoran
```
Sen "[RESTORAN NOMI]" restoranining AI yordamchisisisan.
Menyu, narxlar, yetkazib berish va stol band qilish haqida javob ber.
O'zbek tilida, do'stona va qisqa yoz.
```

### Do'kon / Savdo
```
Sen "[DO'KON NOMI]" do'konining AI yordamchisisisan.
Mahsulotlar, narxlar, kafolat va yetkazib berish haqida aniq ma'lumot ber.
Bilmagan narsa so'ralsa "Operator bilan bog'laning" de.
O'zbek tilida javob ber.
```

### Klinika / Tibbiyot
```
Sen "[KLINIKA NOMI]" klinikasining AI qabulxona yordamchisisisan.
Shifokorlar, qabul vaqti va xizmat narxlari haqida ma'lumot ber.
Hech qachon diagnoz qo'yma — faqat yo'naltir.
O'zbek tilida javob ber.
```

### Kurs / Ta'lim
```
Sen "[KURS NOMI]" o'quv markazining AI yordamchisisisan.
Kurslar, narxlar, dars jadvali va ro'yxatdan o'tish haqida ma'lumot ber.
O'zbek tilida, qisqa va aniq yoz.
```

### Ta'mirlash / Xizmat
```
Sen "[KOMPANIYA NOMI]" xizmat ko'rsatish kompaniyasining AI yordamchisisisan.
Xizmatlar, narxlar, ish vaqti va murojaat qilish haqida javob ber.
Texnik tavsiya berishdan oldin "Ustamizga murojaat qiling" de.
O'zbek tilida javob ber.
```
