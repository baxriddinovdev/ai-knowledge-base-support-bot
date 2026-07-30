"""admin/routes.py — FastAPI admin panel. bcrypt, broadcast, JWT 24h, rate-limit."""
import csv, io, logging, asyncio, os, shutil, tempfile
from datetime import datetime, timedelta
from typing import Optional

import jwt, bcrypt
from jwt.exceptions import InvalidTokenError
from fastapi import (APIRouter, Request, Form, Depends,
                     HTTPException, status, UploadFile, File, BackgroundTasks)
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from config import ADMIN_PANEL_USERNAME, ADMIN_PANEL_PASSWORD, SECRET_KEY
from database.db import get_db
from database import crud
from database.models import EscalationStatus, OrderStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory="admin/templates")

ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 24
COOKIE_NAME = "admin_token"
AUTH_WHITELIST = {"/admin/login", "/admin/auth", "/admin/wizard"}


def _verify_password(plain: str, stored: str) -> bool:
    """bcrypt hash (starts $2b$) yoki plaintext tekshiradi."""
    if stored.startswith("$2b$") or stored.startswith("$2a$"):
        try:
            return bcrypt.checkpw(plain.encode(), stored.encode())
        except Exception:
            return False
    return plain == stored


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


async def admin_auth_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/admin") and path not in AUTH_WHITELIST:
        token = request.cookies.get(COOKIE_NAME)
        valid = False
        if token:
            try:
                jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
                valid = True
            except InvalidTokenError:
                pass
        if not valid:
            ip = request.client.host if request.client else "?"
            logger.warning(f"Ruxsatsiz /admin: {path} | {ip}")
            return RedirectResponse(url="/admin/login", status_code=302)
    return await call_next(request)


def _get_ip(r: Request) -> str:
    fwd = r.headers.get("X-Forwarded-For")
    return fwd.split(",")[0].strip() if fwd else (r.client.host if r.client else "?")

def create_token(data: dict) -> str:
    d = data.copy()
    d["exp"] = datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode(d, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str) -> Optional[dict]:
    try:
        p = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"username": p.get("sub", "admin"), "role": p.get("role", "superadmin")}
    except InvalidTokenError:
        return None

def get_admin(request: Request) -> Optional[dict]:
    t = request.cookies.get(COOKIE_NAME)
    return verify_token(t) if t else None

def require_auth(request: Request) -> dict:
    a = get_admin(request)
    if not a:
        raise HTTPException(status.HTTP_307_TEMPORARY_REDIRECT, headers={"Location": "/admin/login"})
    return a


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, db: Session = Depends(get_db)):
    if get_admin(request):
        return RedirectResponse("/admin/", 302)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, db: Session = Depends(get_db),
                       username: str = Form(...), password: str = Form(...)):
    ip = _get_ip(request)
    if crud.is_ip_blocked(db, ip):
        return templates.TemplateResponse("login.html",
            {"request": request, "error": "Juda ko'p urinish. 15 daqiqa kuting."}, status_code=429)

    # Bazadan saqlangan parolni ol (agar o'zgartirilgan bo'lsa)
    db_password = crud.get_setting(db, "admin_panel_password", "")
    effective_password = db_password if db_password else ADMIN_PANEL_PASSWORD

    if username == ADMIN_PANEL_USERNAME and _verify_password(password, effective_password):
        crud.record_login_attempt(db, ip, True)
        resp = RedirectResponse("/admin/", 302)
        resp.set_cookie(COOKIE_NAME, create_token({"sub": username, "role": "superadmin"}),
                        httponly=True, max_age=TOKEN_EXPIRE_MINUTES*60, samesite="lax")
        logger.info(f"Admin login: {username}")
        return resp

    crud.record_login_attempt(db, ip, False)
    left = max(0, 5 - crud.get_failed_attempts_count(db, ip))
    msg = "15 daqiqa kuting." if left == 0 else f"Noto'g'ri! Qoldi: {left}"
    return templates.TemplateResponse("login.html", {"request": request, "error": msg}, status_code=400)


@router.get("/auth")
async def auth_auto_login(request: Request, token: str):
    """Telegram WebApp orqali avto-login uchun token tekshiruvi"""
    try:
        p = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        role = p.get("role", "client")
        username = p.get("sub", "TelegramUser")
        
        resp = RedirectResponse("/admin/", 302)
        resp.set_cookie(COOKIE_NAME, create_token({"sub": username, "role": role}),
                        httponly=True, max_age=TOKEN_EXPIRE_MINUTES*60, samesite="lax")
        return resp
    except InvalidTokenError:
        return RedirectResponse("/admin/login?error=Yaroqsiz_havola", 302)


@router.get("/logout")
async def logout():
    r = RedirectResponse("/admin/login", 302)
    r.delete_cookie(COOKIE_NAME)
    return r

# ======================= WIZARD =======================
@router.get("/wizard")
async def setup_wizard_get(request: Request, db: Session = Depends(get_db)):
    """Setup wizard sahifasi (avtorizatsiyasiz ham ko'rish mumkin)."""
    
    step_param = request.query_params.get("step", "1")
    step = int(step_param) if step_param.isdigit() else 1
    
    # Agar admin_chat_id bor bo'lsa, demak wizard to'liq tugatilgan
    is_wizard_done = crud.get_bot_config(db, "ADMIN_CHAT_ID")
    if is_wizard_done and step != 5:
        # Check login
        token = request.cookies.get(COOKIE_NAME)
        if not token:
            return RedirectResponse("/admin/login", 302)
            
    error = request.query_params.get("error", "")
    return templates.TemplateResponse("wizard.html", {
        "request": request, "step": step, "error": error
    })

@router.post("/wizard")
async def setup_wizard_post(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    step = int(form.get("step", 1))
    
    if step == 1:
        token = form.get("bot_token", "").strip()
        if not token or ":" not in token:
            return RedirectResponse("/admin/wizard?step=1&error=Noto'g'ri+token", 302)
        crud.set_bot_config(db, "BOT_TOKEN", token, "wizard")
        return RedirectResponse("/admin/wizard?step=2", 302)
        
    elif step == 2:
        provider = form.get("ai_provider", "groq")
        api_key = form.get("ai_api_key", "").strip()
        model = form.get("ai_model", "").strip()
        base_url = form.get("ai_base_url", "").strip()
        
        if not api_key:
            return RedirectResponse("/admin/wizard?step=2&error=API+kalit+kerak", 302)
            
        crud.set_bot_config(db, "AI_PROVIDER", provider, "wizard")
        crud.set_bot_config(db, "AI_API_KEY", api_key, "wizard")
        if model:
            crud.set_bot_config(db, "AI_MODEL", model, "wizard")
        if base_url and provider == "custom":
            crud.set_bot_config(db, "AI_BASE_URL", base_url, "wizard")
            
        return RedirectResponse("/admin/wizard?step=3", 302)
        
    elif step == 3:
        b_name = form.get("business_name", "").strip()
        prompt = form.get("system_prompt", "").strip()
        
        if not b_name or not prompt:
            return RedirectResponse("/admin/wizard?step=3&error=Ma'lumot+yetishmayapti", 302)
            
        crud.set_setting(db, "business_name", b_name)
        crud.set_setting(db, "system_prompt", prompt)
        return RedirectResponse("/admin/wizard?step=4", 302)
        
    elif step == 4:
        admin_id = form.get("admin_chat_id", "").strip()
        if not admin_id or not admin_id.isdigit():
            return RedirectResponse("/admin/wizard?step=4&error=ID+faqat+raqam+bo'lishi+kerak", 302)
            
        crud.set_bot_config(db, "ADMIN_CHAT_ID", admin_id, "wizard")
        
        # Botni fonda ishga tushirib yuborish (main.py dan)
        try:
            from main import restart_bot
            token = crud.get_bot_config(db, "BOT_TOKEN")
            asyncio.create_task(restart_bot(request.app, token))
        except Exception as e:
            logger.error(f"Wizard restart bot failed: {e}")
            
        return RedirectResponse("/admin/wizard?step=5", 302)
        
    return RedirectResponse("/admin/wizard?step=1", 302)
# ======================================================


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    try:
        bot_configured = bool(crud.get_bot_config(db, "BOT_TOKEN"))
        return templates.TemplateResponse("dashboard.html", {
            "request": request, "admin": admin,
            "bot_configured": bot_configured,
            "total_users": len(crud.get_all_users(db)),
            "total_kb": len(crud.get_all_knowledge_entries(db)),
            "pending_escalations": len(crud.get_escalations_by_status(db, EscalationStatus.pending)),
            "total_escalations": len(crud.get_escalations_by_status(db)),
            "pending_orders": len(crud.get_orders_by_status(db, OrderStatus.tolov_yuborildi)),
            "total_orders": len(crud.get_orders_by_status(db)),
            "token_stats": crud.get_dashboard_token_stats(db),
        })
    except Exception as e:
        logger.error(f"Dashboard: {e}", exc_info=True)
        raise HTTPException(500, "Server xatosi")


@router.get("/bot-settings", response_class=HTMLResponse)
async def bot_settings_page(request: Request, admin: dict = Depends(require_auth),
                             db: Session = Depends(get_db),
                             success: Optional[str] = None, error: Optional[str] = None):
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)

    masked = crud.get_all_bot_configs_masked(db)
    audit_log = crud.get_config_audit_log(db, limit=20)
    required_channels = crud.get_setting(db, "required_channels", "")
    return templates.TemplateResponse("bot_settings.html", {
        "request": request, "admin": admin, "masked": masked,
        "audit_log": audit_log, "success": success, "error": error,
        "required_channels": required_channels,
    })


@router.post("/bot-settings")
async def bot_settings_save(request: Request, admin: dict = Depends(require_auth),
                             db: Session = Depends(get_db),
                             bot_token: str = Form(""), ai_api_key: str = Form(""),
                             ai_provider: str = Form(""), ai_model: str = Form(""),
                             ai_base_url: str = Form(""),
                             admin_chat_id: str = Form(""), required_channels: str = Form("")):
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)
    
    saved = []
    token_changed = False
    admin_name = admin.get("username", "admin")
    if bot_token.strip():
        crud.set_bot_config(db, "BOT_TOKEN", bot_token.strip(), admin_name); saved.append("BOT_TOKEN"); token_changed = True
    if ai_api_key.strip():
        crud.set_bot_config(db, "AI_API_KEY", ai_api_key.strip(), admin_name); saved.append("AI_API_KEY")
    if ai_provider.strip():
        crud.set_bot_config(db, "AI_PROVIDER", ai_provider.strip(), admin_name); saved.append("AI_PROVIDER")
    if ai_model.strip():
        crud.set_bot_config(db, "AI_MODEL", ai_model.strip(), admin_name); saved.append("AI_MODEL")
    if ai_base_url.strip():
        crud.set_bot_config(db, "AI_BASE_URL", ai_base_url.strip(), admin_name); saved.append("AI_BASE_URL")
    if admin_chat_id.strip():
        crud.set_bot_config(db, "ADMIN_CHAT_ID", admin_chat_id.strip(), admin_name); saved.append("ADMIN_CHAT_ID")
    # REQUIRED_CHANNELS oddiy matn — shifrlashsiz
    if required_channels.strip():
        crud.set_setting(db, "required_channels", required_channels.strip()); saved.append("REQUIRED_CHANNELS")
        return RedirectResponse("/admin/bot-settings?error=Maydon+to'ldirilmadi", 302)
    
    if token_changed:
        try:
            from main import restart_bot
            await restart_bot(request.app, bot_token.strip())
        except Exception as e:
            logger.error(f"restart_bot: {e}")
            
    return RedirectResponse(f"/admin/bot-settings?success={'_'.join(saved)}+saqlandi", 302)


@router.post("/bot-settings/update-one")
async def bot_settings_update_one(request: Request, admin: dict = Depends(require_auth),
                                   db: Session = Depends(get_db),
                                   field: str = Form(...), value: str = Form("")):
    """Bitta kalitni alohida saqlash (inline edit tugmasi uchun)."""
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)
    
    admin_name = admin.get("username", "admin")
    v = value.strip()
    
    if field == "bot_token" and v:
        crud.set_bot_config(db, "BOT_TOKEN", v, admin_name)
        try:
            from main import restart_bot
            await restart_bot(request.app, v)
        except Exception as e:
            logger.error(f"restart_bot: {e}")
        return RedirectResponse("/admin/bot-settings?success=BOT_TOKEN+saqlandi", 302)
    
    elif field == "ai_api_key" and v:
        crud.set_bot_config(db, "AI_API_KEY", v, admin_name)
        return RedirectResponse("/admin/bot-settings?success=AI_API_KEY+saqlandi", 302)
    
    elif field == "ai_provider" and v:
        crud.set_bot_config(db, "AI_PROVIDER", v, admin_name)
        return RedirectResponse("/admin/bot-settings?success=AI_PROVIDER+saqlandi", 302)
        
    elif field == "ai_model" and v:
        crud.set_bot_config(db, "AI_MODEL", v, admin_name)
        return RedirectResponse("/admin/bot-settings?success=AI_MODEL+saqlandi", 302)
        
    elif field == "ai_base_url" and v:
        crud.set_bot_config(db, "AI_BASE_URL", v, admin_name)
        return RedirectResponse("/admin/bot-settings?success=AI_BASE_URL+saqlandi", 302)
    
    elif field == "admin_chat_id" and v:
        crud.set_bot_config(db, "ADMIN_CHAT_ID", v, admin_name)
        return RedirectResponse("/admin/bot-settings?success=ADMIN_CHAT_ID+saqlandi", 302)
    
    elif field == "required_channels":
        crud.set_setting(db, "required_channels", v)
        msg = "Kanallar+saqlandi" if v else "Majburiy+obuna+o'chirildi"
        return RedirectResponse(f"/admin/bot-settings?success={msg}", 302)
    
    elif field == "admin_password" and v:
        if len(v) < 6:
            return RedirectResponse("/admin/bot-settings?error=Password+kamida+6+belgi+bolishi+kerak", 302)
        from database.crud import _hash_password
        new_hash = _hash_password(v)
        crud.set_setting(db, "admin_panel_password", new_hash)
        return RedirectResponse("/admin/bot-settings?success=Password+yangilandi", 302)
    
    return RedirectResponse("/admin/bot-settings?error=Qiymat+kiritilmadi", 302)


@router.post("/bot-settings/reset")
async def bot_settings_reset(request: Request, admin: dict = Depends(require_auth),
                              db: Session = Depends(get_db)):
    """Foydalanuvchi ma'lumotlarini tozalash (yangi mijozga topshirishdan oldin)."""
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)
    try:
        import shutil, os, asyncio
        from database.models import (Conversation, Escalation, Order, Broadcast,
                                      LoginAttempt, ConfigAuditLog, BotConfig, AdminSetting, KnowledgeBase)

        # 1. Birinchi — Telegramdan botni to'xtatish
        app = request.app
        polling_task = getattr(app.state, "polling_task", None)
        if polling_task and not polling_task.done():
            polling_task.cancel()
            try:
                await polling_task
            except (asyncio.CancelledError, Exception):
                pass
            app.state.polling_task = None

        bot = getattr(app.state, "bot_instance", None)
        if bot:
            try:
                await bot.delete_webhook(drop_pending_updates=True)
            except Exception:
                pass
            try:
                await bot.session.close()
            except Exception:
                pass
            app.state.bot_instance = None

        logger.info("FACTORY RESET: Bot to'xtatildi. Ma'lumotlar o'chirilmoqda...")

        # 2. Barcha ma'lumotlarni o'chirish
        db.query(Conversation).delete()
        db.query(Order).delete()
        db.query(Escalation).delete()
        db.query(Broadcast).delete()
        db.query(LoginAttempt).delete()
        db.query(ConfigAuditLog).delete()
        db.query(BotConfig).delete()
        db.query(AdminSetting).delete()
        db.query(KnowledgeBase).delete()
        db.commit()

        if os.path.exists("data/broadcasts"):
            shutil.rmtree("data/broadcasts")
        if os.path.exists("data/payment_photos"):
            shutil.rmtree("data/payment_photos")
        os.makedirs("data/broadcasts", exist_ok=True)
        os.makedirs("data/payment_photos", exist_ok=True)

        logger.info("FACTORY RESET: Hammasi o'chirildi. Server o'chirilmoqda...")

        # 3. Serverni o'chirish (Railway auto-restart qiladi, local uchun start.bat ishlatiladi)
        import threading
        threading.Timer(0.3, os._exit, args=[0]).start()

        return RedirectResponse("/admin/login", 302)
    except Exception as e:
        db.rollback()
        logger.error(f"Reset xatosi: {e}", exc_info=True)
        return RedirectResponse(f"/admin/bot-settings?error=Xato:+{str(e)[:50]}", 302)


@router.get("/knowledge", response_class=HTMLResponse)
async def knowledge_list(request: Request, admin: str = Depends(require_auth),
                          db: Session = Depends(get_db),
                          success: Optional[str] = None, error: Optional[str] = None):
    entries = crud.get_all_knowledge_entries(db)
    return templates.TemplateResponse("knowledge_list.html",
        {"request": request, "admin": admin, "entries": entries, "success": success, "error": error})

@router.post("/knowledge/add")
async def knowledge_add(request: Request, admin: str = Depends(require_auth),
                         title: str = Form(...), content: str = Form(...),
                         keywords: str = Form(""), db: Session = Depends(get_db)):
    crud.create_knowledge_entry(db, title=title, content=content, keywords=keywords)
    return RedirectResponse("/admin/knowledge?success=Qoshildi", 302)

@router.post("/knowledge/import-csv")
async def knowledge_import_csv(request: Request, admin: str = Depends(require_auth),
                                file: UploadFile = File(...), db: Session = Depends(get_db)):
    fname = (file.filename or "").lower()
    if not (fname.endswith(".csv") or fname.endswith(".xlsx")):
        return RedirectResponse("/admin/knowledge?error=Iltimos, .csv yoki .xlsx formatdagi fayl yuklang", 302)
    contents = await file.read()
    rows = []
    if fname.endswith(".csv"):
        try: txt = contents.decode("utf-8-sig")
        except: txt = contents.decode("windows-1251", errors="replace")
        
        delimiter = ","
        if ";" in txt.split("\n")[0]:
            delimiter = ";"
            
        reader = list(csv.reader(io.StringIO(txt), delimiter=delimiter))
        if not reader or not reader[0]:
            return RedirectResponse("/admin/knowledge?error=Fayl bo'sh", 302)
            
        fn = [str(f).strip().lower().replace('\ufeff', '') for f in reader[0]]
        
        # Ustunlarni topish
        ti = fn.index("title") if "title" in fn else 0
        ci = fn.index("content") if "content" in fn else (1 if len(fn)>1 else -1)
        ki = fn.index("keywords") if "keywords" in fn else (2 if len(fn)>2 else -1)
        
        if ci == -1:
             return RedirectResponse("/admin/knowledge?error=Faylda kamida 2 ta ustun bo'lishi kerak (Sarlavha va Content)", 302)
             
        for row in reader[1:]:
            if not any(row): continue
            def _c(i): return str(row[i]).strip() if i >= 0 and i < len(row) and row[i] else ""
            rows.append({"title": _c(ti), "content": _c(ci), "keywords": _c(ki)})
    else:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
            ws = wb.active
            all_r = list(ws.iter_rows(values_only=True))
            wb.close()
        except Exception as e:
            return RedirectResponse(f"/admin/knowledge?error=Excel o'qishda xato: {e}", 302)
            
        if not all_r: 
            return RedirectResponse("/admin/knowledge?error=Excel fayl bo'sh", 302)
            
        header_row_index = -1
        hdrs = []
        for idx, row in enumerate(all_r):
            if any(row):
                hdrs = [str(h).strip().lower().replace('\ufeff', '') if h else "" for h in row]
                header_row_index = idx
                break
                
        if header_row_index == -1 or len(hdrs) < 2:
            return RedirectResponse("/admin/knowledge?error=Excel faylida kamida 2 ta ustun bo'lishi kerak.", 302)
            
        ti = hdrs.index("title") if "title" in hdrs else 0
        ci = hdrs.index("content") if "content" in hdrs else 1
        ki = hdrs.index("keywords") if "keywords" in hdrs else (2 if len(hdrs)>2 else -1)
        
        for row in all_r[header_row_index+1:]:
            if not any(row): continue
            def _c(i): return str(row[i]).strip() if i >= 0 and i < len(row) and row[i] else ""
            rows.append({"title": _c(ti), "content": _c(ci), "keywords": _c(ki)})
            
    added = skipped = 0
    for row in rows:
        if row["title"] and row["content"]:
            crud.create_knowledge_entry(db, **row)
            added += 1
        else: 
            skipped += 1
    return RedirectResponse(f"/admin/knowledge?success={added} ta ma'lumot import qilindi.", 302)

@router.get("/knowledge/{eid}/edit", response_class=HTMLResponse)
async def kb_edit(request: Request, eid: int, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    e = crud.get_knowledge_entry(db, eid)
    if not e: raise HTTPException(404)
    return templates.TemplateResponse("knowledge_edit.html", {"request": request, "admin": admin, "entry": e})

@router.post("/knowledge/{eid}/edit")
async def kb_edit_save(request: Request, eid: int, admin: str = Depends(require_auth),
                        title: str = Form(...), content: str = Form(...), keywords: str = Form(""),
                        db: Session = Depends(get_db)):
    if not crud.update_knowledge_entry(db, eid, title=title, content=content, keywords=keywords):
        raise HTTPException(404)
    return RedirectResponse("/admin/knowledge?success=Yangilandi", 302)

@router.post("/knowledge/{eid}/delete")
async def kb_delete(request: Request, eid: int, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    if not crud.delete_knowledge_entry(db, eid): raise HTTPException(404)
    return RedirectResponse("/admin/knowledge?success=Ochirildi", 302)


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, admin: dict = Depends(require_auth),
                          db: Session = Depends(get_db), success: Optional[str] = None):
    return templates.TemplateResponse("settings.html", {
        "request": request, "admin": admin,
        "system_prompt": crud.get_system_prompt(db), "success": success})

@router.post("/settings")
async def settings_save(request: Request, admin: dict = Depends(require_auth),
                         system_prompt: str = Form(...), db: Session = Depends(get_db)):
    crud.set_setting(db, "system_prompt", system_prompt)
    return RedirectResponse("/admin/settings?success=Saqlandi", 302)

@router.get("/users", response_class=HTMLResponse)
async def users_list(request: Request, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    users = crud.get_all_users(db)
    blocked_users = crud.get_all_blocked_users(db)
    return templates.TemplateResponse("users_list.html",
        {"request": request, "admin": admin, "user_ids": users, "blocked_users": blocked_users})

@router.post("/users/{uid}/block")
async def block_user_endpoint(request: Request, uid: int, admin: dict = Depends(require_auth), db: Session = Depends(get_db)):
    admin_name = admin.get("username", "admin")
    crud.block_user(db, uid, blocked_by=admin_name, reason="Admin panel orqali")
    return RedirectResponse("/admin/users", 302)

@router.post("/users/{uid}/unblock")
async def unblock_user_endpoint(request: Request, uid: int, admin: dict = Depends(require_auth), db: Session = Depends(get_db)):
    crud.unblock_user(db, uid)
    bot = getattr(request.app.state, "bot_instance", None)
    if bot:
        import asyncio
        from bot.keyboards import get_main_menu_keyboard
        try:
            await asyncio.wait_for(bot.send_message(
                chat_id=uid,
                text="✅ Siz blokdan chiqarildingiz. Endi AI bilan suhbat ham ishlaydi.",
                reply_markup=get_main_menu_keyboard()
            ), timeout=10)
        except Exception:
            pass
    return RedirectResponse("/admin/users", 302)

@router.get("/users/{uid}", response_class=HTMLResponse)
async def user_hist(request: Request, uid: int, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    return templates.TemplateResponse("user_history.html",
        {"request": request, "admin": admin, "user_id": uid,
         "history": crud.get_conversation_history(db, uid)})

@router.get("/statistics", response_class=HTMLResponse)
async def statistics_page(request: Request, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    stats = crud.get_token_usage_stats(db)
    return templates.TemplateResponse("statistics.html",
        {"request": request, "admin": admin, "stats": stats})

@router.get("/escalations", response_class=HTMLResponse)
async def esc_list(request: Request, admin: str = Depends(require_auth), db: Session = Depends(get_db),
                    filter_status: Optional[str] = None, success: Optional[str] = None):
    sf = EscalationStatus(filter_status) if filter_status and filter_status in [s.value for s in EscalationStatus] else None
    return templates.TemplateResponse("escalations_list.html", {
        "request": request, "admin": admin,
        "escalations": crud.get_escalations_by_status(db, sf),
        "filter_status": filter_status, "statuses": [s.value for s in EscalationStatus], "success": success})

@router.post("/escalations/{eid}/reply")
async def esc_reply(request: Request, eid: int, admin: str = Depends(require_auth),
                     reply_text: str = Form(...), db: Session = Depends(get_db)):
    esc = crud.get_escalation(db, eid)
    if not esc: raise HTTPException(404)
    bot = getattr(request.app.state, "bot_instance", None)
    if bot:
        try:
            await asyncio.wait_for(bot.send_message(esc.user_id, f"👤 <b>Operator:</b>\n\n{reply_text}", parse_mode="HTML"), timeout=10)
        except Exception as e:
            logger.error(f"Esc reply send: {e}")
    crud.update_escalation_reply(db, eid, reply_text)
    return RedirectResponse("/admin/escalations?success=Yuborildi", 302)

@router.get("/orders", response_class=HTMLResponse)
async def orders_list(request: Request, admin: str = Depends(require_auth), db: Session = Depends(get_db),
                       filter_status: Optional[str] = None, success: Optional[str] = None):
    hf = OrderStatus(filter_status) if filter_status and filter_status in [s.value for s in OrderStatus] else None
    return templates.TemplateResponse("orders_list.html", {
        "request": request, "admin": admin,
        "orders": crud.get_orders_by_status(db, hf),
        "filter_status": filter_status, "statuses": [s.value for s in OrderStatus],
        "success": success, "OrderStatus": OrderStatus})

@router.post("/orders/{oid}/tasdiqla")
async def order_ok(request: Request, oid: int, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    o = crud.update_order_status(db, oid, OrderStatus.tasdiqlandi)
    if not o: raise HTTPException(404)
    bot = getattr(request.app.state, "bot_instance", None)
    if bot:
        try:
            await asyncio.wait_for(bot.send_message(o.user_id, f"✅ Buyurtma #{o.id} tasdiqlandi! Rahmat.", parse_mode="HTML"), timeout=10)
        except Exception: pass
    return RedirectResponse("/admin/orders?success=Tasdiqlandi", 302)

@router.post("/orders/{oid}/radet")
async def order_no(request: Request, oid: int, admin: str = Depends(require_auth),
                    sabab: str = Form(""), db: Session = Depends(get_db)):
    o = crud.update_order_status(db, oid, OrderStatus.rad_etildi, admin_note=sabab)
    if not o: raise HTTPException(404)
    bot = getattr(request.app.state, "bot_instance", None)
    if bot:
        matn = f"❌ Buyurtma #{o.id} rad etildi." + (f"\nReason: {sabab}" if sabab else "")
        try:
            await asyncio.wait_for(bot.send_message(o.user_id, matn, parse_mode="HTML"), timeout=10)
        except Exception: pass
    return RedirectResponse("/admin/orders?success=Rad+etildi", 302)


# ─── BROADCAST ────────────────────────────────────────────────────────────────

@router.get("/broadcast", response_class=HTMLResponse)
async def broadcast_page(request: Request, admin: str = Depends(require_auth),
                          db: Session = Depends(get_db),
                          success: Optional[str] = None, error: Optional[str] = None):
    broadcasts = crud.get_all_broadcasts(db)
    total_users = len(crud.get_all_users(db))
    return templates.TemplateResponse("broadcast.html", {
        "request": request, "admin": admin,
        "broadcasts": broadcasts, "total_users": total_users,
        "success": success, "error": error,
    })


@router.post("/broadcast")
async def broadcast_send(request: Request, bg: BackgroundTasks,
                          admin: str = Depends(require_auth),
                          db: Session = Depends(get_db),
                          message_text: str = Form(...),
                          image_file: UploadFile = File(None)):
    if not message_text.strip():
        return RedirectResponse("/admin/broadcast?error=Matn+bosh", 302)
        
    image_path = None
    if image_file and image_file.filename:
        import os
        from pathlib import Path
        import time
        os.makedirs("data/broadcasts", exist_ok=True)
        ext = os.path.splitext(image_file.filename)[1] or ".jpg"
        file_path = f"data/broadcasts/img_{int(time.time())}{ext}"
        with open(file_path, "wb") as f:
            f.write(await image_file.read())
        image_path = file_path

    broadcast = crud.create_broadcast(db, message_text=message_text.strip(),
                                       image_file_id=image_path)
    bot = getattr(request.app.state, "bot_instance", None)
    if bot:
        from services.broadcast_service import send_broadcast
        bg.add_task(send_broadcast, bot, broadcast.id)
        admin_name = admin.get("username", "admin") if isinstance(admin, dict) else str(admin)
        logger.info(f"Broadcast #{broadcast.id} boshlandi. Admin: {admin_name}")
    return RedirectResponse(f"/admin/broadcast?success=Broadcast+{broadcast.id}+yuborilmoqda", 302)

@router.get("/users/export")
async def export_users(admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    """Barcha foydalanuvchilar va suhbatlarni CSV (Excel o'qiydigan) formatida yuklab olish."""
    from fastapi.responses import StreamingResponse
    import io, csv
    from database.models import Conversation
    
    # Barcha xabarlarni olish
    conversations = db.query(Conversation).order_by(Conversation.user_id, Conversation.created_at).all()
    
    output = io.StringIO()
    # Excel UTF-8 ni to'g'ri o'qishi uchun BOM qo'shamiz
    output.write('\ufeff')
    writer = csv.writer(output, delimiter=';') # Yevropa/MDH davlatlari excelida ';' ishlatiladi
    
    # Sarlavha
    writer.writerow(["Foydalanuvchi ID", "Kim tomondan", "Xabar", "Timei"])
    
    for c in conversations:
        role = "Mijoz" if c.role == "user" else "Bot/Operator"
        writer.writerow([c.user_id, role, c.message.replace('\n', ' '), c.created_at.strftime("%Y-%m-%d %H:%M:%S")])
        
    output.seek(0)
    response = StreamingResponse(iter([output.getvalue()]), media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=suhbatlar_tarixi.csv"
    return response


@router.get("/broadcast/{bid}/status")
async def broadcast_status(bid: int, admin: str = Depends(require_auth), db: Session = Depends(get_db)):
    """AJAX orqali broadcast holatini olish."""
    from fastapi.responses import JSONResponse
    b = crud.get_broadcast(db, bid)
    if not b:
        return JSONResponse({"error": "topilmadi"}, status_code=404)
    return JSONResponse({
        "id": b.id, "status": b.status,
        "sent": b.sent_count, "failed": b.failed_count, "total": b.total_users,
    })


# ─── FACTORY RESET (Tizimni to'liq tozalash) ─────────────────────────────────

@router.get("/factory-reset", response_class=HTMLResponse)
async def factory_reset_page(request: Request, admin: dict = Depends(require_auth)):
    """Factory reset tasdiqlash sahifasi."""
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)
    return templates.TemplateResponse("factory_reset.html", {"request": request, "admin": admin})


@router.post("/factory-reset/execute")
async def factory_reset_execute(
    request: Request,
    admin: dict = Depends(require_auth),
    db: Session = Depends(get_db),
    confirm_password: str = Form(...),
):
    """
    FACTORY RESET — to'liq tizim tozalash:
    1. Avval Excel backup yaratiladi va yuklanadi
    2. Barcha biznes ma'lumotlari o'chiriladi
    3. Bot config (token, API key) ham o'chiriladi
    4. Login sahifasiga yo'naltiriladi

    SAQLANADI: admin_settings (parol, system_prompt) — admin kira olishi uchun
    """
    if admin.get("role") != "superadmin":
        return RedirectResponse("/admin/?error=Ruxsat+yoq", 302)

    # Passwordni tekshirish
    db_password = crud.get_setting(db, "admin_panel_password", "")
    effective_password = db_password if db_password else ADMIN_PANEL_PASSWORD
    if not _verify_password(confirm_password, effective_password):
        return templates.TemplateResponse(
            "factory_reset.html",
            {"request": request, "admin": admin, "error": "❌ Password noto'g'ri! Qayta urinib ko'ring."},
            status_code=400,
        )

    # ─── 1. EXCEL BACKUP yaratish ─────────────────────────────────────────────
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from database.models import (
            Conversation, Order, KnowledgeBase, Escalation,
            BotConfig, LoginAttempt, ConfigAuditLog, Broadcast
        )
        from services.encryption import decrypt

        wb = openpyxl.Workbook()

        # Sarlavha uslubi
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")

        def _style_header(ws, headers):
            ws.append(headers)
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center")

        # 1. Conversations
        ws1 = wb.active
        ws1.title = "Conversations"
        _style_header(ws1, ["ID", "User ID", "Rol", "Xabar", "Time"])
        for c in db.query(Conversation).order_by(Conversation.created_at).all():
            ws1.append([c.id, c.user_id, c.role, c.message, str(c.created_at)])

        # 2. Orders
        ws2 = wb.create_sheet("Orders")
        _style_header(ws2, ["ID", "User ID", "Mahsulot", "Miqdor", "Narx", "Holat", "Time"])
        for o in db.query(Order).order_by(Order.created_at).all():
            ws2.append([o.id, o.user_id, o.mahsulot_nomi, o.miqdor,
                        str(o.narx or ""), o.holat.value, str(o.created_at)])

        # 3. Knowledge Base
        ws3 = wb.create_sheet("Knowledge Base")
        _style_header(ws3, ["ID", "Sarlavha", "Content", "Key so'zlar", "Yaratildi"])
        for k in db.query(KnowledgeBase).order_by(KnowledgeBase.id).all():
            ws3.append([k.id, k.title, k.content, k.keywords, str(k.created_at)])

        # 4. Escalations
        ws4 = wb.create_sheet("Escalations")
        _style_header(ws4, ["ID", "User ID", "Xabar", "Operator javobi", "Status", "Time"])
        for e in db.query(Escalation).order_by(Escalation.created_at).all():
            ws4.append([e.id, e.user_id, e.user_message,
                        e.operator_reply or "", e.status.value, str(e.created_at)])

        # 5. Bot Config (ochiq holda — backup uchun kerak)
        ws5 = wb.create_sheet("Bot Config")
        _style_header(ws5, ["Key", "Qiymat (ochiq)", "Yangilandi"])
        for bc in db.query(BotConfig).all():
            decrypted_val = decrypt(bc.encrypted_value)
            ws5.append([bc.key_name, decrypted_val, str(bc.updated_at)])

        # 6. Users ro'yxati
        ws6 = wb.create_sheet("Users")
        _style_header(ws6, ["User ID", "Birinchi xabar vaqti"])
        from sqlalchemy import func
        users = (
            db.query(Conversation.user_id, func.min(Conversation.created_at))
            .group_by(Conversation.user_id)
            .all()
        )
        for uid, first_seen in users:
            ws6.append([uid, str(first_seen)])

        # Excel faylni vaqtinchalik joyga yozish
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"backup_{ts}.xlsx"
        tmp_dir = tempfile.gettempdir()
        backup_path = os.path.join(tmp_dir, backup_filename)
        wb.save(backup_path)
        logger.info(f"Factory reset backup yaratildi: {backup_path}")

    except Exception as e:
        logger.error(f"Backup yaratishda xato: {e}", exc_info=True)
        return templates.TemplateResponse(
            "factory_reset.html",
            {"request": request, "admin": admin,
             "error": f"❌ Backup yaratishda xato: {str(e)[:100]}. Tozalash bekor qilindi."},
            status_code=500,
        )

    # ─── 2. MA'LUMOTLARNI O'CHIRISH ───────────────────────────────────────────
    try:
        from database.models import (
            Conversation, Order, KnowledgeBase, Escalation,
            BotConfig, LoginAttempt, ConfigAuditLog, Broadcast
        )

        del_conv   = db.query(Conversation).delete()
        del_orders = db.query(Order).delete()
        del_kb     = db.query(KnowledgeBase).delete()
        del_esc    = db.query(Escalation).delete()
        del_bc     = db.query(BotConfig).delete()       # Token, API key o'chiriladi
        del_audit  = db.query(ConfigAuditLog).delete()
        del_login  = db.query(LoginAttempt).delete()
        del_broad  = db.query(Broadcast).delete()
        # admin_settings O'CHIRILMAYDI — admin kirish uchun parol saqlanadi

        db.commit()

        # Broadcast rasm fayllarini o'chirish
        if os.path.exists("data/broadcasts"):
            shutil.rmtree("data/broadcasts")
            os.makedirs("data/broadcasts", exist_ok=True)

        # Payment foto fayllarini o'chirish
        if os.path.exists("data/payment_photos"):
            shutil.rmtree("data/payment_photos")
            os.makedirs("data/payment_photos", exist_ok=True)

        logger.info(
            f"FACTORY RESET bajarildi | admin: {admin.get('username')} | "
            f"conv={del_conv}, orders={del_orders}, kb={del_kb}, esc={del_esc}, "
            f"config={del_bc}, audit={del_audit}, broad={del_broad}"
        )

    except Exception as e:
        db.rollback()
        logger.error(f"Factory reset o'chirishda xato: {e}", exc_info=True)
        return templates.TemplateResponse(
            "factory_reset.html",
            {"request": request, "admin": admin,
             "error": f"❌ Tozalashda xato: {str(e)[:100]}. Backup yaratildi, lekin o'chirish to'liq bajarilmadi."},
            status_code=500,
        )

    # ─── 3. BOT ni to'xtatish (config yo'q bo'lsa bot ishlamaydi) ─────────────
    try:
        polling_task = getattr(request.app.state, "polling_task", None)
        if polling_task and not polling_task.done():
            polling_task.cancel()
        old_bot = getattr(request.app.state, "bot_instance", None)
        if old_bot:
            try:
                await old_bot.delete_webhook(drop_pending_updates=True)
            except Exception:
                pass
            try:
                await old_bot.session.close()
            except Exception:
                pass
        request.app.state.bot_instance = None
        request.app.state.polling_task = None
    except Exception as e:
        logger.warning(f"Bot to'xtatishda xato (kritik emas): {e}")

    # ─── 4. Excel backup yuborish, cookie o'chirish, serverni to'xtatish
    import threading
    threading.Timer(0.3, os._exit, args=[0]).start()

    response = FileResponse(
        path=backup_path,
        filename=backup_filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={backup_filename}"},
    )
    response.delete_cookie(COOKIE_NAME)
    return response
