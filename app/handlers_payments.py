from telegram import Update
from telegram.ext import CallbackContext

from .context import update_user_params
from .core.structured_logger import structured_logger
from .i18n import t, get_or_detect_locale


# ==== ОБРАБОТКА ПОЛУЧЕНИЯ ДОНАТОВ ====

async def pre_checkout(update: Update, context: CallbackContext):
    query = update.pre_checkout_query
    await query.answer(ok=True)


async def successful_payment(update: Update, context: CallbackContext):
    payment = update.message.successful_payment
    user = update.message.from_user
    # Initialize locale on first access
    get_or_detect_locale(update, context)
    # Донатившим звёзды даём права администратора
    update_user_params(context, IsAdmin=True)
    # Отправляем благодарность
    await update.message.reply_photo(
        photo='https://gifdb.com/images/high/robocop-thank-you-for-your-cooperation-gqen0zm4lhjdh14d.webp',
        caption= t('donate.stars_sent', context, count=payment.total_amount)
    )
    # logger.log_payment(payment, user)
    structured_logger.log_payment(
        user_id=user.id,
        username=user.username or user.first_name or "Unknown",
        payment_id=payment.telegram_payment_charge_id,
        amount=payment.total_amount,
        currency=payment.currency,
        chat_type="private",
        chat_id=user.id
    )


