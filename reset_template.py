#!/usr/bin/env python3
"""
reset_template.py — Loyihani sof shablon holatiga qaytarish.

Barcha biznes ma'lumotlari, bot sozlamalari (token, API key) va test
yozuvlarini o'chiradi. Admin panel orqali Setup Wizard qayta ishga tushadi.

Ishlatish:
    python reset_template.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _confirm() -> bool:
    print()
    print("DIQQAT: Bu barcha ma'lumotlarni butunlay o'chiradi, orqaga qaytarib bo'lmaydi.")
    print("Davom etasizmi? (ha/yo'q)")
    answer = input("> ").strip().lower()
    return answer == "ha"


def _clear_data_subdir(name: str) -> int:
    """Papka ichidagi fayllarni o'chiradi, .gitkeep saqlanadi."""
    target = ROOT / "data" / name
    target.mkdir(parents=True, exist_ok=True)
    gitkeep = target / ".gitkeep"
    removed = 0
    for item in target.iterdir():
        if item.name == ".gitkeep":
            continue
        if item.is_file():
            item.unlink()
            removed += 1
        elif item.is_dir():
            shutil.rmtree(item)
            removed += 1
    gitkeep.touch(exist_ok=True)
    return removed


def _clear_database() -> dict[str, int]:
    from database.db import get_sync_session
    from database.models import (
        AdminSetting,
        BotConfig,
        Broadcast,
        ConfigAuditLog,
        Conversation,
        Escalation,
        KnowledgeBase,
        LoginAttempt,
        Order,
    )

    tables = [
        ("conversations", Conversation),
        ("knowledge_base", KnowledgeBase),
        ("orders", Order),
        ("escalations", Escalation),
        ("broadcasts", Broadcast),
        ("bot_config", BotConfig),
        ("config_audit_log", ConfigAuditLog),
        ("login_attempts", LoginAttempt),
        ("admin_settings", AdminSetting),
    ]

    counts: dict[str, int] = {}
    with get_sync_session() as db:
        for label, model in tables:
            deleted = db.query(model).delete()
            counts[label] = deleted
        db.commit()
    return counts


def _verify_empty() -> list[str]:
    from database.db import get_sync_session
    from database.models import (
        AdminSetting,
        BotConfig,
        Broadcast,
        ConfigAuditLog,
        Conversation,
        Escalation,
        KnowledgeBase,
        LoginAttempt,
        Order,
    )

    issues: list[str] = []
    models = [
        Conversation,
        KnowledgeBase,
        Order,
        Escalation,
        Broadcast,
        BotConfig,
        ConfigAuditLog,
        LoginAttempt,
        AdminSetting,
    ]
    with get_sync_session() as db:
        for model in models:
            count = db.query(model).count()
            if count:
                issues.append(f"{model.__tablename__}: {count} ta qoldi")
    return issues


def main() -> int:
    if not _confirm():
        print("Bekor qilindi.")
        return 1

    print()
    print("Ma'lumotlar bazasi tozalanmoqda...")
    try:
        counts = _clear_database()
    except Exception as e:
        print(f"XATO: Bazani tozalashda muammo: {e}")
        return 1

    for table, n in counts.items():
        print(f"  - {table}: {n} ta o'chirildi")

    photos = _clear_data_subdir("payment_photos")
    broadcasts = _clear_data_subdir("broadcasts")
    print(f"  - data/payment_photos/: {photos} ta fayl o'chirildi")
    print(f"  - data/broadcasts/: {broadcasts} ta fayl o'chirildi")

    issues = _verify_empty()
    if issues:
        print()
        print("OGOHLANTIRISH: Ba'zi jadvallar hali bo'sh emas:")
        for item in issues:
            print(f"  - {item}")
        return 1

    print()
    print("Loyiha sof shablon holatiga qaytarildi.")
    print("Endi /admin/wizard orqali yangi mijoz uchun sozlashingiz mumkin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
