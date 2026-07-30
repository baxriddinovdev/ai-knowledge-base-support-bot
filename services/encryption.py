"""
services/encryption.py — Fernet encryption service.

Foydalanish:
  - bot_config jadvalida saqlangan BOT_TOKEN, API_KEY kabi maxfiy qiymatlar
    bazaga yozishdan oldin shifrlanadi, o'qishda ochiladi.
  - ENCRYPTION_KEY faqat .env / Railway env variable'da bo'ladi — bazada emas.

ENCRYPTION_KEY generatsiya qilish:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

import logging
import os
from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

# ─── Shifrlash kalitini o'qish ────────────────────────────────────────────────
_raw_key: str = os.getenv("ENCRYPTION_KEY", "")

_fernet: Fernet | None = None

if _raw_key:
    try:
        _fernet = Fernet(_raw_key.encode())
        logger.info("✅ ENCRYPTION_KEY yuklandi.")
    except Exception as e:
        logger.error(f"ENCRYPTION_KEY noto'g'ri format: {e}")
        _fernet = None
else:
    logger.warning(
        "⚠️  ENCRYPTION_KEY topilmadi. "
        "Bot sozlamalari bazada shifrlashsiz saqlanadi."
    )


def encrypt(value: str) -> str:
    """
    Matnni Fernet orqali shifrlaydi.
    ENCRYPTION_KEY yo'q bo'lsa, asl qiymatni qaytaradi (fallback).
    """
    if not value:
        return value
    if _fernet is None:
        return value
    try:
        return _fernet.encrypt(value.encode()).decode()
    except Exception as e:
        logger.error(f"Shifrlashda xato: {e}")
        return value


def decrypt(encrypted_value: str) -> str:
    """
    Shifrlangan matnni ochadi.
    ENCRYPTION_KEY yo'q bo'lsa, asl qiymatni qaytaradi (fallback).
    Agar qiymat shifrlanmagan (eski yozuv) bo'lsa, uni ham qaytaradi.
    """
    if not encrypted_value:
        return encrypted_value
    if _fernet is None:
        return encrypted_value
    try:
        return _fernet.decrypt(encrypted_value.encode()).decode()
    except InvalidToken:
        # Qiymat shifrlanmagan bo'lishi mumkin (masalan .env dan ko'chirilgan)
        logger.debug("decrypt: qiymat shifrlanmagan, asl holatda qaytarildi.")
        return encrypted_value
    except Exception as e:
        logger.error(f"Ochishda xato: {e}")
        return encrypted_value


def mask_secret(value: str, visible: int = 4) -> str:
    """
    Maxfiy qiymatni ekranda ko'rsatish uchun yashiradi.
    Faqat oxirgi `visible` belgi ko'rinadi.

    Misol: "gsk_AbCdEfGhIjKl" → "****...jKl"
    """
    if not value or len(value) <= visible:
        return "****"
    return f"{'*' * 8}...{value[-visible:]}"


def is_encrypted(value: str) -> bool:
    """Qiymat Fernet bilan shifrlangan-emasligini tekshiradi."""
    if not value or _fernet is None:
        return False
    try:
        _fernet.decrypt(value.encode())
        return True
    except InvalidToken:
        return False


def generate_key() -> str:
    """Yangi ENCRYPTION_KEY generatsiya qiladi (faqat bir marta ishlatiladi)."""
    return Fernet.generate_key().decode()
