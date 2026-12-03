import os
from pathlib import Path

from telegram import BotCommand, Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler, \
    ConversationHandler, CallbackContext, ContextTypes, PreCheckoutQueryHandler
from telegram.request import HTTPXRequest
from telegram.error import Forbidden, BadRequest, TimedOut

from .handlers_basic import start_cmd, genres_cmd, settings_cmd, donate_cmd, help_cmd, about_cmd, news_cmd, pop_cmd, \
    pub_cmd
from .handlers_info import handle_book_by_id, handle_author_by_id
from .handlers_search import handle_message
from .handlers_callback import button_callback
from .handlers_group import handle_group_message
from .admin import (
    admin_cmd, cancel_auth, cancel_broadcast, auth_password, AUTH_PASSWORD,
    handle_admin_buttons, ADMIN_BUTTONS,
    admin_broadcast, broadcast_receive_message,
    handle_broadcast_callback, BROADCAST_WAITING_MESSAGE,
)
from .database import DB_BOOKS
from .constants import CLEANUP_INTERVAL
from .health import cleanup_old_sessions
from .flibusta_client import flibusta_client
from .handlers_payments import pre_checkout, successful_payment
from .VERSION import __version__
from .core.structured_logger import structured_logger
from .repositories.logs_repository import LogsRepository
from .core.logging_schema import EventType
from .i18n import init_i18n, t


async def post_stop(app: Application) -> None:
    """Вызывается после остановки бота"""
    # Закрываем открытые сессии с сайтом Флибусты
    await flibusta_client.close()

async def error_handler(update: Update, context: CallbackContext):
    """Глобальный обработчик ошибок"""
    error = context.error

    # Пользователь заблокировал бота
    if isinstance(error, Forbidden) and "bot was blocked by the user" in str(error):
        print(f"Пользователь заблокировал бота: {update.effective_user.id if update.effective_user else 'Unknown'}")
        return

    # Устаревший callback query
    if isinstance(error, BadRequest) and "Query is too old" in str(error):
        print(f"Устаревший callback query: {error}")
        return

    # Таймаут
    if isinstance(error, TimedOut):
        print(f"Таймаут запроса: {error}")
        return

    # Другие ошибки
    print(f"Необработанная ошибка: {error}")
    if update and update.effective_user:
        print(f"User: {update.effective_user.id}")


async def set_commands(application: Application):
    """Устанавливает меню команд"""
    for locale in ['ru','en']:
        commands = [
            BotCommand(cmd, t(f"commands.{cmd}", locale=locale))
            for cmd in ['start','news','about','help','genres','pop','pub','set','donate']
        ]
        await application.bot.set_my_commands(commands,language_code=locale)


def main():

    # import logging
    # logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

    # Получаем токен из переменной окружения
    TOKEN = os.getenv("BOT_TOKEN")
    if not TOKEN:
        raise ValueError("Токен бота не найден в переменной окружения BOT_TOKEN.")

    # Initialize i18n system
    translations_dir = Path(__file__).parent / "i18n" / "translations"
    init_i18n(translations_dir)

    request = HTTPXRequest(connect_timeout=60, read_timeout=300, pool_timeout=60)
    #application = Application.builder().token(TOKEN).read_timeout(60).build()
    application = Application.builder().token(TOKEN).request(request).build()

    # Инициализация structured logger
    logs_repo = LogsRepository()
    structured_logger.set_db_logger(logs_repo)
    structured_logger.log_system(
        EventType.SYSTEM_STARTUP,
        "Bot started successfully",
        {"version": __version__}
    )

    application.add_error_handler(error_handler)

    # В первкю очередь добавляем обработчики администратора
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('admin', admin_cmd)],
        states={
            AUTH_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, auth_password)]
        },
        fallbacks=[CommandHandler('cancel', cancel_auth)]
    )
    application.add_handler(conv_handler)

    # Broadcast conversation handler (must be before admin button handler)
    broadcast_conv_handler = ConversationHandler(
        entry_points=[
            MessageHandler(
                filters.Regex(r'^📢 Рассылка$') & filters.ChatType.PRIVATE,
                admin_broadcast
            )
        ],
        states={
            BROADCAST_WAITING_MESSAGE: [
                MessageHandler(filters.ALL & ~filters.COMMAND, broadcast_receive_message)
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel_broadcast)],
    )
    application.add_handler(broadcast_conv_handler)

    # Broadcast confirm/cancel callback
    application.add_handler(CallbackQueryHandler(handle_broadcast_callback, pattern=r"^broadcast:"))

    # Регулярное выражение для фильтрации админских кнопок
    admin_buttons_regex = r'^(' + '|'.join(ADMIN_BUTTONS.values()) + ')$'
    # Обработчик для админских кнопок
    application.add_handler(MessageHandler(filters.Regex(admin_buttons_regex), handle_admin_buttons))

    # Команды пользователя
    application.add_handler(CommandHandler("start", start_cmd))
    application.add_handler(CommandHandler("news", news_cmd))
    application.add_handler(CommandHandler("about", about_cmd))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("genres", genres_cmd))
    application.add_handler(CommandHandler("pop", pop_cmd))
    application.add_handler(CommandHandler("pub", pub_cmd))
    # application.add_handler(CommandHandler("langs", langs_cmd))
    application.add_handler(CommandHandler("set", settings_cmd))
    application.add_handler(CommandHandler("donate", donate_cmd))
    application.add_handler(CommandHandler("b", handle_book_by_id))
    application.add_handler(CommandHandler("a", handle_author_by_id))
    # Обработчик ДЛЯ ГРУПП (только группы + сообщения для бота)
    application.add_handler(
        MessageHandler((filters.ChatType.GROUP | filters.ChatType.SUPERGROUP) & filters.TEXT, handle_group_message))
    # Обработчик ДЛЯ ЛИЧНЫХ СООБЩЕНИЙ (только приватные чаты)
    application.add_handler(
        MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, handle_message))
    # Обработчик кнопок
    application.add_handler(CallbackQueryHandler(button_callback))

    # Устанавливаем меню команд
    application.post_init = set_commands

    # Добавляем периодические задачи
    job_queue = application.job_queue
    if job_queue:
        # # Периодический мониторинг
        # job_queue.run_repeating(log_stats, interval=MONITORING_INTERVAL, first=10)
        # Периодическая очистка старых пользовательских сессий
        job_queue.run_repeating(cleanup_old_sessions, interval=CLEANUP_INTERVAL, first=CLEANUP_INTERVAL)

    # Preload genre caches for both supported locales
    try:
        for locale in ['ru', 'en']:
            DB_BOOKS.get_parent_genres_count(locale)
            DB_BOOKS.load_all_child_genres_cache(locale)
        structured_logger.log_system(
            EventType.SYSTEM_STARTUP,
            "Genre caches preloaded for locales: ru, en",
            {}
        )
    except Exception as e:
        structured_logger.log_system(
            EventType.SYSTEM_STARTUP,
            f"Failed to preload genre caches: {e}",
            {}
        )

    # Preload year bins
    try:
        DB_BOOKS.get_year_bins()
        structured_logger.log_system(
            EventType.SYSTEM_STARTUP,
            "Year bins preloaded",
            {}
        )
    except Exception as e:
        structured_logger.log_system(
            EventType.SYSTEM_STARTUP,
            f"Failed to preload year bins: {e}",
            {}
        )

    application.add_handler(PreCheckoutQueryHandler(pre_checkout))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    # Обработчик после завершения работы бота
    application.post_stop = post_stop

    application.run_polling()


if __name__ == '__main__':
    main()