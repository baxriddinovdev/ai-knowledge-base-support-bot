"""
main.py — Dastur kirish nuqtasi.

Xavfsizlik:
  - admin_auth_middleware: barcha /admin/* yo'llar JWT orqali himoyalangan
  - SECRET_KEY config.py dan import qilinadi
"""

import logging
import asyncio
from contextlib import asynccontextmanager

import jwt
import uvicorn
from jwt.exceptions import InvalidTokenError
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Update

from config import (
    BOT_TOKEN,
    WEBHOOK_URL,
    WEBHOOK_PATH,
    HOST,
    PORT,
    SECRET_KEY,
    validate_config,
    print_config_errors,
    check_database_volume_warning,
)
from database.db import create_tables
from bot.handlers import router as bot_router
from admin.routes import router as admin_router

logger = logging.getLogger(__name__)

# ─── Admin auth middleware ────────────────────────────────────────────────────

_ADMIN_COOKIE = "admin_token"
_AUTH_FREE_PATHS = {"/admin/login", "/admin/wizard", "/admin/auth"}   # Himoyasiz yo'llar


async def admin_auth_middleware(request: Request, call_next):
    """
    ASOSIY XAVFSIZLIK QATLAMI.

    Barcha /admin/* so'rovlarini JWT cookie bilan himoyalaydi.
    Faqat /admin/login himoyasiz.

    NIMA UCHUN MIDDLEWARE:
      require_auth Dependency HTTPException(302) orqali ishlaydi —
      brauzer redirect qiladi, lekin to'g'ridan-to'g'ri HTTP so'rovlar
      302 ni kuzatib, sahifani ochib olishi mumkin edi.
      Middleware BARCHA so'rovlarni, jumladan API so'rovlarini ham bloklaydi.
    """
    path = request.url.path

    # Faqat /admin/* yo'llarini tekshirish
    if path.startswith("/admin"):
        # Login sahifasi — tekshirmasdan o'tkazish
        if path in _AUTH_FREE_PATHS or path.startswith("/admin/login"):
            return await call_next(request)

        # Cookie dan token olish va tekshirish
        token = request.cookies.get(_ADMIN_COOKIE)
        valid = False
        if token:
            try:
                jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
                valid = True
            except InvalidTokenError:
                valid = False  # Token noto'g'ri yoki muddati o'tgan

        if not valid:
            client_ip = request.client.host if request.client else "unknown"
            logger.warning(
                f"🚨 Ruxsatsiz /admin kirish blokland: "
                f"path={path} | ip={client_ip}"
            )
            return RedirectResponse(url="/admin/login", status_code=302)

    return await call_next(request)


# ─── Bot yaratish yordamchi funksiyalari ──────────────────────────────────────

def _make_bot(token: str) -> Bot:
    return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def _make_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(bot_router)
    return dp


async def restart_bot(app: FastAPI, new_token: str) -> bool:
    """Botni qayta ishga tushirmasdan yangi token bilan qayta yaratadi."""
    try:
        polling_task = getattr(app.state, "polling_task", None)
        if polling_task and not polling_task.done():
            polling_task.cancel()
            try:
                await polling_task
            except (asyncio.CancelledError, Exception):
                pass
            app.state.polling_task = None

        old_bot = getattr(app.state, "bot_instance", None)
        if old_bot:
            try:
                if WEBHOOK_URL:
                    await old_bot.delete_webhook()
            except Exception:
                pass
            try:
                await old_bot.session.close()
            except Exception:
                pass

        try:
            new_bot = _make_bot(new_token)
        except Exception as e:
            logger.error(f"Yangi token bilan bot yaratishda xato (token noto'g'ri bo'lishi mumkin): {e}")
            return False

        dp = getattr(app.state, "dp", None)
        if not dp:
            dp = _make_dispatcher()
            app.state.dp = dp

        app.state.bot_instance = new_bot

        if WEBHOOK_URL:
            await new_bot.set_webhook(url=WEBHOOK_URL, drop_pending_updates=True)
            logger.info("✅ Bot yangi token bilan yangilandi (webhook).")
        else:
            async def _run_polling():
                try:
                    await dp.start_polling(new_bot, handle_signals=False)
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    logger.error(f"Polling xatosi: {e}", exc_info=True)

            app.state.polling_task = asyncio.create_task(_run_polling())
            logger.info("✅ Bot yangi token bilan qayta yaratildi (polling).")

        return True
    except Exception as e:
        logger.error(f"Bot qayta yaratishda xato: {e}", exc_info=True)
        return False


def _resolve_bot_token() -> str | None:
    """Faqat bazadan token oladi. Yo'q bo'lsa None qaytaradi (Wizard kerak)."""
    try:
        from database.db import get_sync_session
        from database.crud import get_bot_config
        with get_sync_session() as db:
            token = get_bot_config(db, "BOT_TOKEN")
            if token:
                logger.info("Bot token bazadan olindi.")
                return token
    except Exception as e:
        logger.debug(f"Bazadan token olishda xato: {e}")
    logger.warning("BOT_TOKEN bazada topilmadi — Wizard orqali kiritish kerak.")
    return None


# ─── FastAPI Lifespan ─────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.bot_instance = None
    app.state.dp = None
    app.state.polling_task = None

    # 1. Konfiguratsiya
    config_ok, xatolar = validate_config()
    if not config_ok:
        print_config_errors(xatolar)
        logger.critical("Bot konfiguratsiya qilinmagan.")
    else:
        logger.info("✅ Konfiguratsiya tekshiruvi muvaffaqiyatli.")

    # 2. DB
    try:
        check_database_volume_warning()
        create_tables()
    except Exception as e:
        logger.error(f"DB jadval yaratishda xato: {e}", exc_info=True)

    # 3. Bot — faqat DB da token bo'lsa ishga tushadi
    token = _resolve_bot_token()
    if token:
        try:
            bot = _make_bot(token)
            dp = _make_dispatcher()
            app.state.bot_instance = bot
            app.state.dp = dp

            if WEBHOOK_URL:
                logger.info(f"Webhook o'rnatilmoqda: {WEBHOOK_URL}")
                try:
                    await bot.set_webhook(url=WEBHOOK_URL, drop_pending_updates=True)
                    info = await bot.get_webhook_info()
                    logger.info(f"✅ Webhook o'rnatildi: {info.url}")
                except Exception as e:
                    logger.error(f"Webhook xatosi: {e}", exc_info=True)
            else:
                logger.warning("Polling rejimi (local dev).")

                async def _run_polling():
                    try:
                        await dp.start_polling(bot, handle_signals=False)
                    except asyncio.CancelledError:
                        pass
                    except Exception as e:
                        logger.error(f"Polling xatosi: {e}", exc_info=True)

                app.state.polling_task = asyncio.create_task(_run_polling())

            logger.info(f"✅ Bot ishga tushdi! Port: {PORT}")
        except Exception as e:
            logger.error(f"Bot yaratishda xato: {e}", exc_info=True)
    else:
        logger.warning("⚠️  BOT_TOKEN yo'q — Admin Wizard orqali sozlang: /admin")

    yield

    # Shutdown
    logger.info("Bot to'xtatilmoqda...")
    if app.state.polling_task:
        app.state.polling_task.cancel()
        try:
            await app.state.polling_task
        except (asyncio.CancelledError, Exception):
            pass
    bot = app.state.bot_instance
    if bot:
        if WEBHOOK_URL:
            try:
                await bot.delete_webhook()
            except Exception:
                pass
        try:
            await bot.session.close()
            logger.info("Bot sessiyasi yopildi.")
        except Exception:
            pass


# ─── FastAPI app ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI Support Bot",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

# Middleware BIRINCHI qo'shilishi shart (routerlardan oldin)
app.middleware("http")(admin_auth_middleware)

app.include_router(admin_router)


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    bot = getattr(app.state, "bot_instance", None)
    return JSONResponse(content={"status": "ok", "bot": "running" if bot else "not_configured"})


@app.get("/")
async def root():
    return RedirectResponse(url="/admin/", status_code=302)


@app.post(WEBHOOK_PATH)
async def telegram_webhook(request: Request) -> Response:
    bot = getattr(app.state, "bot_instance", None)
    dp = getattr(app.state, "dp", None)
    if not bot or not dp:
        return Response(status_code=200)
    try:
        body = await request.json()
        update = Update.model_validate(body, context={"bot": bot})
        await dp.feed_update(bot=bot, update=update)
    except Exception as e:
        logger.error(f"Webhook xatosi: {e}", exc_info=True)
    return Response(status_code=200)


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=False, log_level="info")
