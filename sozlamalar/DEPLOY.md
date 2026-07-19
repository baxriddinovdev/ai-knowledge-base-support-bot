# 🚀 Botni Railway.app orqali Serverga Yuklash (Deploy)

Sotuvchi (dasturchi) sifatida siz ushbu qadamlarni bajarib, atigi **10-15 daqiqa** ichida loyihani istalgan yangi mijoz uchun serverga yuklab berishingiz mumkin. Bunga hech qanday terminal kodlari talab qilinmaydi.

## Qadam 1: Kodni GitHub ga joylash
1. O'zingizning GitHub hisobingizda yangi **Private** repozitoriya yarating.
2. Barcha kodlarni (ushbu papkadagi fayllarni) shu repozitoriyaga joylang (`.env` fayli va `data` papkasidan tashqari, ular `.gitignore` orqali saqlanadi).

## Qadam 2: Railway.app da loyiha yaratish
1. [Railway.app](https://railway.app/) saytiga kiring va GitHub orqali ro'yxatdan o'ting.
2. Yuqori o'ng burchakdagi **"New Project"** (Yangi loyiha) tugmasini bosing.
3. **"Deploy from GitHub repo"** ni tanlang va hozirgina yaratgan repozitoriyangizni tanlang.
4. "Deploy Now" (Hozir yuklash) tugmasini bosmang! Avval "Add Variables" (O'zgaruvchilar qo'shish) ni bosing.

## Qadam 3: O'zgaruvchilarni (Variables) sozlash
Loyihaga kirgach, **Variables** bo'limiga o'ting va quyidagi 2 ta majburiy o'zgaruvchini kiriting (boshqa hech narsa kerak emas):

| O'zgaruvchi nomi | Qiymati (Siz yozadigan narsa) | Nima uchun kerak? |
|-----------------|-----------------------------|------------------|
| `SECRET_KEY` | (O'zingiz o'ylab topgan uzun maxfiy so'z, masalan: `sotuvchi_maxfiy_kaliti_2024`) | Admin panel xavfsizligi va tokenlar shifrlanishi uchun |
| `DATABASE_URL` | `sqlite:///data/bot.db` | Ma'lumotlar bazasi qayerda saqlanishini ko'rsatish uchun |

> **Eslatma:** `BOT_TOKEN`, `AI_API_KEY`, `ADMIN_CHAT_ID` kabilarni BU YERGA Yozmang! Ularni mijoz o'zi Admin panel (Setup Wizard) orqali kiritadi. Sizning ishingiz faqat tizimni yoqib berish.

## Qadam 4: Doimiy Xotira (Volume) qo'shish
Bot o'chib yonganda ma'lumotlar (buyurtmalar, bazadagi tovarlar) o'chib ketmasligi uchun Doimiy xotira ulashingiz shart:
1. Railway da loyiha sozlamalarida **Settings** -> **Volumes** ga o'ting.
2. **New Volume** tugmasini bosing.
3. **Mount Path** joyiga aniq shu so'zni yozing: `/app/data`
4. Saqlashni bosing.

## Qadam 5: Domen ulash va Webhook
1. Railway **Settings** -> **Networking** bo'limiga o'ting.
2. **"Generate Domain"** (Domen yaratish) tugmasini bosing. Railway sizga tekin URL beradi (masalan: `mening-botim.up.railway.app`).
3. Shu berilgan URL ni nusxalab oling va **Variables** bo'limiga qaytib yana bitta o'zgaruvchi qo'shing:
   - Nomi: `RAILWAY_PUBLIC_DOMAIN`
   - Qiymati: `https://mening-botim.up.railway.app` (o'zingizga berilgan link).

## Qadam 6: Yakuniy tasdiq (Deploy)
1. Endi tizim o'zini avtomatik **Build** qiladi (taxminan 1-2 daqiqa ketadi).
2. Tizim yashil (✅ Success) rangga kirgandan so'ng, sizga berilgan linkka kiring: `https://...railway.app/admin/login`
3. Tayyor! Shu linkni va unga kirish login/parolini mijozga berasiz. U erdan buyog'i mijozning o'zi (Setup Wizard orqali) davom ettiradi.

---
**Tugatish xulosasi (Sotuvchi uchun):**  
Sizning ishingiz jami **3 bosqich, ~10 daqiqa** vaqt oladi: Repo tanlash, 3 ta Variable kiritish, va bitta Volume qo'shish. Kodga yoki server ichiga kirish shart emas!
