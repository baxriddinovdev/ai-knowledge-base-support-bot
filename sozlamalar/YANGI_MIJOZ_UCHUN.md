# Yangi mijoz uchun — sotuvchi checklist

> Bu hujjat **siz** (dasturchi/sotuvchi) uchun. Mijozga `sozlamalar/MIJOZ_UCHUN_QOLLANMA.md` bering.

---

## Oldin (bir marta)

- [ ] Git repoda `.env` yo'qligini tekshir (`.gitignore` da bo'lishi kerak)
- [ ] `sozlamalar/BOT_SOZLAMALARI.env` da haqiqiy token/key **yo'q** ekanini tekshir
- [ ] `_dev_tools/` papkasi shablonda qolsin (mijozga zarur emas, lekin sizga kerak)

---

## Har yangi mijoz uchun

### 1. Loyihani nusxalash

```bash
# Variant A: papka nusxasi
cp -r yangi-bot shabloni/ yangi-mijoz-acme/

# Variant B: Git clone
git clone <repo-url> yangi-mijoz-acme
cd yangi-mijoz-acme
```

### 2. Eski test ma'lumotlarini tozalash

```bash
python reset_template.py
# "ha" deb yozing
```

Bu barcha DB jadvallarini, token/API key, mahsulotlar, chatlar va `data/` ichidagi fayllarni o'chiradi.

### 3. Infra sozlamalar (.env yoki Railway)

`.env.example` → `.env` nusxalang. **Faqat infra** to'ldiring:

| O'zgaruvchi | Nima yoziladi |
|-------------|---------------|
| `ADMIN_PANEL_PASSWORD` | Kuchli parol |
| `SECRET_KEY` | 32+ belgili tasodifiy matn |
| `ENCRYPTION_KEY` | Fernet kalit (ixtiyoriy, lekin tavsiya) |
| `DATABASE_URL` | Lokal: `sqlite:///./data/bot.db` |

**Bo'sh qoldiring** (wizard to'ldiradi): `BOT_TOKEN`, `OPENAI_API_KEY`, `ADMIN_CHAT_ID`, `SYSTEM_PROMPT`

`REQUIRED_CHANNELS=` — bo'sh (majburiy obuna o'chirilgan holat)

### 4. Ishga tushirish

**Lokal:**
```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

**Railway:**
1. GitHub'ga push
2. Railway → Deploy from GitHub
3. Variables: faqat infra (yuqoridagi jadval)
4. Volume: mount `/app/data`, `DATABASE_URL=sqlite:////app/data/bot.db`
5. Generate Domain

### 5. Setup Wizard — mijoz bilan birga

Brauzerda oching: `http://127.0.0.1:8000/admin/wizard?step=1` (yoki Railway domain)

| Qadam | Mijozdan oling |
|-------|----------------|
| 1 | @BotFather token |
| 2 | Groq/OpenAI API key |
| 3 | Biznes nomi + system prompt |
| 4 | @userinfobot Telegram ID |

Tugagach: Telegram'da `/start` → bot javob berishi kerak.

### 6. Mahsulotlar (Knowledge Base)

Admin panel → Knowledge Base → CSV import yoki qo'lda qo'shish.  
Namuna: `sozlamalar/namuna_mahsulotlar.csv`

### 7. Mijozga topshirish

- [ ] `sozlamalar/MIJOZ_UCHUN_QOLLANMA.md` ni bering
- [ ] Admin panel login/parolni yozib bering
- [ ] Bot username va admin panel URL ni yozib bering

---

## Tekshiruv (sizning tomondan)

```bash
python reset_template.py          # tozalash
python -m uvicorn main:app ...    # server
python _dev_tools/admin_test.py   # wizard test
```

---

## Tez eslatma

| Vazifa | Buyruq / joy |
|--------|--------------|
| Sof shablon | `python reset_template.py` |
| Mijoz sozlash | `/admin/wizard` |
| Majburiy kanal yoqish | Admin → Bot Sozlamalari |
| To'liq tozalash + backup | Admin → Factory Reset |
