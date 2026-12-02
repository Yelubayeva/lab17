async def on_paid(message: Message, store: Store) -> None:
    payload = message.successful_payment.invoice_payload
    order = await store.get_order_by_payload(payload)
    if order is None:
        await message.answer("Неизвестный платёж.")
        return

    if await store.has_access(user_id=message.from_user.id, course_id=order.course_id):
        await message.bot.refund_star_payment(
            user_id=message.from_user.id,
            telegram_payment_charge_id=message.successful_payment.telegram_payment_charge_id,
        )
        await message.answer("Курс уже куплен, звёзды возвращены.")
        return

    await store.grant_access(user_id=message.from_user.id, course_id=order.course_id)
    await store.mark_order_paid(payload=payload)
    await message.answer("Доступ к курсу открыт!")