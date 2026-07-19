"""Bosqich 0: To'liq loyiha inventari va sintaksis tekshiruvi"""
import ast, os, sys

BASE = r"C:\Users\Baxriddinov Jasurbek\Desktop\yangi"

def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()

PY_FILES = [
    "main.py",
    "config.py",
    "admin/__init__.py",
    "admin/routes.py",
    "bot/__init__.py",
    "bot/handlers.py",
    "bot/keyboards.py",
    "bot/states.py",
    "database/__init__.py",
    "database/crud.py",
    "database/db.py",
    "database/models.py",
    "services/__init__.py",
    "services/ai_provider.py",
    "services/broadcast_service.py",
    "services/encryption.py",
    "services/openai_service.py",
    "services/rag_service.py",
]

print(f"{'FAYL':<40} {'QATORLAR':>8} {'SINTAKSIS':>12}")
print("-" * 62)

errors = []
for rel in PY_FILES:
    path = os.path.join(BASE, rel)
    try:
        with open(path, encoding="utf-8") as f:
            src = f.read()
        lines = src.count("\n") + 1
        try:
            ast.parse(src)
            status = "✅ OK"
        except SyntaxError as e:
            status = f"❌ Line {e.lineno}: {e.msg}"
            errors.append((rel, e))
    except FileNotFoundError:
        lines = 0
        status = "❌ TOPILMADI"
        errors.append((rel, "not found"))
    print(f"{rel:<40} {lines:>8} {status:>12}")

print()
if errors:
    print("=== XATOLAR ===")
    for f, e in errors:
        print(f"  {f}: {e}")
else:
    print("✅ Barcha Python fayllar sintaksisga ko'ra to'g'ri.")

# Check specific features
print()
print("=== FUNKSIYA HOLATLARI ===")

# 1. ai_provider.py
ap = os.path.join(BASE, "services/ai_provider.py")
with open(ap) as f: content = f.read()
print(f"ai_provider.py: {'✅ BOR' if 'GeminiProvider' in content else '❌ YOQ'} (GeminiProvider), {'✅' if 'OpenAICompatibleProvider' in content else '❌'} (OpenAICompatibleProvider)")

# 2. handlers.py import
h = os.path.join(BASE, "bot/handlers.py")
with open(h) as f: hcontent = f.read()
print(f"handlers.py AI import: {'✅ ai_provider' if 'from services.ai_provider' in hcontent else ('❌ old openai_service' if 'from services.openai_service' in hcontent else '❌ TOPILMADI')}")

# 3. admin bot-settings for ai fields  
r = os.path.join(BASE, "admin/routes.py")
with open(r) as f: rcontent = f.read()
print(f"admin routes AI_PROVIDER: {'✅ BOR' if 'AI_PROVIDER' in rcontent else '❌ YOQ'}")
print(f"admin routes AI_API_KEY: {'✅ BOR' if 'AI_API_KEY' in rcontent else '❌ YOQ'}")

# 4. bot_settings.html AI fields
bsh = os.path.join(BASE, "admin/templates/bot_settings.html")
with open(bsh) as f: bshcontent = f.read()
print(f"bot_settings.html AI_PROVIDER dropdown: {'✅ BOR' if 'ai_provider' in bshcontent else '❌ YOQ'}")

# 5. requirements.txt
req = os.path.join(BASE, "requirements.txt")
with open(req) as f: reqcontent = f.read()
print(f"requirements.txt google-generativeai: {'✅ BOR' if 'google-generativeai' in reqcontent else '❌ YOQ'}")
print(f"requirements.txt bcrypt: {'✅ BOR' if 'bcrypt' in reqcontent else '❌ YOQ'}")

# 6. .gitignore
gi = os.path.join(BASE, ".gitignore")
with open(gi) as f: gicontent = f.read()
print(f".gitignore .env: {'✅' if '.env' in gicontent else '❌ YOQOLGAN'}")
print(f".gitignore venv/: {'✅' if 'venv/' in gicontent else '❌ YOQOLGAN'}")
print(f".gitignore *.db: {'✅' if '*.db' in gicontent else '❌ YOQOLGAN'}")

# 7. setup wizard — does it exist
sw = os.path.join(BASE, "admin/templates/login.html")
with open(sw) as f: swcontent = f.read()
print(f"Setup Wizard: {'❌ YOQ (faqat oddiy login)' if 'wizard' not in swcontent.lower() else '✅ BOR'}")

# 8. bcrypt in routes
print(f"admin login bcrypt: {'✅ BOR' if 'bcrypt' in rcontent else '❌ YOQ'}")

# 9. broadcast
bc = os.path.join(BASE, "services/broadcast_service.py")
with open(bc) as f: bccontent = f.read()
print(f"broadcast_service.py: {'✅ BOR' if 'async def' in bccontent else '❌'}")

# 10. WAL mode in db.py
db = os.path.join(BASE, "database/db.py")
with open(db) as f: dbcontent = f.read()
print(f"SQLite WAL mode: {'✅ BOR' if 'WAL' in dbcontent or 'wal' in dbcontent.lower() else '❌ YOQ'}")

# 11. /admin Telegram command in handlers.py
print(f"/admin Telegram command: {'✅ BOR' if '/admin' in hcontent else '❌ YOQ'}")

# 12. Semaphore/rate limiting
print(f"AI semaphore/queue: {'✅ BOR' if 'Semaphore' in hcontent or 'semaphore' in hcontent else '❌ YOQ'}")
