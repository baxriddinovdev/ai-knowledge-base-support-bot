"""
services/rag_service.py — Knowledge base'dan kontekst qidirish (mini-RAG).

Implementatsiya: keyword-based matching (TF-IDF yoki embedding kerak emas,
oddiy va tez ishlaydi, kichik bazalar uchun yetarli).

Kelajakda embedding-based search qo'shish uchun search_knowledge() funksiyasini
almashtirishingiz mumkin.
"""

import logging
import re
from typing import Optional

from sqlalchemy.orm import Session

from database.crud import get_all_knowledge_entries
from database.models import KnowledgeBase

logger = logging.getLogger(__name__)

# Qaytariladigan maksimal natijalar soni
MAX_RESULTS = 3

# Stopwords — qidirishda e'tiborga olinmaydigan so'zlar
STOPWORDS = {
    "va", "yoki", "bu", "u", "men", "sen", "biz", "siz", "ham",
    "uchun", "bilan", "da", "ga", "ni", "ning", "dan", "dagi",
    "the", "a", "an", "is", "are", "was", "were", "be", "been",
    "have", "has", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare",
    "in", "on", "at", "to", "for", "of", "with", "by", "from",
}

# ─── META-SAVOL FILTRI ────────────────────────────────────────────────────────
# Bu iboralar Knowledge Base'dan QIDIRILMAYDI — to'g'ridan-to'g'ri AI javob beradi
META_QUERY_PATTERNS: list[str] = [
    # Bot identifikatsiyasi
    "sen kimsan", "kim san", "siz kimsiz", "siz kim", "sen kim",
    "kimsan", "kimsiz", "kim bo'lasan", "kim bolasan",
    "bu kim", "bu nima", "bu bot kim",
    "nima qila olasan", "nima qila olasiz", "nima qilaolasan",
    "nimalar qila olasan", "nimalar qila olasiz",
    "nima bilasan", "nima bilasiz",
    "qanday yordam bera olasan", "qanday yordam bera olasiz",
    # Salomlashish
    "salom", "assalomu alaykum", "assalamu alaykum", "salommi",
    "xayrli kun", "xayrli tong", "xayrli kech",
    "hi", "hello", "hey",
    # Minnatdorchilik
    "rahmat", "tashakkur", "sog' bo'l", "raxmat",
    "ok", "okk", "yaxshi", "tushunarli", "tushundim",
    # Xayrlashuv
    "xayr", "ko'rishguncha", "goodbye", "bye",
]


def is_meta_query(text: str) -> bool:
    """
    Foydalanuvchi xabari botning o'ziga qaratilgan (meta) savol
    yoki oddiy salomlashuvmi — tekshiradi.

    **MUHIM**: Agar xabar faqat meta-savoldan iborat bo'lsa
    (masalan, "salom", "kimsan", "rahmat") True qaytaradi.
    Agar xabar aralash bo'lsa (masalan, "salom, kitoblar bormi?"),
    False qaytaradi — KB qidiruvi ishlaydi.

    Agar True qaytarsa, Knowledge Base qidiruvini CHAQIRMANG.
    """
    normalized = text.lower().strip()
    # Tinish belgilarini olib tashlash
    normalized = re.sub(r"[?!.,;:'\"]", "", normalized).strip()

    if not normalized:
        return False

    # Barcha meta-patternlarni va stopwords-ni birlashtirib tekshirish uchun to'plam
    _all_meta_tokens = set(STOPWORDS) | set(META_QUERY_PATTERNS)

    words = normalized.split()

    # QISQA xabarlar (5 so'zgacha): to'liq meta pattern bilan solishtirish
    if len(words) <= 5:
        for pattern in META_QUERY_PATTERNS:
            pattern_lower = pattern.lower()
            if normalized == pattern_lower:
                logger.debug(f"Meta-savol aniqlandi (to'liq mos): '{text}' → pattern: '{pattern}'")
                return True
            # Xabar pattern bilan boshlansa va qolgan qismi faqat meta/stopword bo'lsa
            if normalized.startswith(pattern_lower + " "):
                remaining = normalized[len(pattern_lower):].strip()
                if not remaining or all(w in _all_meta_tokens for w in remaining.split()):
                    logger.debug(f"Meta-savol aniqlandi (faqat meta): '{text}' → pattern: '{pattern}'")
                    return True
    else:
        # UZUN xabarlar (6+ so'z) hech qachon meta hisoblanmaydi (savol bor)
        return False

    # Qo'shimcha: qisqa maxsus meta so'zlarni tekshirish
    meta_words = ["kimsan", "kimsiz", "nima qila olasan", "nima qila olasiz"]
    if len(words) <= 3:
        for word in meta_words:
            if normalized == word or normalized.startswith(word) or normalized.endswith(word):
                logger.debug(f"Meta-so'z aniqlandi: '{word}' in '{text}'")
                return True

    return False


def _tokenize(text: str) -> list[str]:
    """Matnni tokenizatsiya qiladi (kichik harf, maxsus belgilarni olib tashlash)."""
    text = text.lower()
    # Faqat harflar va raqamlarni qoldirish
    tokens = re.findall(r"[a-zA-Z0-9\u0400-\u04FF\u0100-\u024F]+", text)
    # Stopwords va juda qisqa so'zlarni olib tashlash
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def _calculate_score(query_tokens: list[str], entry: KnowledgeBase) -> float:
    """
    Savol va knowledge entry o'rtasidagi moslik ballini hisoblaydi.
    
    Scoring:
    - Title'da match: 3 ball
    - Keywords'da match: 2 ball
    - Content'da match: 1 ball
    """
    score = 0.0

    title_tokens = _tokenize(entry.title)
    keyword_tokens = _tokenize(entry.keywords)
    content_tokens = _tokenize(entry.content)

    for qt in query_tokens:
        # To'liq mos kelish
        if qt in title_tokens:
            score += 3.0
        if qt in keyword_tokens:
            score += 2.0
        if qt in content_tokens:
            score += 1.0

        # Qisman mos kelish (partial match) — qo'shimcha 0.5 ball
        for tt in title_tokens:
            if qt in tt or tt in qt:
                score += 0.5
                break
        for kt in keyword_tokens:
            if qt in kt or kt in qt:
                score += 0.3
                break

    # Normalizatsiya: query uzunligiga bo'lish
    if query_tokens:
        score = score / len(query_tokens)

    return score


def search_knowledge(
    db: Session,
    query: str,
    min_score: float = 0.5,
    max_results: int = MAX_RESULTS,
) -> list[KnowledgeBase]:
    """
    Knowledge base'dan savol bo'yicha eng mos yozuvlarni qidiradi.

    MUHIM: Meta-savollar (bot identifikatsiyasi, salomlashish va h.k.)
    uchun KB qidiruvini o'tkazib yuboradi va bo'sh list qaytaradi.

    Args:
        db: DB sessiyasi
        query: Foydalanuvchi savoli
        min_score: Minimal ball chegarasi (bu dan past bo'lsa qaytarilmaydi)
        max_results: Maksimal natijalar soni

    Returns:
        Ball bo'yicha tartiblangan KnowledgeBase ob'ektlari ro'yxati
    """
    # ── META-SAVOL FILTRI ─────────────────────────────────────────────────────
    if is_meta_query(query):
        logger.info(f"Meta-savol aniqlandi, KB qidiruvini o'tkazib yuborildi: '{query}'")
        return []
    # ─────────────────────────────────────────────────────────────────────────

    try:
        entries = get_all_knowledge_entries(db)

        if not entries:
            logger.debug("Knowledge base bo'sh.")
            return []

        query_tokens = _tokenize(query)
        if not query_tokens:
            logger.debug(f"Savol tokenizatsiyadan o'tmadi: '{query}'")
            return []

        # Har bir entry uchun ball hisoblash
        scored: list[tuple[float, KnowledgeBase]] = []
        for entry in entries:
            score = _calculate_score(query_tokens, entry)
            if score >= min_score:
                scored.append((score, entry))
                logger.debug(f"Entry '{entry.title}': score={score:.2f}")

        # Ball bo'yicha tartiblash (yuqori ball birinchi)
        scored.sort(key=lambda x: x[0], reverse=True)

        results = [entry for _, entry in scored[:max_results]]
        logger.info(
            f"Knowledge qidiruv: '{query}' -> {len(results)} natija topildi."
        )
        return results

    except Exception as e:
        logger.error(f"Knowledge qidirishda xato: {e}", exc_info=True)
        return []


def format_knowledge_context(entries: list[KnowledgeBase]) -> str:
    """
    Topilgan knowledge entry'larni OpenAI'ga yuboriladigan
    kontekst matnga formatlaydi.
    """
    if not entries:
        return ""

    parts = []
    for i, entry in enumerate(entries, start=1):
        parts.append(
            f"[{i}] {entry.title}\n{entry.content}"
        )

    return "\n\n".join(parts)


def get_relevant_context(db: Session, query: str) -> str:
    """
    Savol bo'yicha knowledge base'dan kontekst matnini qaytaradi.
    handlers.py da ishlatiladi.
    
    Returns:
        Formatlangan kontekst matni yoki bo'sh satr
    """
    relevant_entries = search_knowledge(db, query)
    return format_knowledge_context(relevant_entries)
