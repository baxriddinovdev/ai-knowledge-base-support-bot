"""
bot/keyboards.py — Telegram inline va reply klaviaturalari.
"""

from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❓ Savol berish"))
    builder.add(KeyboardButton(text="🛒 Buyurtma berish"))
    builder.add(KeyboardButton(text="👤 Operator bilan bog'lanish"))
    builder.add(KeyboardButton(text="🔄 Suhbatni tozalash"))
    builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_escalation_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="👤 Operator bilan bog'lanish", callback_data="escalate_to_operator"))
    builder.add(InlineKeyboardButton(text="🤖 AI bilan davom etish", callback_data="continue_with_ai"))
    builder.adjust(1)
    return builder.as_markup()


def get_order_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🛒 Buyurtma berish"))
    builder.add(KeyboardButton(text="❌ Bekor qilish"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def get_cancel_order_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❌ Bekor qilish"))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_subscribe_keyboard(channels: list[str]) -> InlineKeyboardMarkup:
    """Majburiy kanal a'zoligi uchun inline klaviatura."""
    builder = InlineKeyboardBuilder()
    for ch in channels:
        # @kanal1 → https://t.me/kanal1
        url = f"https://t.me/{ch.lstrip('@')}"
        builder.add(InlineKeyboardButton(text=f"📢 {ch}", url=url))
    builder.add(InlineKeyboardButton(text="✅ A'zo bo'ldim", callback_data="check_subscription"))
    builder.adjust(1)
    return builder.as_markup()


def get_phone_keyboard() -> ReplyKeyboardMarkup:
    """Telefon raqam so'rash uchun — Telegram contact share tugmasi."""
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📱 Raqamni ulashish", request_contact=True))
    builder.add(KeyboardButton(text="❌ Bekor qilish"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
