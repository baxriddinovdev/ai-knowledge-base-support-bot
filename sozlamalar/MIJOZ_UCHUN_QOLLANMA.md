# AI Bot Yordamchisi — Mijoz Uchun Qo'llanma

Tabriklaymiz! Siz AI bot xarid qildingiz. Ushbu bot sizning mijozlaringizga xizmat ko'rsatish, savollarga javob berish va buyurtmalarni qabul qilish uchun mo'ljallangan. 

Ushbu qo'llanma orqali botni qanday sozlash va boshqarishni oson o'rganib olasiz. Hech qanday dasturlash bilimi talab qilinmaydi!

## 1. Boshqaruv paneliga (Admin Panel) kirish
Barcha sozlamalar **Admin Panel** orqali boshqariladi. Dasturchi sizga bot ishlashi uchun maxsus havola (URL) bergan bo'lishi kerak (masalan: `https://sizning-botingiz.up.railway.app/admin`).

1. Brauzerda ushbu havolaga kiring.
2. Login sahifasida quyidagi ma'lumotlarni kiriting (agar dasturchi o'zgartirmagan bo'lsa):
   - **Login:** `admin`
   - **Parol:** `admin123` (Admin panel ichida `Bot Sozlamalari` orqali almashtirib oling).

---

## 2. Botni birinchi marta sozlash (Setup Wizard)
Botni birinchi marta ishga tushirganingizda (yoki token bo'lmaganda) tizim avtomatik ravishda **Sozlash Sehrgari (Setup Wizard)** ga yo'naltiradi. U yerdagi 4 ta oddiy qadam orqali botni to'liq ishga tushirasiz:

1. **Bot Tokeni:** Telegramda `@BotFather` orqali yangi bot yarating va u bergan tokenni kiriting.
2. **AI Provayder:** Groq (bepul va tez) yoki OpenAI/Gemini ni tanlab, tegishli API kalitini kiriting (qanday olish sehrgarning o'zida tushuntirilgan).
3. **Biznes ma'lumotlari:** Botingiz nomi va uning qanday rol o'ynashi kerakligini (system prompt) yozing. Tayyor namunalardan (do'kon, restoran va h.k.) birini tanlashingiz ham mumkin.
4. **Admin ID:** O'zingizning Telegram ID raqamingizni kiriting (buning uchun Telegramda `@userinfobot` ga yozing). Bu orqali bot buyurtma tushganda faqat sizga xabar beradi.

Shu 4 qadamdan so'ng, bot ishga tushadi!

---

## 3. Mahsulot va Xizmatlar haqida botga o'rgatish
Bot mijozlaringizga to'g'ri javob berishi uchun, unga ma'lumot berishingiz kerak. Buni **Knowledge Base (Ma'lumotlar bazasi)** bo'limi orqali qilasiz.

- Admin panelda **Knowledge Base** sahifasiga kiring.
- **Yangi qo'shish** tugmasi orqali bot yodlab olishi kerak bo'lgan ma'lumotlarni kiriting (masalan, "Dastavka narxi", "Ish vaqti", "Mahsulotlar ro'yxati va narxlari").
- **Katta hajmdagi faylni yuklash:** Agar sizda tovarlar Excel (CSV) faylida bo'lsa, `CSV Yuklash` orqali hammmasini birdan botga o'rgatishingiz mumkin.

*Bot kiritilgan ma'lumotlarni o'qiydi va mijoz savoliga eng to'g'ri javobni o'zi tuzib beradi.*

---

## 4. Buyurtmalarni qabul qilish va tasdiqlash
Mijoz bot ichida savdo qilib to'lov qilgach (to'lov chekini jo'natgach), bot u haqida sizga xabar (buyurtma haqida) yuboradi.

**Buyurtmalarni tekshirish:**
- Telegramdagi botingizga kirib **/admin** buyrug'ini yozsangiz ham qisqacha ma'lumot olasiz.
- Admin panelda **Buyurtmalar** bo'limiga kiring. Bu yerda barcha kelib tushgan buyurtmalar ro'yxati turadi.
- Siz mijoz yuborgan chek rasmini ko'rib, buyurtmani **Tasdiqlash** yoki **Bekor qilish** tugmalarini bosishingiz mumkin.
- Tasdiqlasangiz, mijozga "Buyurtmangiz tasdiqlandi" degan xabar boradi.

---

## 5. Mijozlarga reklama yoki e'lon yuborish (Broadcast)
Barcha botingizdan foydalangan mijozlarga bir vaqtda xabar yuborish imkoningiz bor:
1. Admin panelda **Xabar yuborish** bo'limiga o'ting.
2. Yubormoqchi bo'lgan matnni (yoki rasm/video) kiriting.
3. Yuborishni bosing! Xabar bot tarmog'idagi barcha foydalanuvchilarga bepul yetkazib beriladi.

---

## 6. Tez-tez so'raladigan savollar va Muammolarni hal qilish

**Savol: Nega bot to'xtab qoldi yoki javob bermayapti?**
**Javob:** Buning bir nechta sababi bo'lishi mumkin:
1. AI API kalitingizning limiti tugagan yoki noto'g'ri. Admin panelda `Bot Sozlamalari` ga kirib kalitni yangilang.
2. Bot tokenini o'zgartirib qo'ygansiz.

**Savol: Parolimni esdan chiqardim, nima qilay?**
**Javob:** Siz botni sotib olgan dasturchiga murojaat qiling. U yordam beradi.

**Muammo chiqqanda kimga murojaat qilish kerak?**
Botning ishlashi bilan bog'liq texnik xatoliklar yoki savollar paydo bo'lsa, o'z dasturchingizga (kimdan botni sotib olgan bo'lsangiz) murojaat qiling. Tizim avtomatik ravishda barcha xatolarni qayd etib boradi.
