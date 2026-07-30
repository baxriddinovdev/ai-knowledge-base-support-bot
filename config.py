"""
config.py — All configuration read from environment variables.

SHABLON ARXITEKTURASI:
  - Bu fayl hech qachon o'zgartirilmaydi
  - Barcha sozlamalar .env faylidan keladi
  - Har bir yangi mijoz uchun faqat .env to'ldiriladi
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

# ─── Placeholder values list ─────────────────────────────────────────
# If .env contains these values, "to'ldirilmagan" deb hisoblanadi
_PLACEHOLDER_VALUES = {
    "BU_YERGA_TOKEN_QOYING",
    "BU_YERGA_API_KEY_QOYING",
    "BU_YERGA_ADMIN_ID_QOYING",
    "BU_YERGA_PAROL_QOYING",
    "BU_YERGA_SECRET_QOYING",
    "your_token_here",
    "your_api_key_here",
    "your_admin_id_here",
    "1234567890:ABCdefGHIjklMNOpqrsTUVwxyz",
    "sk-proj-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "123456789",
    "",
}


def _get(key: str, default: str = "") -> str:
    """Env variable'ni o'qiydi."""
    return os.getenv(key, default)


def _is_placeholder(value: str) -> bool:
    """Qiymat placeholder yoki bo'sh ekanligini tekshiradi."""
    return not value or value.strip() in _PLACEHOLDER_VALUES


# ─── Telegram ────────────────────────────────────────────────────────────────
BOT_TOKEN: str = _get("BOT_TOKEN")
# Mijoz (Client) Telegram ID si
ADMIN_CHAT_ID: str = _get("ADMIN_CHAT_ID")
# Dasturchi/Sotuvchi (SuperAdmin) Telegram ID si
SUPERADMIN_ID: str = _get("SUPERADMIN_ID")

# ─── AI API ──────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = _get("OPENAI_API_KEY")
OPENAI_MODEL: str = _get("OPENAI_MODEL", "llama-3.3-70b-versatile")

# System prompt — admin paneldan ham o'zgartiriladi
DEFAULT_SYSTEM_PROMPT: str = _get(
    "SYSTEM_PROMPT",
    (
        "Sen do'stona va professional AI yordamchisan. "
        "Kompaniyaning mahsulot va xizmatlari haqida to'liq ma'lumot berasan. "
        "Javoblarni qisqa va aniq yoz. O'zbek tilida muloqot qil."
    ),
)

# ─── Ma'lumotlar bazasi ───────────────────────────────────────────────────────
DATABASE_URL: str = _get("DATABASE_URL", "sqlite:///./data/bot.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# ─── Admin panel ─────────────────────────────────────────────────────────────
ADMIN_PANEL_USERNAME: str = _get("ADMIN_PANEL_USERNAME", "admin")
ADMIN_PANEL_PASSWORD: str = _get("ADMIN_PANEL_PASSWORD", "changeme123")
SECRET_KEY: str = _get("SECRET_KEY", "super-secret-key-change-in-production")

# ─── Railway / Webhook ────────────────────────────────────────────────────────
RAILWAY_PUBLIC_DOMAIN: str = _get(
    "RAILWAY_PUBLIC_DOMAIN", _get("RAILWAY_STATIC_URL", "")
)
WEBHOOK_PATH: str = "/webhook"
WEBHOOK_URL: str = (
    f"https://{RAILWAY_PUBLIC_DOMAIN}{WEBHOOK_PATH}"
    if RAILWAY_PUBLIC_DOMAIN
    else ""
)

# ─── Server ──────────────────────────────────────────────────────────────────
PORT: int = int(_get("PORT", "8000"))
HOST: str = "0.0.0.0"

# ─── Bot sozlamalari ─────────────────────────────────────────────────────────
MAX_CONVERSATION_HISTORY: int = 10

ESCALATION_KEYWORDS: list[str] = [
    # Asosiy so'zlar
    "operator", "odam", "jonli agent", "yordam kerak",
    "manager", "rahbar", "insonla gaplash", "real odam",
    "support", "help", "human", "agent", "xodim", "mutaxassis",
    # Admin so'zi va xato yozilishlari
    "admin", "adminga", "admini", "admine",
    "damin", "damim", "adim", "admn",
    # Operator xato yozilishlari
    "opertor", "oprator", "opеrator", "aperator", "opreator",
    # "kerak" bilan birikma (fuzzy)
    "admin kerak", "operator kerak", "odam kerak",
    "admim kerak", "damin kerak", "admn kerak",
    # Inglizcha variantlar
    "need human", "need operator", "need admin", "real person",
    # Qo'shimcha o'zbekcha iboralar
    "odam bilan gaplashmoqchiman", "odam bilan gaplashtir",
    "tirik odam", "jonli odam", "real odam kerak",
]

# ─── Payment details ──────────────────────────────────────────────────────
# Buyurtma bergan foydalanuvchiga ko'rsatiladigan to'lov ma'lumotlari
PAYMENT_DETAILS: str = _get(
    "PAYMENT_DETAILS",
    "To'lov uchun: Karta raqami: 8600 0000 0000 0000 (Ism Familiya)\nSumma to'langach, chek rasmini yuboring.",
)

# ─── Required channel subscription ─────────────────────────────────────────────────
# Vergul bilan: @kanal1,@kanal2 — bo'sh qolsa funksiya o'chirilgan
_raw_channels: str = _get("REQUIRED_CHANNELS", "")
REQUIRED_CHANNELS: list[str] = (
    [c.strip() for c in _raw_channels.split(",") if c.strip()]
    if _raw_channels.strip() else []
)

# ─── Logging ─────────────────────────────────────────────────────────────────
LOG_LEVEL: str = _get("LOG_LEVEL", "INFO")

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─── Validation ─────────────────────────────────────────────────────────────

# ─── Volume check ──────────────────────────────────────────────────────

def check_database_volume_warning() -> None:
    """
    Check if Railway Volume is not mounted.
    Warns if DB file is new or empty.
    """
    from pathlib import Path

    db_url = DATABASE_URL
    if not db_url.startswith("sqlite"):
        return  # PostgreSQL uchun tekshiruv shart emas

    db_path_str = db_url.replace("sqlite:///", "")
    if not db_path_str or db_path_str.startswith(":"):
        return

    db_path = Path(db_path_str)
    if not db_path.exists():
        return  # Yangi yaratilyapti — bu normal

    size_bytes = db_path.stat().st_size
    if size_bytes < 50 * 1024:
        logger.warning(
            "DIQQAT: Ma'lumotlar bazasi bo'sh yoki yangi yaratildi "
            f"(hajm: {size_bytes} bayt). "
            "Railway Volume ulanmagan bo'lishi mumkin."
        )


def validate_config() -> tuple[bool, list[str]]:
    """
    Validates all required settings.

    Returns:
        (ok: bool, xatolar: list[str])
        ok=True means everything is correct.
        ok=False shows errors list with missing items.
    """
    xatolar = []

    # BOT_TOKEN
    if _is_placeholder(BOT_TOKEN):
        xatolar.append(
            "❌ BOT_TOKEN to'ldirilmagan.\n"
            "   → Telegram'da @BotFather ga /newbot yuboring, tokenni oling.\n"
            "   → .env faylida:  BOT_TOKEN=1234567890:ABCdef..."
        )

    # OPENAI_API_KEY (Groq key ham qabul qilinadi)
    if _is_placeholder(OPENAI_API_KEY):
        xatolar.append(
            "❌ OPENAI_API_KEY to'ldirilmagan.\n"
            "   → https://console.groq.com/keys dan bepul key oling (Groq).\n"
            "   → .env faylida:  OPENAI_API_KEY=gsk_xxxxxxxxxx"
        )

    # ADMIN_CHAT_ID
    if _is_placeholder(ADMIN_CHAT_ID):
        xatolar.append(
            "❌ ADMIN_CHAT_ID to'ldirilmagan.\n"
            "   → Telegram'da @userinfobot ga /start yuboring, ID'ingizni oling.\n"
            "   → .env faylida:  ADMIN_CHAT_ID=123456789"
        )

    # Security ogohlantirishlari
    if ADMIN_PANEL_PASSWORD in ("changeme123", "admin", "password", "12345678"):
        logger.warning(
            "⚠️  XAVFSIZLIK: ADMIN_PANEL_PASSWORD juda oddiy! "
            "Railway Dashboard'dan kuchli parol kiriting."
        )
    if SECRET_KEY == "super-secret-key-change-in-production":
        logger.warning(
            "⚠️  XAVFSIZLIK: SECRET_KEY default qiymatida! "
            "Railway Dashboard'dan tasodifiy 32+ belgili kalit kiriting."
        )

    ok = len(xatolar) == 0
    return ok, xatolar


def print_config_errors(xatolar: list[str]) -> None:
    """Configuration xatolarini konsolga chiqaradi."""
    print("\n" + "═" * 60)
    print("  ⛔ BOT KONFIGURATSIYA XATOSI")
    print("═" * 60)
    print("  .env faylida quyidagilar to'ldirilmagan:\n")
    for xato in xatolar:
        for qator in xato.split("\n"):
            print(f"  {qator}")
        print()
    print("  📄 sozlamalar/BOT_SOZLAMALARI.env faylini oching,")
    print("  u yerdagi ko'rsatmalar asosida .env ni to'ldiring.")
    print("═" * 60 + "\n")
