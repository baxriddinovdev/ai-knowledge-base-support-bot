"""services/broadcast_service.py — Mass mailing, soniyasiga ~20 xabar."""
import asyncio, logging
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from database.db import get_sync_session
from database import crud

logger = logging.getLogger(__name__)

async def send_broadcast(bot: Bot, broadcast_id: int) -> None:
    try:
        with get_sync_session() as db:
            b = crud.get_broadcast(db, broadcast_id)
            if not b: return
            user_ids = crud.get_all_users(db)
            crud.update_broadcast_stats(db, broadcast_id, total_users=len(user_ids), status="yuborilmoqda")
            image_file_id = b.image_file_id
            message_text = b.message_text

        # 1-QADAM: Agar rasm kompyuter (server) xotirasida bo'lsa, uni Telegramga yuklab, file_id sini olamiz va xotirani tozalaymiz.
        if image_file_id and image_file_id.startswith("data/"):
            from aiogram.types import FSInputFile
            import os
            from config import ADMIN_CHAT_ID, SUPERADMIN_ID
            
            admin_id = ADMIN_CHAT_ID or SUPERADMIN_ID
            if not admin_id and user_ids:
                admin_id = user_ids[0]
                
            try:
                photo = FSInputFile(image_file_id)
                msg = await bot.send_photo(chat_id=int(admin_id), photo=photo, caption="📸 Reklama rasmi tayyorlanmoqda (keshlanmoqda)...")
                file_id = msg.photo[-1].file_id
                
                with get_sync_session() as db:
                    b_update = crud.get_broadcast(db, broadcast_id)
                    if b_update:
                        b_update.image_file_id = file_id
                        db.commit()
                
                # Server xotirasi to'lib ketmasligi uchun faylni darhol o'chiramiz!
                if os.path.exists(image_file_id):
                    os.remove(image_file_id)
                    
                image_file_id = file_id
            except Exception as e:
                logger.error(f"Reklama rasmini keshida saqlash xatosi: {e}")
                image_file_id = None

        # 2-QADAM: Ommaviy yuborish jarayoni
        sent = failed = 0
        for i, uid in enumerate(user_ids):
            try:
                if image_file_id:
                    await bot.send_photo(uid, photo=image_file_id, caption=message_text, parse_mode="HTML")
                else:
                    await bot.send_message(uid, message_text, parse_mode="HTML")
                sent += 1
            except (TelegramForbiddenError, TelegramBadRequest):
                failed += 1
            except Exception as e:
                logger.warning(f"Broadcast uid={uid}: {e}")
                failed += 1
                
            # Telegram cheklovlari (spam limit)
            if (i + 1) % 20 == 0:
                await asyncio.sleep(1.0)
            else:
                await asyncio.sleep(0.05)

        with get_sync_session() as db:
            crud.update_broadcast_stats(db, broadcast_id, sent_count=sent, failed_count=failed, status="tugallandi")
        logger.info(f"Broadcast #{broadcast_id}: yuborildi={sent}, xato={failed}")
    except Exception as e:
        logger.error(f"Broadcast #{broadcast_id} global xato: {e}", exc_info=True)
        with get_sync_session() as db:
            crud.update_broadcast_stats(db, broadcast_id, status="tugallandi")
