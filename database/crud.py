"""
database/crud.py — Ma'lumotlar bazasi CRUD funksiyalari.

Audit tuzatishi:
  - _cleanup_old_messages: subquery() → select().scalar_subquery()
    (SAWarning olib tashlandi, SQLAlchemy 2.x mos)
"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import desc, select

from database.models import (
    Conversation,
    KnowledgeBase,
    Escalation,
    EscalationStatus,
    AdminSetting,
    Order,
    OrderStatus,
)
from config import MAX_CONVERSATION_HISTORY, DEFAULT_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# CONVERSATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def save_message(db: Session, user_id: int, role: str, message: str) -> Conversation:
    """Yangi xabarni saqlaydi, eski xabarlarni tozalaydi."""
    try:
        new_msg = Conversation(user_id=user_id, role=role, message=message)
        db.add(new_msg)
        db.commit()
        db.refresh(new_msg)
        _cleanup_old_messages(db, user_id)
        return new_msg
    except Exception as e:
        db.rollback()
        logger.error(f"Xabarni saqlashda xato (user_id={user_id}): {e}")
        raise


def _cleanup_old_messages(db: Session, user_id: int) -> None:
    """
    Foydalanuvchi uchun MAX_CONVERSATION_HISTORY dan oshgan xabarlarni o'chiradi.

    TUZATISH: subquery() o'rniga select().scalar_subquery() ishlatiladi —
    SQLAlchemy 2.x SAWarning olib tashlandi.
    """
    try:
        # So'nggi N ta xabarning ID'lari
        keep_ids_subq = (
            select(Conversation.id)
            .where(Conversation.user_id == user_id)
            .order_by(desc(Conversation.created_at))
            .limit(MAX_CONVERSATION_HISTORY)
            .scalar_subquery()
        )
        deleted = (
            db.query(Conversation)
            .filter(
                Conversation.user_id == user_id,
                ~Conversation.id.in_(keep_ids_subq),
            )
            .delete(synchronize_session=False)
        )
        if deleted:
            db.commit()
            logger.debug(f"user_id={user_id}: {deleted} ta eski xabar o'chirildi.")
    except Exception as e:
        db.rollback()
        logger.error(f"Eski xabarlarni tozalashda xato: {e}")


def get_conversation_history(db: Session, user_id: int) -> list[dict]:
    """Suhbat tarixini OpenAI formatida qaytaradi."""
    try:
        messages = (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.created_at)
            .limit(MAX_CONVERSATION_HISTORY)
            .all()
        )
        return [{"role": msg.role, "content": msg.message} for msg in messages]
    except Exception as e:
        logger.error(f"Suhbat tarixini olishda xato (user_id={user_id}): {e}")
        return []


def clear_conversation_history(db: Session, user_id: int) -> int:
    """Foydalanuvchi suhbat tarixini to'liq o'chiradi."""
    try:
        count = (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .delete()
        )
        db.commit()
        return count
    except Exception as e:
        db.rollback()
        logger.error(f"Suhbat tarixini o'chirishda xato: {e}")
        return 0


def get_all_users(db: Session) -> list[int]:
    """Barcha noyob foydalanuvchi ID'larini qaytaradi."""
    try:
        rows = db.query(Conversation.user_id).distinct().all()
        return [r[0] for r in rows]
    except Exception as e:
        logger.error(f"Foydalanuvchilar ro'yxatini olishda xato: {e}")
        return []

# ═══════════════════════════════════════════════════════════════════════════════
# BLOCKED USERS
# ═══════════════════════════════════════════════════════════════════════════════
from database.models import BlockedUser

def is_user_blocked(db: Session, user_id: int) -> bool:
    try:
        return db.query(BlockedUser).filter(BlockedUser.user_id == user_id).first() is not None
    except Exception as e:
        logger.error(f"Bloklashni tekshirishda xato (user_id={user_id}): {e}")
        return False

def block_user(db: Session, user_id: int, blocked_by: str = None, reason: str = None) -> bool:
    try:
        if not is_user_blocked(db, user_id):
            bu = BlockedUser(user_id=user_id, blocked_by=blocked_by, reason=reason)
            db.add(bu)
            db.commit()
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Foydalanuvchini bloklashda xato: {e}")
        return False

def unblock_user(db: Session, user_id: int) -> bool:
    try:
        deleted = db.query(BlockedUser).filter(BlockedUser.user_id == user_id).delete()
        db.commit()
        return deleted > 0
    except Exception as e:
        db.rollback()
        logger.error(f"Foydalanuvchini blokdan chiqarishda xato: {e}")
        return False

def get_all_blocked_users(db: Session) -> list[int]:
    try:
        rows = db.query(BlockedUser.user_id).all()
        return [r[0] for r in rows]
    except Exception as e:
        logger.error(f"Bloklangan foydalanuvchilar ro'yxatini olishda xato: {e}")
        return []

# ═══════════════════════════════════════════════════════════════════════════════
# TOKEN USAGE
# ═══════════════════════════════════════════════════════════════════════════════
from database.models import TokenUsage
from sqlalchemy import func

def create_token_usage(db: Session, user_id: int, prompt_tokens: int, completion_tokens: int, total_tokens: int, model: str) -> None:
    try:
        usage = TokenUsage(
            user_id=user_id,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            model=model
        )
        db.add(usage)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Token statistikasi saqlashda xato: {e}")

def get_token_usage_stats(db: Session) -> list[dict]:
    """Admin panel uchun har bir foydalanuvchi bo'yicha guruhlangan token statistikasi."""
    try:
        from datetime import datetime, timedelta
        
        today = datetime.utcnow().date()
        start_of_week = today - timedelta(days=today.weekday())
        
        # Jami tokenlarni hisoblash
        total_stats = db.query(
            TokenUsage.user_id,
            func.sum(TokenUsage.total_tokens).label("jami_token"),
            func.count(TokenUsage.id).label("murojaatlar_soni"),
            func.max(TokenUsage.created_at).label("oxirgi_faollik")
        ).group_by(TokenUsage.user_id).order_by(func.sum(TokenUsage.total_tokens).desc()).all()
        
        result = []
        for stat in total_stats:
            user_id = stat[0]
            jami_token = stat[1] or 0
            murojaatlar = stat[2] or 0
            oxirgi = stat[3]
            
            # Shu hafta uchun
            hafta_token = db.query(func.sum(TokenUsage.total_tokens)).filter(
                TokenUsage.user_id == user_id, 
                func.date(TokenUsage.created_at) >= start_of_week
            ).scalar() or 0
            
            # Bugun uchun
            bugun_token = db.query(func.sum(TokenUsage.total_tokens)).filter(
                TokenUsage.user_id == user_id, 
                func.date(TokenUsage.created_at) == today
            ).scalar() or 0
            
            result.append({
                "user_id": user_id,
                "jami_token": jami_token,
                "hafta_token": hafta_token,
                "bugun_token": bugun_token,
                "murojaatlar": murojaatlar,
                "oxirgi_faollik": oxirgi
            })
        return result
    except Exception as e:
        logger.error(f"Token statistikasini olishda xato: {e}")
        return []

def get_dashboard_token_stats(db: Session) -> dict:
    """Dashboard uchun umumiy token statistikasi (bugun va jami)."""
    try:
        from datetime import datetime
        today = datetime.utcnow().date()
        
        bugun_token = db.query(func.sum(TokenUsage.total_tokens)).filter(
            func.date(TokenUsage.created_at) == today
        ).scalar() or 0
        
        jami_token = db.query(func.sum(TokenUsage.total_tokens)).scalar() or 0
        
        return {
            "bugun_token": bugun_token,
            "jami_token": jami_token
        }
    except Exception as e:
        logger.error(f"Dashboard token stats xatosi: {e}")
        return {"bugun_token": 0, "jami_token": 0}


# ═══════════════════════════════════════════════════════════════════════════════
# KNOWLEDGE BASE
# ═══════════════════════════════════════════════════════════════════════════════

def create_knowledge_entry(
    db: Session, title: str, content: str, keywords: str = ""
) -> KnowledgeBase:
    """Yangi knowledge base yozuvi yaratadi."""
    try:
        entry = KnowledgeBase(title=title, content=content, keywords=keywords)
        db.add(entry)
        db.commit()
        db.refresh(entry)
        logger.info(f"Knowledge entry yaratildi: '{title}'")
        return entry
    except Exception as e:
        db.rollback()
        logger.error(f"Knowledge entry yaratishda xato: {e}")
        raise


def get_all_knowledge_entries(db: Session) -> list[KnowledgeBase]:
    """Barcha knowledge base yozuvlarini qaytaradi."""
    try:
        return db.query(KnowledgeBase).order_by(KnowledgeBase.id).all()
    except Exception as e:
        logger.error(f"Knowledge base'ni olishda xato: {e}")
        return []


def get_knowledge_entry(db: Session, entry_id: int) -> Optional[KnowledgeBase]:
    """ID bo'yicha knowledge base yozuvini qaytaradi."""
    try:
        return db.query(KnowledgeBase).filter(KnowledgeBase.id == entry_id).first()
    except Exception as e:
        logger.error(f"Knowledge entry olishda xato (id={entry_id}): {e}")
        return None


def update_knowledge_entry(
    db: Session,
    entry_id: int,
    title: Optional[str] = None,
    content: Optional[str] = None,
    keywords: Optional[str] = None,
) -> Optional[KnowledgeBase]:
    """Knowledge base yozuvini yangilaydi."""
    try:
        entry = db.query(KnowledgeBase).filter(KnowledgeBase.id == entry_id).first()
        if not entry:
            return None
        if title is not None:
            entry.title = title
        if content is not None:
            entry.content = content
        if keywords is not None:
            entry.keywords = keywords
        entry.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(entry)
        return entry
    except Exception as e:
        db.rollback()
        logger.error(f"Knowledge entry yangilashda xato (id={entry_id}): {e}")
        raise


def delete_knowledge_entry(db: Session, entry_id: int) -> bool:
    """Knowledge base yozuvini o'chiradi."""
    try:
        deleted = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.id == entry_id)
            .delete()
        )
        db.commit()
        return deleted > 0
    except Exception as e:
        db.rollback()
        logger.error(f"Knowledge entry o'chirishda xato (id={entry_id}): {e}")
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# ESCALATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def create_escalation(db: Session, user_id: int, user_message: str) -> Escalation:
    """Yangi escalation yaratadi."""
    try:
        esc = Escalation(
            user_id=user_id,
            user_message=user_message,
            status=EscalationStatus.pending,
        )
        db.add(esc)
        db.commit()
        db.refresh(esc)
        logger.info(f"Escalation yaratildi: user_id={user_id}")
        return esc
    except Exception as e:
        db.rollback()
        logger.error(f"Escalation yaratishda xato: {e}")
        raise


def get_escalation(db: Session, escalation_id: int) -> Optional[Escalation]:
    """ID bo'yicha escalation qaytaradi."""
    try:
        return db.query(Escalation).filter(Escalation.id == escalation_id).first()
    except Exception as e:
        logger.error(f"Escalation olishda xato (id={escalation_id}): {e}")
        return None


def get_escalations_by_status(
    db: Session, status: Optional[EscalationStatus] = None
) -> list[Escalation]:
    """Status bo'yicha escalation'larni qaytaradi."""
    try:
        q = db.query(Escalation)
        if status:
            q = q.filter(Escalation.status == status)
        return q.order_by(desc(Escalation.created_at)).all()
    except Exception as e:
        logger.error(f"Escalation'larni olishda xato: {e}")
        return []


def get_pending_escalation_for_user(
    db: Session, user_id: int
) -> Optional[Escalation]:
    """Foydalanuvchining active escalation'ini qaytaradi."""
    try:
        return (
            db.query(Escalation)
            .filter(
                Escalation.user_id == user_id,
                Escalation.status.in_(
                    [EscalationStatus.pending, EscalationStatus.in_progress]
                ),
            )
            .order_by(desc(Escalation.created_at))
            .first()
        )
    except Exception as e:
        logger.error(f"Pending escalation olishda xato: {e}")
        return None


def update_escalation_reply(
    db: Session, escalation_id: int, reply: str
) -> Optional[Escalation]:
    """Operator javobini saqlaydi va statusni resolved qiladi."""
    try:
        esc = db.query(Escalation).filter(Escalation.id == escalation_id).first()
        if not esc:
            return None
        esc.operator_reply = reply
        esc.status = EscalationStatus.resolved
        esc.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(esc)
        return esc
    except Exception as e:
        db.rollback()
        logger.error(f"Escalation javob saqlashda xato: {e}")
        raise


def update_escalation_status(
    db: Session, escalation_id: int, status: EscalationStatus
) -> Optional[Escalation]:
    """Escalation statusini yangilaydi."""
    try:
        esc = db.query(Escalation).filter(Escalation.id == escalation_id).first()
        if not esc:
            return None
        esc.status = status
        esc.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(esc)
        return esc
    except Exception as e:
        db.rollback()
        logger.error(f"Escalation status yangilashda xato: {e}")
        raise


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════

def get_setting(db: Session, key: str, default: str = "") -> str:
    """Kalit bo'yicha sozlamani qaytaradi."""
    try:
        setting = db.query(AdminSetting).filter(AdminSetting.key == key).first()
        return setting.value if setting else default
    except Exception as e:
        logger.error(f"Sozlamani olishda xato (key={key}): {e}")
        return default


def set_setting(db: Session, key: str, value: str) -> AdminSetting:
    """Sozlamani saqlaydi yoki yangilaydi (upsert)."""
    try:
        setting = db.query(AdminSetting).filter(AdminSetting.key == key).first()
        if setting:
            setting.value = value
            setting.updated_at = datetime.utcnow()
        else:
            setting = AdminSetting(key=key, value=value)
            db.add(setting)
        db.commit()
        db.refresh(setting)
        return setting
    except Exception as e:
        db.rollback()
        logger.error(f"Sozlamani saqlashda xato (key={key}): {e}")
        raise


def get_system_prompt(db: Session) -> str:
    """System promptni qaytaradi, yo'q bo'lsa default."""
    return get_setting(db, "system_prompt", DEFAULT_SYSTEM_PROMPT)


# ═══════════════════════════════════════════════════════════════════════════════
# ORDERS — buyurtmalar va to'lovlar
# ═══════════════════════════════════════════════════════════════════════════════

def create_order(
    db: Session,
    user_id: int,
    mahsulot_nomi: str,
    miqdor: int = 1,
    narx: float = None,
    phone_number: str = None,
) -> Order:
    """Yangi buyurtma yaratadi — holat: kutilmoqda."""
    try:
        order = Order(
            user_id=user_id,
            mahsulot_nomi=mahsulot_nomi,
            miqdor=miqdor,
            narx=narx,
            phone_number=phone_number,
            holat=OrderStatus.kutilmoqda,
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        logger.info(f"Buyurtma yaratildi: id={order.id}, user_id={user_id}")
        return order
    except Exception as e:
        db.rollback()
        logger.error(f"Buyurtma yaratishda xato: {e}")
        raise


def get_order(db: Session, order_id: int) -> Optional[Order]:
    """ID bo'yicha buyurtmani qaytaradi."""
    try:
        return db.query(Order).filter(Order.id == order_id).first()
    except Exception as e:
        logger.error(f"Buyurtma olishda xato (id={order_id}): {e}")
        return None


def get_orders_by_status(
    db: Session, holat: Optional[OrderStatus] = None
) -> list[Order]:
    """Status bo'yicha buyurtmalarni qaytaradi."""
    try:
        q = db.query(Order)
        if holat:
            q = q.filter(Order.holat == holat)
        return q.order_by(desc(Order.created_at)).all()
    except Exception as e:
        logger.error(f"Buyurtmalarni olishda xato: {e}")
        return []


def get_active_order_for_user(db: Session, user_id: int) -> Optional[Order]:
    """Foydalanuvchining eng so'nggi aktiv buyurtmasini qaytaradi."""
    try:
        return (
            db.query(Order)
            .filter(
                Order.user_id == user_id,
                Order.holat.in_([OrderStatus.kutilmoqda, OrderStatus.tolov_yuborildi]),
            )
            .order_by(desc(Order.created_at))
            .first()
        )
    except Exception as e:
        logger.error(f"Aktiv buyurtma olishda xato: {e}")
        return None


def update_order_payment_photo(
    db: Session, order_id: int, photo_path: str
) -> Optional[Order]:
    """Chek rasmini saqlaydi va holatni tolov_yuborildi qiladi."""
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return None
        order.payment_photo_path = photo_path
        order.holat = OrderStatus.tolov_yuborildi
        order.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(order)
        logger.info(f"Buyurtma {order_id}: chek rasmi saqlandi.")
        return order
    except Exception as e:
        db.rollback()
        logger.error(f"Chek rasmi saqlashda xato: {e}")
        raise


def update_order_status(
    db: Session,
    order_id: int,
    holat: OrderStatus,
    admin_note: str = None,
) -> Optional[Order]:
    """Buyurtma holatini yangilaydi."""
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return None
        order.holat = holat
        if admin_note:
            order.admin_note = admin_note
        order.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(order)
        logger.info(f"Buyurtma {order_id} holati: {holat}")
        return order
    except Exception as e:
        db.rollback()
        logger.error(f"Buyurtma holati yangilashda xato: {e}")
        raise


# ═══════════════════════════════════════════════════════════════════════════════
# BOT CONFIG — shifrlangan maxfiy sozlamalar
# ═══════════════════════════════════════════════════════════════════════════════

from database.models import BotConfig, ConfigAuditLog, LoginAttempt
from services.encryption import encrypt, decrypt


def get_bot_config(db: Session, key_name: str, default: Optional[str] = None) -> Optional[str]:
    """
    Bot konfiguratsiyasini ochib qaytaradi.
    Bazada shifrlangan holda saqlanadi, o'qishda ochiladi.
    """
    try:
        record = db.query(BotConfig).filter(BotConfig.key_name == key_name).first()
        if not record:
            return default
        return decrypt(record.encrypted_value)
    except Exception as e:
        logger.error(f"Bot config olishda xato (key={key_name}): {e}")
        return default


def set_bot_config(
    db: Session,
    key_name: str,
    value: str,
    admin_name: str = "system",
) -> BotConfig:
    """
    Bot konfiguratsiyasini shifrlaydi va saqlaydi (upsert).
    Har o'zgarishda audit log yoziladi.
    """
    try:
        encrypted = encrypt(value)
        record = db.query(BotConfig).filter(BotConfig.key_name == key_name).first()

        if record:
            record.encrypted_value = encrypted
            record.updated_at = datetime.utcnow()
            action = "updated"
        else:
            record = BotConfig(key_name=key_name, encrypted_value=encrypted)
            db.add(record)
            action = "created"

        # Audit log — qiymat emas, faqat harakat yoziladi
        audit = ConfigAuditLog(
            admin_name=admin_name,
            key_name=key_name,
            action=action,
        )
        db.add(audit)
        db.commit()
        db.refresh(record)

        # Konsolga log (Vazifa 4 talabi)
        logger.info(
            f"🔧 BOT CONFIG [{action.upper()}]: '{key_name}' | "
            f"Admin: {admin_name} | Vaqt: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        return record
    except Exception as e:
        db.rollback()
        logger.error(f"Bot config saqlashda xato (key={key_name}): {e}")
        raise


def get_all_bot_configs_masked(db: Session) -> dict[str, str]:
    """
    Barcha bot config qiymatlarini YASHIRILGAN holda qaytaradi.
    Admin panelda ko'rsatish uchun — haqiqiy qiymatlar ko'rinmaydi.
    """
    from services.encryption import mask_secret
    try:
        records = db.query(BotConfig).all()
        result = {}
        for r in records:
            plain = decrypt(r.encrypted_value)
            result[r.key_name] = mask_secret(plain)
        return result
    except Exception as e:
        logger.error(f"Bot config masked olishda xato: {e}")
        return {}


def get_config_audit_log(db: Session, limit: int = 50) -> list[ConfigAuditLog]:
    """Audit log'ni qaytaradi (oxirgi N ta yozuv)."""
    try:
        return (
            db.query(ConfigAuditLog)
            .order_by(desc(ConfigAuditLog.created_at))
            .limit(limit)
            .all()
        )
    except Exception as e:
        logger.error(f"Audit log olishda xato: {e}")
        return []


# ═══════════════════════════════════════════════════════════════════════════════
# LOGIN RATE LIMITING — brute-force himoyasi
# ═══════════════════════════════════════════════════════════════════════════════

MAX_FAILED_ATTEMPTS = 5       # Maksimal xato urinishlar soni
BLOCK_DURATION_MINUTES = 15   # Bloklash davomiyligi (daqiqa)


def record_login_attempt(db: Session, ip_address: str, success: bool) -> None:
    """Login urinishini yozadi."""
    try:
        attempt = LoginAttempt(ip_address=ip_address, success=success)
        db.add(attempt)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Login urinishini yozishda xato: {e}")


def is_ip_blocked(db: Session, ip_address: str) -> bool:
    """
    IP bloklangan yoki yo'qligini tekshiradi.

    Mantiq: oxirgi BLOCK_DURATION_MINUTES daqiqa ichida
    MAX_FAILED_ATTEMPTS ta muvaffaqiyatsiz urinish bo'lsa — True.
    """
    try:
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(minutes=BLOCK_DURATION_MINUTES)

        failed_count = (
            db.query(LoginAttempt)
            .filter(
                LoginAttempt.ip_address == ip_address,
                LoginAttempt.success == False,
                LoginAttempt.created_at >= cutoff,
            )
            .count()
        )
        return failed_count >= MAX_FAILED_ATTEMPTS
    except Exception as e:
        logger.error(f"IP bloklash tekshirishda xato: {e}")
        return False  # Xato bo'lsa bloklashdan saqlaymiz


def get_failed_attempts_count(db: Session, ip_address: str) -> int:
    """Oxirgi 15 daqiqadagi muvaffaqiyatsiz urinishlar sonini qaytaradi."""
    try:
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(minutes=BLOCK_DURATION_MINUTES)
        return (
            db.query(LoginAttempt)
            .filter(
                LoginAttempt.ip_address == ip_address,
                LoginAttempt.success == False,
                LoginAttempt.created_at >= cutoff,
            )
            .count()
        )
    except Exception as e:
        logger.error(f"Urinishlar sonini olishda xato: {e}")
        return 0


# ═══════════════════════════════════════════════════════════════════════════════
# BROADCAST — reklama yuborish
# ═══════════════════════════════════════════════════════════════════════════════

from database.models import Broadcast


def create_broadcast(
    db: Session, message_text: str, image_file_id: str = None
) -> Broadcast:
    """Yangi broadcast yaratadi."""
    try:
        b = Broadcast(
            message_text=message_text,
            image_file_id=image_file_id,
            status="tayyorlanmoqda",
        )
        db.add(b)
        db.commit()
        db.refresh(b)
        return b
    except Exception as e:
        db.rollback()
        logger.error(f"Broadcast yaratishda xato: {e}")
        raise


def get_broadcast(db: Session, broadcast_id: int) -> Optional[Broadcast]:
    try:
        return db.query(Broadcast).filter(Broadcast.id == broadcast_id).first()
    except Exception as e:
        logger.error(f"Broadcast olishda xato: {e}")
        return None


def get_all_broadcasts(db: Session) -> list[Broadcast]:
    try:
        return db.query(Broadcast).order_by(desc(Broadcast.created_at)).all()
    except Exception as e:
        logger.error(f"Broadcastlarni olishda xato: {e}")
        return []


def update_broadcast_stats(
    db: Session,
    broadcast_id: int,
    sent_count: int = None,
    failed_count: int = None,
    total_users: int = None,
    status: str = None,
) -> Optional[Broadcast]:
    try:
        b = db.query(Broadcast).filter(Broadcast.id == broadcast_id).first()
        if not b:
            return None
        if sent_count is not None:
            b.sent_count = sent_count
        if failed_count is not None:
            b.failed_count = failed_count
        if total_users is not None:
            b.total_users = total_users
        if status is not None:
            b.status = status
        b.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(b)
        return b
    except Exception as e:
        db.rollback()
        logger.error(f"Broadcast stats yangilashda xato: {e}")
        raise


def get_today_new_users_count(db: Session) -> int:
    """Bugungi yangi foydalanuvchilar soni (birinchi xabar yuborgan)."""
    try:
        from datetime import date
        today = datetime.combine(date.today(), datetime.min.time())
        return (
            db.query(Conversation.user_id)
            .filter(Conversation.created_at >= today)
            .distinct()
            .count()
        )
    except Exception as e:
        logger.error(f"Bugungi foydalanuvchilar sonini olishda xato: {e}")
        return 0
