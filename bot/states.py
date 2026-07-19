"""
bot/states.py — Aiogram FSM holatlari.
"""

from aiogram.fsm.state import State, StatesGroup


class UserStates(StatesGroup):
    """Foydalanuvchi holatlari."""
    chatting                     = State()   # Normal AI suhbat
    waiting_for_operator         = State()   # Operator kutish (legacy, ishlatilmaydi)
    waiting_for_operator_message = State()   # Operatorga xabar yozishni kutish


class OrderStates(StatesGroup):
    """Buyurtma jarayoni holatlari."""
    waiting_product  = State()   # Mahsulot nomini kutish
    waiting_quantity = State()   # Miqdorni kutish
    waiting_for_phone = State()  # Telefon raqamini kutish
    waiting_payment  = State()   # To'lov cheki rasmini kutish


class AdminStates(StatesGroup):
    """Admin holatlari."""
    replying_to_user = State()
