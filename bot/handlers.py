"""
bot/handlers.py — All Telegram message handlers.

Yangi funksiyalar:
  - /admin   — admin statistika (faqat ADMIN_CHAT_ID uchun)
  - Required channel subscription tekshiruvi
  - Broadcast yuborish logikasi
  - Meta-savol filtri (KB qidiruvini o'tkazib yuborish)
  - Fuzzy escalation (xato yozilgan admin/operator so'zlari)
  - Erkin matndan miqdor aniqlash ("nechta kerak?" konteksti)
"""

import os
import re
import logging
import asyncio
from pathlib import Path
from datetime import date, datetime

from aiogram import Router, F, Bot
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, PhotoSize
from aiogram.fsm.context import FSMContext

from config import (
    ADMIN_CHAT_ID, ESCALATION_KEYWORDS, PAYMENT_DETAILS,
    REQUIRED_CHANNELS, RAILWAY_PUBLIC_DOMAIN,
)
from database.db import get_sync_session
from database import crud
from database.models import EscalationStatus, OrderStatus
from services.ai_provider import generate_response
from services.rag_service import get_relevant_context, is_meta_query
from bot.keyboards import (
    get_main_menu_keyboard,
    get_escalation_keyboard,
    get_cancel_order_keyboard,
    get_subscribe_keyboard,
    remove_keyboard,
)
from bot.states import UserStates, OrderStates

logger = logging.getLogger(__name__)
router = Router()

PHOTOS_DIR = Path("data/payment_photos")
PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

# AI so'rovlarini cheklash — bir vaqtda max 10 ta so'rov (provayder rate limit)
AI_SEMAPHORE = asyncio.Semaphore(10)


# ─── Majburiy kanal tekshiruvi ────────────────────────────────────────────────

def _get_required_channels() -> list[str]:
    """
    Majburiy kanallarni oladi:
    1. Avval bazadan o'qiydi (admin paneldan o'zgartiriladi)
    2. Bazada yo'q bo'lsa .env dagi REQUIRED_CHANNELS ishlatiladi
    """
    try:
        with get_sync_session() as db:
            raw = crud.get_setting(db, "required_channels", "")
            if raw.strip():
                channels = []
                for c in raw.split(","):
                    c = c.strip()
                    if not c:
                        continue
                    # Agar link kiritilgan bo'lsa, @ formatga o'tkazish
                    if "t.me/" in c:
                        c = "@" + c.split("t.me/")[-1].strip("/")
                    elif not c.startswith("@") and not c.startswith("-100"):
                        c = "@" + c
                    channels.append(c)
                return channels
    except Exception as e:
        logger.warning(f"Bazadan kanallar olishda xato: {e}")
    # Fallback: .env dan
    return REQUIRED_CHANNELS


async def _check_subscriptions(bot: Bot, user_id: int) -> list[str]:
    """
    Checks if user is subscribed to required channels.
    Kanallar bazadan (admin paneldan o'rnatiladi) yoki .env dan olinadi.
    Returns: a'zo bo'lmagan kanallar ro'yxati (bo'sh list = hammaga a'zo)
    """
    channels = _get_required_channels()
    if not channels:
        return []  # Majburiy kanal yo'q — o'tkazib yuborish

    not_subscribed = []
    for channel in channels:
        try:
            member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status in ("left", "kicked", "banned"):
                not_subscribed.append(channel)
        except Exception as e:
            logger.warning(f"Kanal tekshirishda xato ({channel}): {e}")
            # Xato bo'lsa — kanalga a'zo emas deb hisoblaymiz
            not_subscribed.append(channel)
    return not_subscribed


async def _require_subscription(message: Message, bot: Bot) -> bool:
    """
    True  → foydalanuvchi barcha kanallarga a'zo, davom etish mumkin.
    False → a'zo emas, kanal tugmalari yuborildi, to'xtatish kerak.
    """
    not_sub = await _check_subscriptions(bot, message.from_user.id)
    if not not_sub:
        return True
    await message.answer(
        "📢 <b>Botdan foydalanish uchun</b> quyidagi kanal(lar)ga a'zo bo'ling:",
        parse_mode="HTML",
        reply_markup=get_subscribe_keyboard(not_sub),
    )
    return False


# ─── Helper functions ────────────────────────────────────────────────────

def _check_escalation_keywords(text: str) -> bool:
    lower = text.lower().strip()
    # Standard keyword check
    if any(kw.lower() in lower for kw in ESCALATION_KEYWORDS):
        return True
    # Fuzzy tekshiruv: qisqa xabar (1-3 so'z) va admin/operator so'zlariga o'xshashlik
    words = lower.split()
    if 1 <= len(words) <= 3:
        fuzzy_roots = ["admin", "operat", "damin", "damim", "admn", "adim"]
        for w in words:
            for root in fuzzy_roots:
                # Levenshtein emas, oddiy substring yaqinlik
                if root in w or w in root or _levenshtein(w, root) <= 2:
                    logger.debug(f"Fuzzy escalation aniqlandi: '{w}' ~ '{root}'")
                    return True
    return False


def _levenshtein(s1: str, s2: str) -> int:
    """Calculates Levenshtein distance between two words (fuzzy matching uchun)."""
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if not s2:
        return len(s1)
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]


async def _notify_admin(bot: Bot, user_id: int, user_message: str, escalation_id: int) -> None:
    if not ADMIN_CHAT_ID:
        return
    try:
        await bot.send_message(
            chat_id=int(ADMIN_CHAT_ID),
            text=(
                f"🔔 <b>Yangi operator so'rovi!</b>\n\n"
                f"👤 User ID: <code>{user_id}</code>\n"
                f"💬 Xabar: {user_message[:500]}\n"
                f"🆔 Escalation: {escalation_id}\n\n"
                f"Javob: <code>/reply {user_id} Javobingiz...</code>"
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Admin xabari xatosi: {e}")


async def _handle_escalation(message: Message, bot: Bot, user_id: int, user_message: str, state: FSMContext) -> None:
    """Sets user to operator message writing state."""
    try:
        await state.set_state(UserStates.waiting_for_operator_message)
        await message.answer(
            "✍️ <b>Xabaringizni yozing, men operatorga yetkazaman.</b>",
            parse_mode="HTML",
            reply_markup=get_cancel_order_keyboard(),
        )
    except Exception as e:
        logger.error(f"Escalation xatosi: {e}", exc_info=True)
        await message.answer("Texnik muammo. Qaytadan urinib ko'ring.")


# ─── /start ───────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot, state: FSMContext) -> None:
    try:
        if not await _require_subscription(message, bot):
            return
        await state.clear()
        name = message.from_user.first_name or "Foydalanuvchi"
        await message.answer(
            f"👋 Salom, <b>{name}</b>!\n\n"
            "Men AI yordamchiman. Savol bering yoki buyurtma bering.\n\n"
            "📝 <b>Imkoniyatlar:</b>\n"
            "• Savollarga javob\n• Buyurtma qabul\n• Operator bilan bog'lanish",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(),
        )
        logger.info(f"Start: user_id={message.from_user.id} ({name})")
    except Exception as e:
        logger.error(f"/start xatosi: {e}", exc_info=True)
        await message.answer("Xato. /start ni qayta yuboring.")


# ─── /help ────────────────────────────────────────────────────────────────────

@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    try:
        await message.answer(
            "📌 <b>Buyruqlar:</b>\n"
            "/start — Qayta boshlash\n"
            "/clear — Suhbat tarixini tozalash\n"
            "/help — Yordam",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"/help xatosi: {e}", exc_info=True)


# ─── /clear ───────────────────────────────────────────────────────────────────

@router.message(Command("clear"))
async def cmd_clear(message: Message, state: FSMContext) -> None:
    try:
        with get_sync_session() as db:
            count = crud.clear_conversation_history(db, message.from_user.id)
        await state.clear()
        await message.answer(
            f"✅ Suhbat tarixi tozalandi ({count} ta xabar).",
            reply_markup=get_main_menu_keyboard(),
        )
    except Exception as e:
        logger.error(f"/clear xatosi: {e}", exc_info=True)
        await message.answer("Xato. Qaytadan urinib ko'ring.")


# ─── /admin — statistika (faqat ADMIN_CHAT_ID) ───────────────────────────────

@router.message(Command("admin"))
async def cmd_admin_stats(message: Message) -> None:
    """
    /admin buyrug'i — faqat admin va superadmin uchun statistika.
    Boshqa foydalanuvchilar uchun hech narsa ko'rsatilmaydi.
    """
    user_id_str = str(message.from_user.id)
    from config import SUPERADMIN_ID, ADMIN_CHAT_ID, RAILWAY_PUBLIC_DOMAIN, SECRET_KEY
    
    role = None
    if SUPERADMIN_ID and user_id_str == SUPERADMIN_ID:
        role = "superadmin"
    elif ADMIN_CHAT_ID and user_id_str == ADMIN_CHAT_ID:
        role = "client"
        
    if not role:
        return

    try:
        with get_sync_session() as db:
            total_users = len(crud.get_all_users(db))
            today_users = crud.get_today_new_users_count(db)
            total_orders = len(crud.get_orders_by_status(db))
            pending_orders = len(crud.get_orders_by_status(db, OrderStatus.kutilmoqda))
            pending_esc = len(crud.get_escalations_by_status(db, EscalationStatus.pending))

        import jwt
        from datetime import datetime, timedelta
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
        
        token = jwt.encode({
            "sub": "Mijoz" if role == "client" else "Dasturchi",
            "role": role,
            "exp": datetime.utcnow() + timedelta(minutes=60)
        }, SECRET_KEY, algorithm="HS256")

        if RAILWAY_PUBLIC_DOMAIN:
            base_url = f"https://{RAILWAY_PUBLIC_DOMAIN}"
        else:
            base_url = "http://127.0.0.1:8000"
            
        from time import time
        auth_url = f"{base_url}/admin/auth?token={token}&v={int(time())}"

        if role == "superadmin":
            if auth_url.startswith("https://"):
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🛠 Admin panel (Web App)", web_app=WebAppInfo(url=auth_url))],
                    [InlineKeyboardButton(text="🌍 Admin panel (Brauzerda)", url=auth_url)]
                ])
            else:
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🌍 Admin panel (Brauzerda)", url=auth_url)]
                ])
        else:
            if auth_url.startswith("https://"):
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📱 Admin panel", web_app=WebAppInfo(url=auth_url))]
                ])
            else:
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🌍 Admin panel (Brauzerda)", url=auth_url)]
                ])

        await message.answer(
            f"📊 <b>Bot statistikasi</b>\n\n"
            f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
            f"🆕 Bugun yangi: <b>{today_users}</b>\n\n"
            f"🛒 Jami buyurtmalar: <b>{total_orders}</b>\n"
            f"⏳ Kutilmoqda: <b>{pending_orders}</b>\n\n"
            f"🔔 Kutilayotgan murojаatlar: <b>{pending_esc}</b>\n\n"
            f"🔑 Rolingiz: <b>{role.capitalize()}</b>",
            parse_mode="HTML",
            reply_markup=kb
        )
    except Exception as e:
        logger.error(f"/admin stats xatosi: {e}", exc_info=True)
        await message.answer("Statisticsni olishda xato.")


# ─── /reply, /tasdiqla, /radet (admin buyruqlari) ────────────────────────────

@router.message(Command("reply"))
async def cmd_reply(message: Message, bot: Bot) -> None:
    try:
        if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
            logger.warning(f"Ruxsatsiz /reply: user_id={message.from_user.id}")
            await message.answer("⛔ Bu buyruq faqat administrator uchun.")
            return
        if not message.text:
            await message.answer("Format: <code>/reply USER_ID Matn</code>", parse_mode="HTML")
            return
        parts = message.text.split(maxsplit=2)
        if len(parts) < 3:
            await message.answer("Format: <code>/reply USER_ID Matn</code>", parse_mode="HTML")
            return
        try:
            uid = int(parts[1])
        except ValueError:
            await message.answer("❌ User ID raqam bo'lishi kerak.")
            return
        reply_text = parts[2].strip()
        try:
            await bot.send_message(
                chat_id=uid,
                text=f"👤 <b>Operator javobi:</b>\n\n{reply_text}",
                parse_mode="HTML",
                reply_markup=get_main_menu_keyboard(),
            )
        except Exception as e:
            await message.answer(f"❌ Yuborib bo'lmadi: {e}")
            return
        with get_sync_session() as db:
            esc = crud.get_pending_escalation_for_user(db, uid)
            if esc:
                crud.update_escalation_reply(db, esc.id, reply_text)
        await message.answer(f"✅ {uid}'ga javob yuborildi.")
    except Exception as e:
        logger.error(f"/reply xatosi: {e}", exc_info=True)
        await message.answer("Xato.")


@router.message(Command("tasdiqla"))
async def cmd_tasdiqla(message: Message, bot: Bot) -> None:
    try:
        # ADMIN TEKSHIRUVI
        if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
            logger.warning(f"Ruxsatsiz /tasdiqla urinishi: user_id={message.from_user.id}")
            await message.answer("⛔ Bu buyruq faqat administrator uchun.")
            return
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("Format: <code>/tasdiqla BUYURTMA_ID</code>", parse_mode="HTML")
            return
        try:
            order_id = int(parts[1])
        except ValueError:
            await message.answer("❌ Buyurtma ID raqam bo'lishi kerak.")
            return
        with get_sync_session() as db:
            order = crud.update_order_status(db, order_id, OrderStatus.tasdiqlandi)
        if not order:
            await message.answer(f"❌ Buyurtma #{order_id} topilmadi.")
            return
        try:
            await bot.send_message(
                chat_id=order.user_id,
                text=f"✅ <b>To'lovingiz tasdiqlandi!</b>\n\n📦 Buyurtma #{order.id}: {order.mahsulot_nomi}\nMiqdor: {order.miqdor} dona\n\nRahmat!",
                parse_mode="HTML",
                reply_markup=get_main_menu_keyboard(),
            )
        except Exception as e:
            logger.error(f"Mijozga xabar xatosi: {e}")
        await message.answer(f"✅ Buyurtma #{order_id} tasdiqlandi.")
    except Exception as e:
        logger.error(f"/tasdiqla xatosi: {e}", exc_info=True)
        await message.answer("Xato yuz berdi.")


@router.message(Command("radet"))
async def cmd_radet(message: Message, bot: Bot) -> None:
    try:
        # ADMIN TEKSHIRUVI
        if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
            logger.warning(f"Ruxsatsiz /radet urinishi: user_id={message.from_user.id}")
            await message.answer("⛔ Bu buyruq faqat administrator uchun.")
            return
        parts = message.text.split(maxsplit=2)
        if len(parts) < 2:
            await message.answer("Format: <code>/radet BUYURTMA_ID [sabab]</code>", parse_mode="HTML")
            return
        try:
            order_id = int(parts[1])
        except ValueError:
            await message.answer("❌ Buyurtma ID raqam bo'lishi kerak.")
            return
        sabab = parts[2].strip() if len(parts) > 2 else ""
        with get_sync_session() as db:
            order = crud.update_order_status(db, order_id, OrderStatus.rad_etildi, admin_note=sabab)
        if not order:
            await message.answer(f"❌ Buyurtma #{order_id} topilmadi.")
            return
        matn = f"❌ <b>To'lovingiz tasdiqlanmadi.</b>\n\n📦 Buyurtma #{order.id}: {order.mahsulot_nomi}\n"
        if sabab:
            matn += f"\n📝 Reason: {sabab}\n"
        matn += "\nOperator bilan bog'laning."
        try:
            await bot.send_message(chat_id=order.user_id, text=matn, parse_mode="HTML", reply_markup=get_main_menu_keyboard())
        except Exception as e:
            logger.error(f"Mijozga xabar xatosi: {e}")
        await message.answer(f"✅ Buyurtma #{order_id} rad etildi.")
    except Exception as e:
        logger.error(f"/radet xatosi: {e}", exc_info=True)
        await message.answer("Xato yuz berdi.")

@router.message(Command("block"))
async def cmd_block(message: Message, bot: Bot) -> None:
    try:
        if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
            await message.answer("⛔ Bu buyruq faqat administrator uchun.")
            return
        parts = message.text.split(maxsplit=2)
        if len(parts) < 2:
            await message.answer("Format: <code>/block USER_ID [sabab]</code>", parse_mode="HTML")
            return
        try:
            target_id = int(parts[1])
        except ValueError:
            await message.answer("❌ User ID raqam bo'lishi kerak.")
            return
        reason = parts[2].strip() if len(parts) > 2 else "Admin tomonidan"
        with get_sync_session() as db:
            success = crud.block_user(db, target_id, blocked_by=str(message.from_user.id), reason=reason)
        if success:
            logger.info(f"User {target_id} blocked by {message.from_user.id}. Reason: {reason}")
            await message.answer(f"✅ Foydalanuvchi {target_id} bloklandi.")
        else:
            await message.answer("❌ Xato yuz berdi (yoki allaqachon bloklangan).")
    except Exception as e:
        logger.error(f"/block xatosi: {e}", exc_info=True)
        await message.answer("Xato yuz berdi.")

@router.message(Command("unblock"))
async def cmd_unblock(message: Message, bot: Bot) -> None:
    try:
        if not ADMIN_CHAT_ID or str(message.from_user.id) != str(ADMIN_CHAT_ID):
            await message.answer("⛔ Bu buyruq faqat administrator uchun.")
            return
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("Format: <code>/unblock USER_ID</code>", parse_mode="HTML")
            return
        try:
            target_id = int(parts[1])
        except ValueError:
            await message.answer("❌ User ID raqam bo'lishi kerak.")
            return
        with get_sync_session() as db:
            success = crud.unblock_user(db, target_id)
        if success:
            logger.info(f"User {target_id} unblocked by {message.from_user.id}.")
            await message.answer(f"✅ Foydalanuvchi {target_id} blokdan chiqarildi.")
            try:
                await bot.send_message(
                    chat_id=target_id,
                    text="✅ Siz blokdan chiqarildingiz. Endi AI bilan suhbat ham ishlaydi.",
                    reply_markup=get_main_menu_keyboard()
                )
            except Exception:
                pass
        else:
            await message.answer("❌ Foydalanuvchi bloklanmagan yoki xato yuz berdi.")
    except Exception as e:
        logger.error(f"/unblock xatosi: {e}", exc_info=True)
        await message.answer("Xato yuz berdi.")

@router.callback_query(F.data.startswith("order_yes_"))
async def cb_order_yes(callback: CallbackQuery, bot: Bot):
    from config import SUPERADMIN_ID, ADMIN_CHAT_ID
    if str(callback.from_user.id) not in (str(ADMIN_CHAT_ID), str(SUPERADMIN_ID)):
        return await callback.answer("Sizga ruxsat yo'q!", show_alert=True)
    
    order_id = int(callback.data.split("_")[2])
    with get_sync_session() as db:
        order = crud.update_order_status(db, order_id, OrderStatus.tasdiqlandi)
    
    if not order:
        return await callback.answer("Buyurtma topilmadi!", show_alert=True)
        
    try:
        await bot.send_message(
            chat_id=order.user_id,
            text=f"✅ <b>To'lovingiz tasdiqlandi!</b>\n\n📦 Buyurtma #{order.id}: {order.mahsulot_nomi}\nMiqdor: {order.miqdor} dona\n\nRahmat!",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(),
        )
    except Exception:
        pass
        
    await callback.message.edit_caption(caption=f"✅ Buyurtma #{order_id} TASDIQLANDI.")
    await callback.answer("Tasdiqlandi!")

@router.callback_query(F.data.startswith("order_no_"))
async def cb_order_no(callback: CallbackQuery, bot: Bot):
    from config import SUPERADMIN_ID, ADMIN_CHAT_ID
    if str(callback.from_user.id) not in (str(ADMIN_CHAT_ID), str(SUPERADMIN_ID)):
        return await callback.answer("Sizga ruxsat yo'q!", show_alert=True)
    
    order_id = int(callback.data.split("_")[2])
    with get_sync_session() as db:
        order = crud.update_order_status(db, order_id, OrderStatus.rad_etildi, "Admin tomonidan rad etildi")
        
    if not order:
        return await callback.answer("Buyurtma topilmadi!", show_alert=True)
        
    try:
        await bot.send_message(
            chat_id=order.user_id,
            text=f"❌ <b>To'lovingiz tasdiqlanmadi.</b>\n\n📦 Buyurtma #{order.id}: {order.mahsulot_nomi}\n\nOperator bilan bog'laning.",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(),
        )
    except Exception:
        pass
        
    await callback.message.edit_caption(caption=f"❌ Buyurtma #{order_id} RAD ETILDI.")
    await callback.answer("Rad etildi!")


# ─── Callback: kanal a'zoligi tekshiruvi ─────────────────────────────────────

@router.callback_query(F.data == "check_subscription")
async def callback_check_subscription(callback: CallbackQuery, bot: Bot):
    """'A'zo bo'ldim' tugmasi bosilganda."""
    not_sub = await _check_subscriptions(bot, callback.from_user.id)
    if not not_sub:
        await callback.message.delete()
        await callback.message.answer(
            "✅ <b>Rahmat! A'zolik tasdiqlandi.</b>\n"
            "Botdan foydalanishingiz mumkin. /start ni bosing.",
            parse_mode="HTML"
        )
    else:
        try:
            await callback.message.edit_text(
                "📢 <b>Hali ham barcha kanallarga a'zo bo'lmadingiz!</b>\n"
                "Iltimos, quyidagi kanal(lar)ga a'zo bo'ling:",
                parse_mode="HTML",
                reply_markup=get_subscribe_keyboard(not_sub),
            )
        except Exception:
            # Agar tekst o'zgarmasa TelegramBadRequest beradi, uni ushlaymiz
            pass
        await callback.answer("Hali a'zo bo'lmadingiz!", show_alert=True)


# ─── Callback: escalate / continue_with_ai ────────────────────────────────────

@router.callback_query(F.data == "escalate_to_operator")
async def callback_escalate(callback: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    try:
        await callback.answer()
        user_id = callback.from_user.id
        with get_sync_session() as db:
            history = crud.get_conversation_history(db, user_id)
        last_msg = next((m["content"] for m in reversed(history) if m["role"] == "user"), "Operator so'radi.")
        await _handle_escalation(callback.message, bot, user_id, last_msg, state)
    except Exception as e:
        logger.error(f"escalate callback: {e}", exc_info=True)
        await callback.answer("Xato.", show_alert=True)


@router.callback_query(F.data == "continue_with_ai")
async def callback_continue_ai(callback: CallbackQuery, state: FSMContext) -> None:
    try:
        await callback.answer()
        await state.set_state(UserStates.chatting)
        await callback.message.answer("🤖 Davom etamiz.", reply_markup=get_main_menu_keyboard())
    except Exception as e:
        logger.error(f"continue_with_ai: {e}", exc_info=True)


# ─── Reply keyboard tugmalari ────────────────────────────────────────────────

@router.message(F.text == "👤 Operator bilan bog'lanish")
async def button_escalate(message: Message, bot: Bot, state: FSMContext) -> None:
    try:
        await _handle_escalation(message, bot, message.from_user.id, "Operator so'radi.", state)
    except Exception as e:
        logger.error(f"button_escalate: {e}", exc_info=True)


@router.message(F.text == "🔄 Suhbatni tozalash")
async def button_clear(message: Message, state: FSMContext) -> None:
    await cmd_clear(message, state)


# ─── Operatorga xabar yozish (FSM) ──────────────────────────────────────────

@router.message(UserStates.waiting_for_operator_message, F.text)
async def handle_operator_message(message: Message, bot: Bot, state: FSMContext) -> None:
    """Foydalanuvchi operatorga xabar yozganda — escalation yaratib, state ni tozalaydi."""
    try:
        user_text = message.text.strip()
        if user_text == "❌ Cancel":
            await state.clear()
            await message.answer("Bekor qilindi.", reply_markup=get_main_menu_keyboard())
            return
        if not user_text:
            await message.answer("Iltimos, xabar matnini yozing.")
            return

        user_id = message.from_user.id
        # Escalation yaratish
        with get_sync_session() as db:
            esc = crud.create_escalation(db=db, user_id=user_id, user_message=user_text)

        # Adminga xabar yuborish
        asyncio.create_task(_notify_admin(bot, user_id, user_text, esc.id))

        # Foydalanuvchiga tasdiqlash
        await message.answer(
            "✅ <b>Xabaringiz operatorga yetkazildi!</b>\n"
            "Tez orada javob beriladi.",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(),
        )

        # STATE DARHOL TOZALANADI — foydalanuvchi endi AI bilan gaplasha oladi
        await state.clear()
        logger.info(f"Operator xabari qabul qilindi: user_id={user_id}, esc_id={esc.id}")

    except Exception as e:
        logger.error(f"handle_operator_message xatosi: {e}", exc_info=True)
        await state.clear()
        await message.answer("Xato yuz berdi. Qaytadan urinib ko'ring.", reply_markup=get_main_menu_keyboard())


# ─── Buyurtma jarayoni (FSM) ─────────────────────────────────────────────────

@router.message(F.text == "🛒 Buyurtma berish")
async def start_order(message: Message, bot: Bot, state: FSMContext) -> None:
    if not await _require_subscription(message, bot):
        return
    await state.set_state(OrderStates.waiting_product)
    await message.answer(
        "🛒 <b>Buyurtma berish</b>\n\nQaysi mahsulotni olmoqchisiz?",
        parse_mode="HTML",
        reply_markup=get_cancel_order_keyboard(),
    )


@router.message(OrderStates.waiting_product, F.text)
async def order_product_received(message: Message, state: FSMContext) -> None:
    if message.text == "❌ Cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu_keyboard())
        return
    await state.update_data(mahsulot_nomi=message.text.strip())
    await state.set_state(OrderStates.waiting_quantity)
    await message.answer(f"✅ <b>{message.text}</b>\n\nNechta? (raqam)", parse_mode="HTML", reply_markup=get_cancel_order_keyboard())


@router.message(OrderStates.waiting_quantity, F.text)
async def order_quantity_received(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.text == "❌ Cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu_keyboard())
        return
    try:
        miqdor = int(message.text.strip())
        if miqdor < 1 or miqdor > 999:
            raise ValueError
    except ValueError:
        await message.answer("❌ 1-999 orasida raqam kiriting.")
        return
    
    await state.update_data(miqdor=miqdor)
    await state.set_state(OrderStates.waiting_for_phone)
    from bot.keyboards import get_phone_keyboard
    await message.answer(
        "📱 Buyurtmangizni tasdiqlash uchun telefon raqamingizni yuboring (masalan: +998901234567)\n"
        "Yoki pastdagi tugmani bosib raqamingizni ulashing.",
        reply_markup=get_phone_keyboard()
    )


@router.message(OrderStates.waiting_for_phone)
async def order_phone_received(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.text == "❌ Cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu_keyboard())
        return
        
    phone_number = None
    if message.contact:
        phone_number = message.contact.phone_number
    elif message.text:
        # Oddiy validatsiya (raqamlar va kamida 9 ta belgi)
        import re
        text_phone = message.text.strip()
        digits = re.sub(r'\D', '', text_phone)
        if len(digits) >= 9:
            phone_number = text_phone
        else:
            await message.answer("❌ Noto'g'ri format. Iltimos, to'g'ri telefon raqam kiriting yoki tugmadan foydalaning.")
            return
    else:
        await message.answer("❌ Iltimos, telefon raqam yuboring.")
        return

    data = await state.get_data()
    mahsulot_nomi = data.get("mahsulot_nomi", "")
    miqdor = data.get("miqdor", 1)
    user_id = message.from_user.id
    
    with get_sync_session() as db:
        order = crud.create_order(db=db, user_id=user_id, mahsulot_nomi=mahsulot_nomi, miqdor=miqdor, phone_number=phone_number)
        
    await state.update_data(order_id=order.id)
    await state.set_state(OrderStates.waiting_payment)
    await message.answer(
        f"📦 <b>Buyurtma #{order.id} qabul qilindi!</b>\n\n"
        f"📌 {mahsulot_nomi} — {miqdor} dona\n"
        f"📱 Telefon: {phone_number}\n\n"
        f"💳 <b>To'lov:</b>\n{PAYMENT_DETAILS}\n\n"
        f"To'lovdan so'ng <b>chek rasmini</b> yuboring.",
        parse_mode="HTML",
        reply_markup=get_cancel_order_keyboard(),
    )
    if ADMIN_CHAT_ID:
        try:
            await bot.send_message(int(ADMIN_CHAT_ID), f"🛒 Yangi buyurtma #{order.id}: {mahsulot_nomi} x{miqdor}\n📱 Telefon: {phone_number}\n👤 user_id={user_id}", parse_mode="HTML")
        except Exception:
            pass


@router.message(OrderStates.waiting_payment, F.photo)
async def order_payment_photo(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    order_id = data.get("order_id")
    if not order_id:
        await state.clear()
        await message.answer("❌ Buyurtma topilmadi. /start yuboring.")
        return
    photo = message.photo[-1]
    photo_path = PHOTOS_DIR / f"order_{order_id}_{message.from_user.id}.jpg"
    file = await bot.get_file(photo.file_id)
    await bot.download_file(file.file_path, destination=str(photo_path))
    with get_sync_session() as db:
        order = crud.update_order_payment_photo(db=db, order_id=order_id, photo_path=str(photo_path))
    await state.clear()
    await message.answer(f"✅ <b>Chek qabul qilindi!</b>\n\nBuyurtma #{order_id}. Operator tekshirib tez orada javob beradi.", parse_mode="HTML", reply_markup=get_main_menu_keyboard())
    if ADMIN_CHAT_ID and order:
        try:
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            markup = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"order_yes_{order_id}"),
                    InlineKeyboardButton(text="❌ Rad etish", callback_data=f"order_no_{order_id}")
                ]
            ])
            await bot.send_photo(int(ADMIN_CHAT_ID), photo=photo.file_id,
                caption=f"💳 Buyurtma #{order_id} | user_id={message.from_user.id}\nIltimos, qaror qabul qiling:", 
                parse_mode="HTML", reply_markup=markup)
        except Exception:
            pass


@router.message(OrderStates.waiting_payment, F.text)
async def order_payment_text(message: Message, state: FSMContext) -> None:
    if message.text == "❌ Cancel":
        data = await state.get_data()
        if data.get("order_id"):
            with get_sync_session() as db:
                crud.update_order_status(db, data["order_id"], OrderStatus.rad_etildi, "Foydalanuvchi bekor qildi")
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu_keyboard())
        return
    await message.answer("📸 Iltimos, to'lov cheki <b>rasmini</b> yuboring.", parse_mode="HTML")


# ─── Main text handler ─────────────────────────────────────────────────────

@router.message(F.text)
async def handle_text_message(message: Message, bot: Bot, state: FSMContext) -> None:
    try:
        user_id = message.from_user.id
        user_text = message.text.strip()
        if not user_text:
            return

        # Channel check
        if not await _require_subscription(message, bot):
            return

        if _check_escalation_keywords(user_text):
            await _handle_escalation(message, bot, user_id, user_text, state)
            return

        # Eski waiting_for_operator holatidagi foydalanuvchilarni ham tozalash (legacy)
        current_state = await state.get_state()
        if current_state == UserStates.waiting_for_operator.state:
            await state.clear()  # Legacy holatni tozalash, AI davom etsin

        # ── MUAMMO 3 FIX: Erkin matn orqali yozilgan miqdor ─────────────────
        # Agar foydalanuvchi faqat raqam yozsa va oldingi bot xabarida
        # "nechta" so'zi bo'lsa — bu miqdor sifatida qabul qilinadi
        if re.match(r'^\d+$', user_text):
            state_data = await state.get_data()
            last_product = state_data.get("last_mentioned_product")
            asked_quantity = state_data.get("asked_quantity_for_product")
            if last_product and asked_quantity:
                quantity = int(user_text)
                if 1 <= quantity <= 999:
                    logger.info(
                        f"Erkin matndan miqdor aniqlandi: {quantity} dona, "
                        f"mahsulot: '{last_product}', user_id={user_id}"
                    )
                    # FSM orqali buyurtmani boshlash
                    await state.update_data(
                        mahsulot_nomi=last_product,
                        miqdor=quantity,
                        last_mentioned_product=None,
                        asked_quantity_for_product=None,
                    )
                    await state.set_state(OrderStates.waiting_for_phone)
                    from bot.keyboards import get_phone_keyboard
                    await message.answer(
                        f"✅ <b>{last_product}</b> — {quantity} dona\n\n"
                        f"📱 Buyurtmangizni tasdiqlash uchun telefon raqamingizni yuboring "
                        f"(masalan: +998901234567)\nYoki pastdagi tugmani bosib raqamingizni ulashing.",
                        parse_mode="HTML",
                        reply_markup=get_phone_keyboard()
                    )
                    return
        # ── MUAMMO 3 FIX tugadi ───────────────────────────────────────────────

        # Check blocked user
        with get_sync_session() as db:
            is_blocked = crud.is_user_blocked(db, user_id)
            
        if is_blocked:
            admin_username = "@your_admin_username"
            await message.answer(
                f"Siz vaqtincha bloklangansiz. AI bilan suhbat funksiyasi o'chirilgan.\n"
                f"Boshqa funksiyalar (buyurtma, operator bilan bog'lanish) ishlaydi.\n"
                f"Savol bo'lsa, admin bilan bog'laning: {admin_username}"
            )
            return

        await bot.send_chat_action(chat_id=message.chat.id, action="typing")
        loop = asyncio.get_running_loop()

        # Meta-savol uchun KB qidiruvini o'tkazib yuboramiz (MUAMMO 1 FIX)
        skip_kb = is_meta_query(user_text)

        def _db_ops():
            with get_sync_session() as db:
                crud.save_message(db, user_id, "user", user_text)
                history = crud.get_conversation_history(db, user_id)
                knowledge_ctx = "" if skip_kb else get_relevant_context(db, user_text)
                system_prompt = crud.get_system_prompt(db)
            return history, knowledge_ctx, system_prompt

        history, knowledge_ctx, system_prompt = await loop.run_in_executor(None, _db_ops)

        # AI so'rovi — navbat bilan (bir vaqtda max 10 ta)
        if AI_SEMAPHORE.locked() and AI_SEMAPHORE._value == 0:
            await message.answer(
                "⏳ Hozir ko'p so'rovlar bor, biroz kuting... Javob tayyorlanmoqda.",
                reply_markup=get_main_menu_keyboard()
            )
        async with AI_SEMAPHORE:
            try:
                ai_response, needs_escalation, usage = await generate_response(
                    system_prompt=system_prompt,
                    conversation_history=history,
                    knowledge_context=knowledge_ctx
                )
            except Exception as e:
                logger.error(f"AI response xatosi: {e}")
                ai_response = "Xatolik yuz berdi. Iltimos keyinroq urinib ko'ring."
                needs_escalation = False
                usage = {}
            
            # Save token usage to database
            if usage and usage.get("total", 0) > 0:
                with get_sync_session() as db:
                    crud.create_token_usage(
                        db=db,
                        user_id=user_id,
                        prompt_tokens=usage.get("prompt", 0),
                        completion_tokens=usage.get("completion", 0),
                        total_tokens=usage.get("total", 0),
                        model=usage.get("model", "unknown")
                    )

        def _save():
            with get_sync_session() as db:
                crud.save_message(db, user_id, "assistant", ai_response)

        await loop.run_in_executor(None, _save)

        # ── MUAMMO 3 FIX: AI mahsulot narxini ko'rsatib "nechta kerak?" desa ─
        # Javobda "nechta" so'zi bo'lsa va suhbatda mahsulot nomi aytilgan bo'lsa,
        # keyingi xabarni miqdor sifatida qabul qilish uchun state'ga yozamiz
        ai_lower = ai_response.lower()
        if any(kw in ai_lower for kw in ["nechta kerak", "nechta olmoqchi", "nechta buyurtma", "nechta dona"]):
            # Oxirgi foydalanuvchi xabaridan mahsulot nomini olish
            last_user_msg = next(
                (m["content"] for m in reversed(history) if m["role"] == "user"),
                user_text
            )
            # Avvalgi user xabari meta-savol (salom, rahmat) bo'lmasligi kerak
            # Aks holda mahsulot nomi o'rniga "salom" yozilib qoladi
            if is_meta_query(last_user_msg):
                logger.debug(f"'Nechta kerak?' lekin oxirgi xabar meta-savol, saqlamnadi: '{last_user_msg[:50]}'")
            else:
                # Meta-savol emas — mahsulot nomi sifatida saqlaymiz
                # Xabardan salomlashish/qisqa prefixlarni olib tashlaymiz
                clean_product = re.sub(
                    r'^(salom|assalomu alaykum|assalamu alaykum|salommi|'
                    r'xayrli kun|xayrli tong|xayrli kech|'
                    r'hi|hello|hey|rahmat|tashakkur|raxmat|ok|okk|yaxshi)[\s,!.]*',
                    '', last_user_msg, flags=re.IGNORECASE
                ).strip()
                if not clean_product:
                    clean_product = last_user_msg
                await state.update_data(
                    last_mentioned_product=clean_product[:200],
                    asked_quantity_for_product=True,
                )
                logger.debug(f"'Nechta kerak?' holati saqlandi: mahsulot='{clean_product[:50]}'")
        # ── MUAMMO 3 FIX tugadi ───────────────────────────────────────────────

        if needs_escalation:
            await message.answer(ai_response, parse_mode="HTML", reply_markup=get_escalation_keyboard())
        else:
            await message.answer(ai_response, parse_mode="HTML", reply_markup=get_main_menu_keyboard())

        await state.set_state(UserStates.chatting)

    except Exception as e:
        logger.error(f"Matn handler xatosi (user_id={message.from_user.id}): {e}", exc_info=True)
        try:
            await message.answer("⚠️ Xato yuz berdi. Biroz kutib qaytadan urinib ko'ring.")
        except Exception:
            pass
