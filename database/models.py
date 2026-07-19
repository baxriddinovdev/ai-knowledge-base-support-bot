"""
database/models.py — SQLAlchemy ORM modellari.

Jadvallar:
  - conversations   : foydalanuvchi suhbat tarixi
  - knowledge_base  : mahsulot/xizmat ma'lumotlar bazasi
  - escalations     : operatorga uzatilgan murojаatlar
  - admin_settings  : tizim sozlamalari (system prompt va h.k.)
  - orders          : buyurtmalar va to'lovlar
  - bot_config      : BOT_TOKEN, API_KEY — Fernet bilan shifrlangan
  - config_audit_log: bot_config o'zgarishlar tarixi
  - login_attempts  : brute-force himoyasi uchun login urinishlari
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, BigInteger, String, Text,
    DateTime, Enum as SAEnum, Numeric, Boolean,
)
from sqlalchemy.orm import DeclarativeBase
import enum


class Base(DeclarativeBase):
    pass


# ─── Enum'lar ─────────────────────────────────────────────────────────────────

class EscalationStatus(str, enum.Enum):
    pending     = "pending"
    in_progress = "in_progress"
    resolved    = "resolved"


class OrderStatus(str, enum.Enum):
    kutilmoqda      = "kutilmoqda"
    tolov_yuborildi = "tolov_yuborildi"
    tasdiqlandi     = "tasdiqlandi"
    rad_etildi      = "rad_etildi"


# ─── Mavjud jadvallar ─────────────────────────────────────────────────────────

class Conversation(Base):
    __tablename__ = "conversations"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(BigInteger, nullable=False, index=True)
    role       = Column(String(20), nullable=False)
    message    = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Conversation user_id={self.user_id} role={self.role}>"


class KnowledgeBase(Base):
    __tablename__ = "knowledge_base"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    title      = Column(String(255), nullable=False)
    content    = Column(Text, nullable=False)
    keywords   = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<KnowledgeBase id={self.id} title={self.title!r}>"


class Escalation(Base):
    __tablename__ = "escalations"
    id             = Column(Integer, primary_key=True, autoincrement=True)
    user_id        = Column(BigInteger, nullable=False, index=True)
    user_message   = Column(Text, nullable=False)
    operator_reply = Column(Text, nullable=True)
    status         = Column(SAEnum(EscalationStatus), default=EscalationStatus.pending, nullable=False)
    created_at     = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at     = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Escalation id={self.id} user_id={self.user_id} status={self.status}>"


class AdminSetting(Base):
    __tablename__ = "admin_settings"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    key        = Column(String(100), unique=True, nullable=False, index=True)
    value      = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<AdminSetting key={self.key!r}>"


class Order(Base):
    """Buyurtmalar — yarim-avtomat to'lov tizimi."""
    __tablename__ = "orders"
    id                 = Column(Integer, primary_key=True, autoincrement=True)
    user_id            = Column(BigInteger, nullable=False, index=True)
    mahsulot_nomi      = Column(String(500), nullable=False)
    miqdor             = Column(Integer, nullable=False, default=1)
    narx               = Column(Numeric(12, 2), nullable=True)
    holat              = Column(SAEnum(OrderStatus), default=OrderStatus.kutilmoqda, nullable=False, index=True)
    payment_photo_path = Column(Text, nullable=True)
    phone_number       = Column(String(20), nullable=True)
    admin_note         = Column(Text, nullable=True)
    created_at         = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at         = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Order id={self.id} user_id={self.user_id} holat={self.holat}>"


# ─── YANGI JADVALLAR ──────────────────────────────────────────────────────────

class BlockedUser(Base):
    """
    Bloklangan foydalanuvchilar.
    Bu ro'yxatdagi foydalanuvchilar faqat AI bilan gaplasha olmaydi.
    Buyurtma berish va operator bilan bog'lanish ishlaydi.
    """
    __tablename__ = "blocked_users"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(BigInteger, unique=True, nullable=False, index=True)
    blocked_by = Column(String(100), nullable=True) # Kim blokladi
    reason     = Column(Text, nullable=True)        # Sabab
    blocked_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<BlockedUser user_id={self.user_id}>"


class BotConfig(Base):
    """
    Bot maxfiy sozlamalari — Fernet bilan shifrlangan.

    Saqlanadigan kalitlar:
      BOT_TOKEN    — Telegram bot token
      GROQ_API_KEY — Groq AI API key
      ADMIN_CHAT_ID— Operator Telegram ID

    encrypted_value: Fernet.encrypt() bilan shifrlangan qiymat.
    ENCRYPTION_KEY faqat .env da saqlaning — bazada EMAS.
    """
    __tablename__ = "bot_config"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    key_name        = Column(String(100), unique=True, nullable=False, index=True)
    encrypted_value = Column(Text, nullable=False)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<BotConfig key_name={self.key_name!r}>"


class ConfigAuditLog(Base):
    """
    Bot konfiguratsiya o'zgarishlari audit log'i.

    MUHIM: qiymatning o'zi saqlanmaydi — faqat "nima o'zgardi" log yoziladi.
    """
    __tablename__ = "config_audit_log"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    admin_name = Column(String(100), nullable=False)   # Kim o'zgartirdi
    key_name   = Column(String(100), nullable=False)   # Qaysi kalit
    action     = Column(String(50), nullable=False)    # "updated" yoki "created"
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<ConfigAuditLog admin={self.admin_name!r} key={self.key_name!r}>"


class LoginAttempt(Base):
    """
    Login urinishlarini kuzatish — brute-force himoyasi.

    ip_address: urinish qilingan IP
    success: muvaffaqiyatli yoki xato
    Agar 15 daqiqa ichida 5 ta muvaffaqiyatsiz urinish bo'lsa — bloklash.
    """
    __tablename__ = "login_attempts"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    ip_address = Column(String(45), nullable=False, index=True)  # IPv4 va IPv6
    success    = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<LoginAttempt ip={self.ip_address!r} success={self.success}>"


class Broadcast(Base):
    """
    Reklama/xabarnoma yuborish — barcha foydalanuvchilarga mass mailing.

    status:
      tayyorlanmoqda — yaratildi, hali yuborilmadi
      yuborilmoqda   — yuborish jarayonida (background task)
      tugallandi     — yuborish tugadi
    """
    __tablename__ = "broadcasts"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    message_text = Column(Text, nullable=False)
    image_file_id = Column(String(255), nullable=True)   # Telegram file_id
    total_users  = Column(Integer, nullable=False, default=0)
    sent_count   = Column(Integer, nullable=False, default=0)
    failed_count = Column(Integer, nullable=False, default=0)
    status       = Column(
        SAEnum("tayyorlanmoqda", "yuborilmoqda", "tugallandi", name="broadcast_status"),
        default="tayyorlanmoqda",
        nullable=False,
    )
    created_at   = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at   = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Broadcast id={self.id} status={self.status}>"

class TokenUsage(Base):
    """
    AI so'rovlarida sarflangan tokenlar statistikasi.
    """
    __tablename__ = "token_usage"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    user_id           = Column(BigInteger, nullable=False, index=True)
    prompt_tokens     = Column(Integer, default=0, nullable=False)
    completion_tokens = Column(Integer, default=0, nullable=False)
    total_tokens      = Column(Integer, default=0, nullable=False)
    model             = Column(String(50), nullable=True)
    created_at        = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<TokenUsage user_id={self.user_id} total={self.total_tokens}>"
