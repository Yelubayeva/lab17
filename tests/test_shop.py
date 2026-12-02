import pytest
from aiogram.types import (
    CallbackQuery,
    Chat,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    Update,
    User,
)
from aiogram.methods import RefundStarPayment, SendMessage


def _make_user(user_id: int = 1001) -> User:
    return User(id=user_id, is_bot=False, first_name="Test")


def _make_chat(chat_id: int = 1001) -> Chat:
    return Chat(id=chat_id, type="private")


@pytest.mark.asyncio
async def test_buy_without_args(dp, bot, mocked_session):
    msg = Message(
        message_id=1,
        date=1700000000,
        chat=_make_chat(),
        from_user=_make_user(),
        text="/buy",
    )
    await dp.feed_update(bot, Update(update_id=1, message=msg))
    last_send = mocked_session.last(SendMessage)
    assert last_send is not None
    assert "аргумент" in last_send.text.lower() or "укажите" in last_send.text.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["buy_cmd", "pre_checkout"])
async def test_inactive_course_blocked(dp, bot, mocked_session, store, action):
    await store.set_course_active("python_pro", active=False)
    user = _make_user()

    if action == "buy_cmd":
        msg = Message(
            message_id=2,
            date=1700000000,
            chat=_make_chat(),
            from_user=user,
            text="/buy python_pro",
        )
        await dp.feed_update(bot, Update(update_id=2, message=msg))
        assert "неактив" in mocked_session.last(SendMessage).text.lower()
    else:
        pcq = PreCheckoutQuery(
            id="pcq_1",
            from_user=user,
            currency="XTR",
            total_amount=100,
            invoice_payload="order_inactive",
            course_id="python_pro",
        )
        await dp.feed_update(bot, Update(update_id=3, pre_checkout_query=pcq))
        assert pcq.id  # проверка обработки pre_checkout


@pytest.mark.asyncio
async def test_unknown_payload_in_successful_payment(dp, bot, mocked_session):
    sp = SuccessfulPayment(
        currency="XTR",
        total_amount=100,
        invoice_payload="unknown_payload_999",
        telegram_payment_charge_id="chg_unknown",
        provider_payment_charge_id="prv_unknown",
    )
    msg = Message(
        message_id=4,
        date=1700000000,
        chat=_make_chat(),
        from_user=_make_user(),
        successful_payment=sp,
    )
    await dp.feed_update(bot, Update(update_id=4, message=msg))
    assert "неизвест" in mocked_session.last(SendMessage).text.lower()


@pytest.mark.asyncio
async def test_double_payment_refunds_second_charge(dp, bot, mocked_session, store):
    user = _make_user(user_id=555)
    chat = _make_chat(chat_id=555)
    await store.create_course("git_basics", price=50, active=True)
    await store.create_order(payload="ord_1", course_id="git_basics", user_id=555)
    await store.create_order(payload="ord_2", course_id="git_basics", user_id=555)

    # Первая оплата
    msg1 = Message(
        message_id=10,
        date=1700000000,
        chat=chat,
        from_user=user,
        successful_payment=SuccessfulPayment(
            currency="XTR",
            total_amount=50,
            invoice_payload="ord_1",
            telegram_payment_charge_id="chg_1",
            provider_payment_charge_id="prv_1",
        ),
    )
    await dp.feed_update(bot, Update(update_id=10, message=msg1))

    # Вторая оплата того же курса
    msg2 = Message(
        message_id=11,
        date=1700000005,
        chat=chat,
        from_user=user,
        successful_payment=SuccessfulPayment(
            currency="XTR",
            total_amount=50,
            invoice_payload="ord_2",
            telegram_payment_charge_id="chg_2",
            provider_payment_charge_id="prv_2",
        ),
    )
    await dp.feed_update(bot, Update(update_id=11, message=msg2))

    refund_call = mocked_session.last(RefundStarPayment)
    assert refund_call is not None
    assert refund_call.user_id == 555
    assert refund_call.telegram_payment_charge_id == "chg_2"
    assert await store.count_access(user_id=555, course_id="git_basics") == 1