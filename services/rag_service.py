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

    Args:
        db: DB sessiyasi
        query: Foydalanuvchi savoli
        min_score: Minimal ball chegarasi (bu dan past bo'lsa qaytarilmaydi)
        max_results: Maksimal natijalar soni

    Returns:
        Ball bo'yicha tartiblangan KnowledgeBase ob'ektlari ro'yxati
    """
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
