"""
services/openai_service.py — AI API bilan ishlash logikasi.

Groq API ishlatiladi (bepul, tez, OpenAI bilan bir xil format).
Groq modellari: llama-3.3-70b-versatile, llama-3.1-8b-instant, mixtral-8x7b-32768
Boshqa API ga o'tish uchun faqat base_url va model nomini o'zgartiring.
"""

import logging
from openai import OpenAI, APIError, RateLimitError, APIConnectionError

from config import OPENAI_API_KEY, OPENAI_MODEL

logger = logging.getLogger(__name__)

# Groq API — OpenAI SDK orqali ishlaydi, faqat base_url farq qiladi
client = OpenAI(
    api_key=OPENAI_API_KEY,
    base_url="https://api.groq.com/openai/v1",
)

# OpenAI javobi escalation kerakligini ko'rsatuvchi iboralar
ESCALATION_RESPONSE_INDICATORS: list[str] = [
    "men yordam bera olmayman",
    "bu savolga javob bera olmayman",
    "operator bilan bog'laning",
    "mutaxassis bilan gaplashing",
    "i cannot help",
    "i'm unable to assist",
    "please contact support",
    "connect you with a human",
]


def generate_response(
    system_prompt: str,
    conversation_history: list[dict],
    knowledge_context: str = "",
) -> tuple[str, bool]:
    """
    OpenAI API orqali javob generatsiya qiladi.

    Args:
        system_prompt: Bot uchun asosiy ko'rsatmalar
        conversation_history: [{"role": "user/assistant", "content": "..."}]
        knowledge_context: Knowledge base'dan topilgan tegishli ma'lumotlar

    Returns:
        (response_text, needs_escalation) — javob matni va escalation kerakmi
    """
    try:
        # System prompt'ni tayyorlash
        full_system = system_prompt
        if knowledge_context:
            full_system += (
                "\n\n--- Kompaniya ma'lumotlar bazasi (faqat shu ma'lumotlarga tayanib javob ber) ---\n"
                + knowledge_context
                + "\n--- Ma'lumotlar bazasi tugadi ---"
            )

        messages = [{"role": "system", "content": full_system}]
        messages.extend(conversation_history)

        logger.debug(
            f"OpenAI so'rovi: model={OPENAI_MODEL}, "
            f"messages={len(messages)}, "
            f"knowledge_context={bool(knowledge_context)}"
        )

        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.7,
        )

        assistant_message = response.choices[0].message.content.strip()

        # Javobda escalation kerakmi tekshirish
        needs_escalation = _check_response_for_escalation(assistant_message)

        logger.info(
            f"OpenAI javobi olindi: {len(assistant_message)} belgi, "
            f"escalation={needs_escalation}"
        )

        return assistant_message, needs_escalation

    except RateLimitError as e:
        logger.warning(f"OpenAI rate limit: {e}")
        return (
            "Kechirasiz, hozir juda ko'p so'rovlar kelmoqda. Bir daqiqadan so'ng qayta urinib ko'ring.",
            False,
        )
    except APIConnectionError as e:
        logger.error(f"OpenAI ulanish xatosi: {e}")
        return (
            "Kechirasiz, vaqtinchalik texnik muammo yuz berdi. Iltimos, biroz kutib qayta urinib ko'ring.",
            False,
        )
    except APIError as e:
        logger.error(f"OpenAI API xatosi: {e}")
        return (
            "Kechirasiz, javob generatsiyasida xato yuz berdi. Operatorga murojaat qilishingiz mumkin.",
            True,  # API xatosida escalation qilinadi
        )
    except Exception as e:
        logger.error(f"Kutilmagan xato (OpenAI): {e}", exc_info=True)
        return (
            "Kechirasiz, noma'lum xato yuz berdi. Operatorimiz tez orada yordam beradi.",
            True,
        )


def _check_response_for_escalation(response_text: str) -> bool:
    """
    OpenAI javobi escalation talab qilishini tekshiradi.
    Javobda ma'lum iboralar bo'lsa True qaytaradi.
    """
    lower_response = response_text.lower()
    for indicator in ESCALATION_RESPONSE_INDICATORS:
        if indicator.lower() in lower_response:
            logger.info(f"Escalation trigger topildi javobda: '{indicator}'")
            return True
    return False


def check_message_sentiment(message: str) -> dict:
    """
    Xabar tonini tahlil qiladi (ixtiyoriy — advanced feature).
    Qaytaradi: {"is_angry": bool, "needs_help": bool}
    
    Hozircha oddiy keyword-based implementatsiya.
    """
    lower_msg = message.lower()
    negative_keywords = ["yomon", "achinarli", "pushaymon", "g'azab", "angry", "terrible", "awful"]
    help_keywords = ["yordam", "tushunmadim", "nima", "qanday", "help", "how", "what"]

    return {
        "is_angry": any(kw in lower_msg for kw in negative_keywords),
        "needs_help": any(kw in lower_msg for kw in help_keywords),
    }
