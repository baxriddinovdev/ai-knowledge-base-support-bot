import logging
import os
from openai import OpenAI, APIError, RateLimitError, APIConnectionError
try:
    import google.generativeai as genai
    from google.generativeai.types import HarmCategory, HarmBlockThreshold
except ImportError:
    genai = None

from services.openai_service import ESCALATION_RESPONSE_INDICATORS, _check_response_for_escalation

logger = logging.getLogger(__name__)


def _rate_limit_user_message(error: Exception) -> str:
    msg = str(error).lower()
    if "tokens per day" in msg or "tpd" in msg:
        return (
            "Kechirasiz, AI kunlik limiti tugadi. "
            "Admin panel → Bot Sozlamalari dan yangi API kalit yoki boshqa provayder (masalan, Gemini) kiriting."
        )
    return "Kechirasiz, hozir juda ko'p so'rovlar kelmoqda. Biroz kutib qayta urinib ko'ring."


class AIProvider:
    async def generate_response(self, system_prompt: str, conversation_history: list[dict], knowledge_context: str = "") -> tuple[str, bool, dict]:
        raise NotImplementedError

class OpenAICompatibleProvider(AIProvider):
    def __init__(self, api_key: str, base_url: str, model: str):
        self.model = model
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    async def generate_response(self, system_prompt: str, conversation_history: list[dict], knowledge_context: str = "") -> tuple[str, bool, dict]:
        try:
            full_system = system_prompt
            if knowledge_context:
                full_system += (
                    "\n\n--- Kompaniya ma'lumotlar bazasi ---\n"
                    + knowledge_context
                    + "\n--- Ma'lumotlar bazasi tugadi ---"
                )

            messages = [{"role": "system", "content": full_system}]
            messages.extend(conversation_history)

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1024,
                temperature=0.7,
            )

            assistant_message = response.choices[0].message.content.strip()
            needs_escalation = _check_response_for_escalation(assistant_message)
            
            # Extract usage
            usage = {"prompt": 0, "completion": 0, "total": 0, "model": self.model}
            if hasattr(response, "usage") and response.usage:
                usage["prompt"] = getattr(response.usage, "prompt_tokens", 0)
                usage["completion"] = getattr(response.usage, "completion_tokens", 0)
                usage["total"] = getattr(response.usage, "total_tokens", 0)
                
            return assistant_message, needs_escalation, usage

        except RateLimitError as e:
            logger.warning(f"OpenAI/Groq rate limit: {e}")
            return _rate_limit_user_message(e), False, {}
        except APIConnectionError as e:
            logger.error(f"OpenAI/Groq ulanish xatosi: {e}")
            return "Kechirasiz, vaqtinchalik texnik muammo yuz berdi. Iltimos, biroz kutib qayta urinib ko'ring.", False, {}
        except APIError as e:
            logger.error(f"OpenAI/Groq API xatosi: {e}")
            return "Kechirasiz, javob generatsiyasida xato yuz berdi. Operatorga murojaat qilishingiz mumkin.", True, {}
        except Exception as e:
            logger.error(f"Kutilmagan xato (OpenAI/Groq): {e}", exc_info=True)
            return "Kechirasiz, noma'lum xato yuz berdi. Operatorimiz tez orada yordam beradi.", True, {}


class GeminiProvider(AIProvider):
    def __init__(self, api_key: str, model: str):
        if not genai:
            raise ImportError("google-generativeai kutubxonasi o'rnatilmagan")
        self.model_name = model
        genai.configure(api_key=api_key)

    async def generate_response(self, system_prompt: str, conversation_history: list[dict], knowledge_context: str = "") -> tuple[str, bool, dict]:
        try:
            full_system = system_prompt
            if knowledge_context:
                full_system += (
                    "\n\n--- Kompaniya ma'lumotlar bazasi ---\n"
                    + knowledge_context
                    + "\n--- Ma'lumotlar bazasi tugadi ---"
                )

            model = genai.GenerativeModel(self.model_name, system_instruction=full_system)
            
            # Format history to Gemini format
            gemini_history = []
            for msg in conversation_history:
                role = "user" if msg["role"] == "user" else "model"
                gemini_history.append({"role": role, "parts": [msg["content"]]})
            
            # Extract last message to send
            if not gemini_history:
                return "Xato: Tarix bo'sh", False, {}
                
            last_msg = gemini_history.pop()["parts"][0]
            chat = model.start_chat(history=gemini_history)
            
            response = chat.send_message(
                last_msg,
                generation_config=genai.types.GenerationConfig(temperature=0.7, max_output_tokens=1024),
                safety_settings={
                    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                }
            )

            assistant_message = response.text.strip()
            needs_escalation = _check_response_for_escalation(assistant_message)
            
            # Extract usage for Gemini
            usage = {"prompt": 0, "completion": 0, "total": 0, "model": self.model_name}
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                usage["prompt"] = getattr(response.usage_metadata, "prompt_token_count", 0)
                usage["completion"] = getattr(response.usage_metadata, "candidates_token_count", 0)
                usage["total"] = getattr(response.usage_metadata, "total_token_count", 0)

            return assistant_message, needs_escalation, usage

        except Exception as e:
            logger.error(f"Kutilmagan xato (Gemini): {e}", exc_info=True)
            return "Kechirasiz, noma'lum xato yuz berdi. Operatorimiz tez orada yordam beradi.", True, {}

# Singleton function matching old openai_service.py signature
async def generate_response(system_prompt: str, conversation_history: list[dict], knowledge_context: str = "") -> tuple[str, bool, dict]:
    from database.db import SessionLocal
    from database.crud import get_bot_config, get_setting
    from config import OPENAI_API_KEY, OPENAI_MODEL
    
    db = SessionLocal()
    try:
        # DB dan provider sozlamalarini olish yoki default
        provider_name = get_bot_config(db, "AI_PROVIDER", os.getenv("AI_PROVIDER", "groq")).lower()
        api_key = get_bot_config(db, "AI_API_KEY", OPENAI_API_KEY)
        model = get_bot_config(db, "AI_MODEL", OPENAI_MODEL)
        base_url = get_bot_config(db, "AI_BASE_URL", os.getenv("AI_BASE_URL", "https://api.groq.com/openai/v1"))
        
        # Orqaga moslik uchun agar API_KEY yo'q bo'lsa GROQ_API_KEY qidirish
        if not api_key:
            api_key = get_bot_config(db, "GROQ_API_KEY", "")

        if not api_key:
            logger.error("AI_API_KEY topilmadi!")
            return "Bot AI konfiguratsiyasi noto'g'ri. Administratorga xabar bering.", True, {}

        if provider_name in ["openai", "groq", "custom"]:
            if provider_name == "openai":
                base_url = "https://api.openai.com/v1"
            elif provider_name == "groq":
                base_url = "https://api.groq.com/openai/v1"
                
            provider = OpenAICompatibleProvider(api_key=api_key, base_url=base_url, model=model)
            
        elif provider_name == "gemini":
            provider = GeminiProvider(api_key=api_key, model=model)
            
        else:
            return "AI_PROVIDER noto'g'ri, quyidagilardan birini tanlang: openai, groq, gemini, custom", True, {}

        return await provider.generate_response(system_prompt, conversation_history, knowledge_context)
    finally:
        db.close()
