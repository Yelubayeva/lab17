from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message


def calc_pet_stats(energy: int, delta_hours: float, max_energy: int = 100) -> int:
    if delta_hours < 0:
        raise ValueError("delta_hours must be non-negative")
    recovered = int(delta_hours * 10)
    return max(0, min(max_energy, energy + recovered))


def parse_cooldown_seconds(raw: str) -> int:
    cleaned = raw.strip().lower()
    if cleaned.endswith("s") and cleaned[:-1].isdigit():
        val = int(cleaned[:-1])
    elif cleaned.endswith("m") and cleaned[:-1].isdigit():
        val = int(cleaned[:-1]) * 60
    elif cleaned.endswith("h") and cleaned[:-1].isdigit():
        val = int(cleaned[:-1]) * 3600
    else:
        raise ValueError(f"Invalid duration: {raw}")
    if val <= 0:
        raise ValueError("Duration must be positive")
    return val


def create_router() -> Router:
    router = Router()

    @router.message(Command("status"))
    async def cmd_status(message: Message, store: dict, now: float) -> None:
        user_state = store.get(message.from_user.id, {"energy": 50, "updated_at": now})
        elapsed_hours = max(0.0, (now - user_state["updated_at"]) / 3600.0)
        energy = calc_pet_stats(user_state["energy"], elapsed_hours)
        await message.answer(f"Энергия: {energy}")

    @router.message(Command("admin_stats"))
    async def cmd_admin_stats(message: Message, admin_ids: set[int], store: dict) -> None:
        if message.from_user.id not in admin_ids:
            await message.answer("Доступ запрещён.")
            return
        await message.answer(f"Пользователей в базе: {len(store)}")

    return router