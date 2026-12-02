import pytest
from aiogram import Dispatcher
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import SendMessage
from aiogram.types import Chat, Message, Update, User

from app.bot_logic import create_router


class Form(StatesGroup):
    waiting_name = State()


def _router_with_fsm() -> Router := create_router():
    r = create_router()

    @r.message(Form.waiting_name)
    async def got_name(message: Message, state: FSMContext) -> None:
        await state.update_data(name=message.text)
        await state.clear()
        await message.answer(f"Сохранено имя: {message.text}")

    return r


@pytest.mark.asyncio
async def test_non_admin_rejected_and_admin_allowed(bot, mocked_session):
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(create_router())
    dp["admin_ids"] = {777}
    dp["store"] = {10: {"energy": 40, "updated_at": 1000.0}}
    dp["now"] = 4600.0  # ровно +1 час

    # Не-админ
    msg_user = Message(
        message_id=1,
        date=1000,
        chat=Chat(id=10, type="private"),
        from_user=User(id=10, is_bot=False, first_name="User"),
        text="/admin_stats",
    )
    await dp.feed_update(bot, Update(update_id=1, message=msg_user))
    assert mocked_session.last(SendMessage).text == "Доступ запрещён."

    # Админ
    msg_admin = Message(
        message_id=2,
        date=1000,
        chat=Chat(id=777, type="private"),
        from_user=User(id=777, is_bot=False, first_name="Admin"),
        text="/admin_stats",
    )
    await dp.feed_update(bot, Update(update_id=2, message=msg_admin))
    assert "1" in mocked_session.last(SendMessage).text

    # Проверка /status с переданным now
    msg_status = Message(
        message_id=3,
        date=1000,
        chat=Chat(id=10, type="private"),
        from_user=User(id=10, is_bot=False, first_name="User"),
        text="/status",
    )
    await dp.feed_update(bot, Update(update_id=3, message=msg_status))
    assert mocked_session.last(SendMessage).text == "Энергия: 50"


@pytest.mark.asyncio
async def test_fsm_scenario_clears_state(bot, mocked_session):
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    dp.include_router(_router_with_fsm())

    user = User(id=42, is_bot=False, first_name="Alice")
    chat = Chat(id=42, type="private")
    key = storage.resolve_key(bot=bot, chat_id=42, user_id=42)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.set_state(Form.waiting_name)

    msg = Message(
        message_id=5,
        date=1000,
        chat=chat,
        from_user=user,
        text="Darina",
    )
    await dp.feed_update(bot, Update(update_id=5, message=msg))

    assert mocked_session.last(SendMessage).text == "Сохранено имя: Darina"
    assert await ctx.get_state() is None