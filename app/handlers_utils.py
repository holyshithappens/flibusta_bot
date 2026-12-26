import csv
import re
from datetime import datetime
from io import BytesIO, TextIOWrapper
from typing import Any, List

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import TimedOut
from telegram.ext import CallbackContext

from .context import get_user_params, get_current_author_id, get_current_person_type, check_download, record_download
from .constants import  BOOK_RATINGS, SEARCH_TYPE_BOOKS, SEARCH_TYPE_SERIES, SEARCH_TYPE_AUTHORS, \
    DEFAULT_BOOK_FORMAT #,FLIBUSTA_BASE_URL
from .i18n import t, get_or_detect_locale
from .tools import format_size, upload_to_tmpfiles, get_short_donation_notice, upload_to_buzzheavier, upload_book_file
from .core.structured_logger import structured_logger
from .flibusta_client import flibusta_client, FlibustaClient
from .database import DB_BOOKS

# ===== УТИЛИТЫ И ХЕЛПЕРЫ =====

def _generate_filename_from_book_info(book_info: dict, book_format: str) -> str | None:
    """Generate a meaningful filename from book metadata."""
    if not book_info:
        return None
    
    title = book_info.get('title', '').strip()
    authors = book_info.get('authors', '').strip()

    # print(f"DEBUG: book_info={book_info}")
    # print(f"DEBUG: authors={authors}")

    # Extract first author name
    author_name = ''
    if authors:
        # Authors format: "AvtorID,LastName FirstName MiddleName,AvtorID,LastName FirstName MiddleName,..."
        parts = authors.split(',')
        # print(f"DEBUG: parts={parts}")
        if len(parts) >= 2:
            # First author: parts[1] = LastName, parts[2] = FirstName
            full_name = parts[1].strip()
            # first_name = parts[2].strip()
            author_name = f"{full_name}".strip()
    
    # Build filename
    if title and author_name:
        filename = f"{author_name} - {title}"
    elif title:
        filename = title
    elif author_name:
        filename = author_name
    else:
        return None
    
    # Clean filename for filesystem compatibility
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = filename.strip()
    
    if not filename:
        return None
    
    return f"{filename}.{book_format}"


async def handle_send_file(update, context, action, params, for_user = None):
    """Обрабатывает отправку файла"""
    # query = update.callback_query
    book_id = int(params[0])
    user_params = get_user_params(context)
    book_format = user_params.BookFormat if user_params else DEFAULT_BOOK_FORMAT

    public_filename = await process_book_download(update, context, book_id, book_format, for_user)

    # log_detail = f"{book_id}.{book_format}"
    # log_detail += ":" + public_filename if public_filename else ""
    # logger.log_user_action(query.from_user, "send file", log_detail)


async def process_book_download(update, context, book_id: int, book_format, for_user=None):
    """Обрабатывает скачивание и отправку книги сначала без авторизации на сайте, потом с авторизацией"""
    query = update.callback_query
    allowed, limit_reason = check_download(context)
    if not allowed:
        limit_text = t(f"download.limit_exceeded_{limit_reason}", context)
        await query.message.reply_text(limit_text)
        structured_logger.log_download_limit_exceeded(
            user_id=query.from_user.id,
            username=query.from_user.username or query.from_user.first_name or "Unknown",
            book_id=book_id,
            reason=limit_reason,
            book_title=limit_text
        )
        return None
    book_url = FlibustaClient.get_book_url(book_id)
    processing_msg = None
    book_data = None
    public_filename = f"{book_id}.{book_format}"

    try:
        processing_msg = await query.message.reply_text(
            t("download.waiting_for_user",context,user_name=for_user.first_name) if for_user else t("download.waiting", context),
            parse_mode=ParseMode.HTML,
            disable_notification=True
        )

        # Первая попытка — без авторизации
        book_data, original_filename = await flibusta_client.download_book_resilient(book_id, book_format, auth=False)
        # public_filename = original_filename if original_filename else f"{book_id}.{book_format}"

        # Если не удалось — вторая попытка с авторизацией
        if not book_data:
            book_data, original_filename = await flibusta_client.download_book_resilient(book_id, book_format, auth=True)
            # public_filename = original_filename if original_filename else f"{book_id}.{book_format}"

        if original_filename:
            public_filename = original_filename
            # print(f"DEBUG: original_filename={original_filename}")
        else:
            # Try to get book info for fallback filename
            book_info = None
            try:
                locale = get_or_detect_locale(update, context)
                book_info = await DB_BOOKS.get_book_info(book_id, locale)
                # print(f"DEBUG: book_info={book_info}")
            except Exception as e:
                print(f"Exception in process_book_download: {str(e)}")  # Ignore errors, will use fallback
            if book_info:
                public_filename = _generate_filename_from_book_info(book_info,
                                                                    book_format) or f"{book_id}.{book_format}"
            else:
                public_filename = f"{book_id}.{book_format}"

        if book_data and len(book_data) > 49 * 1024 * 1024:
            await handle_timeout_error(processing_msg, book_data, book_id, book_format, query, context, public_filename)

        elif book_data:
            # Сообщение об истечении срока аренды vps
            message = get_short_donation_notice(context)

            await query.message.reply_document(
                document=book_data,
                filename=public_filename,
                disable_notification=True,
                caption=message,
                parse_mode=ParseMode.MARKDOWN
            )

            # ✅ ЛОГИРОВАНИЕ УСПЕШНОГО СКАЧИВАНИЯ
            structured_logger.log_download(
                user_id=query.from_user.id,
                username=query.from_user.username or query.from_user.first_name or "Unknown",
                book_id=book_id,
                book_title=public_filename,
                format=book_format,
                file_size=len(book_data) if book_data else 0,
                success=True,
                via_tmpfiles=False,
                chat_type="private",
                chat_id=query.from_user.id
            )
            record_download(context)

        else:
            await query.message.reply_text(
                t("download.format_failed_for_user", context, user_name=for_user.first_name)
                    if for_user else t("download.format_failed"),
                disable_notification=True
            )

        await processing_msg.delete()
        return public_filename

    # except TimedOut:
    #     if processing_msg and book_data:
    #         await handle_timeout_error(processing_msg, book_data, book_id, book_format, query, context)
    #
    #         structured_logger.log_download(
    #             user_id=query.from_user.id,
    #             username=query.from_user.username or query.from_user.first_name or "Unknown",
    #             book_id=book_id,
    #             book_title=public_filename,
    #             format=book_format,
    #             file_size=len(book_data),
    #             success=True,
    #             via_tmpfiles=True,
    #             chat_type="private",
    #             chat_id=query.from_user.id
    #         )

    except Exception as e:
        """Обрабатывает ошибку загрузки"""
        print(f"Общая ошибка при отправке книги: {e}")

        # Если книга скачалась, но не удалось отправить в Telegram (например, превышен лимит размера 50 МБ),
        # пробуем загрузить на внешнее хранилище и прислать пользователю прямую ссылку
        if processing_msg and book_data:
            try:
                await handle_timeout_error(processing_msg, book_data, book_id, book_format, query, context, public_filename)
                await processing_msg.delete()
                record_download(context)
                return public_filename
            except Exception as upload_error:
                print(f"Ошибка загрузки в облако: {upload_error}")
                await processing_msg.edit_text(t("download.send_failed", context))
                structured_logger.log_error(
                    error_type="upload_failed",
                    error_message="Failed to upload book to cloud storage",
                    context={
                        "file_name": public_filename,
                        "format": book_format
                    },
                    user_id=query.from_user.id,
                    username=query.from_user.username or query.from_user.first_name or "Unknown"
                )
                return None

        await processing_msg.edit_text(
            t("download.preparation_error",context,book_url=book_url)
        )
        structured_logger.log_error(
            error_type="download_failed",
            error_message=str(e),
            context={
                "book_id": book_id,
                "format": book_format
            },
            user_id=query.from_user.id,
            username=query.from_user.username or query.from_user.first_name or "Unknown"
        )

    return None


async def handle_timeout_error(processing_msg, book_data, book_id, book_format, query, context, book_title:str=None):
    """Обрабатывает ошибку таймаута"""
    await processing_msg.edit_text(
        t("download.using_external_service", context),
        parse_mode=ParseMode.HTML
    )

    try:
        # download_url = await upload_to_tmpfiles(book_data, f"{book_id}.{book_format}")
        # download_url = await upload_to_buzzheavier(book_data, f"{book_title}")
        download_url = await upload_book_file(book_data, f"{book_title}")
        if download_url:
            # direct_download_url = download_url.replace(
            #     "https://tmpfiles.org/",
            #     "https://tmpfiles.org/dl/",
            #     1
            # )
            message = (
                f"<a href='{download_url}'>{t('download.download_link',context)}</a>\n" +
                t("download.link_expires",context)
            )
            await query.message.reply_text(
                text=message,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
                disable_notification=True
            )
            structured_logger.log_download(
                user_id=query.from_user.id,
                username=query.from_user.username or query.from_user.first_name or "Unknown",
                book_id=book_id,
                book_title=book_title,
                format=book_format,
                file_size=len(book_data) if book_data else 0,
                success=True,
                via_tmpfiles=True,
                chat_type="private",
                chat_id=query.from_user.id
            )
        else:
            # Upload failed — notify user
            await processing_msg.edit_text(t("download.send_failed", context))
            structured_logger.log_error(
                error_type="upload_failed",
                error_message="tmpfiles.org upload returned None",
                context={"file_name": book_title, "file_ext": book_format},
                user_id=query.from_user.id,
                username=query.from_user.username or query.from_user.first_name or "Unknown"
            )
    except Exception as upload_error:
        print(f"Ошибка загрузки на tmpfiles: {upload_error}")
        await processing_msg.edit_text(t("download.send_failed", context))
        structured_logger.log_error(
            error_type="upload_failed",
            error_message="Failed to upload book to cloud storage",
            context={
                "file_name": book_title,
                "file_ext": book_format
            },
            user_id=query.from_user.id,
            username=query.from_user.username or query.from_user.first_name or "Unknown"
        )

async def edit_or_reply_message(query, text, reply_markup=None):
    """Редактирует существующее сообщение или отправляет новое"""
    if hasattr(query.message, 'message_id'):
        await query.edit_message_text(text, reply_markup=reply_markup)
    else:
        await query.message.reply_text(text, reply_markup=reply_markup)


def get_rating_emoji(rating):
    """Возвращает эмодзи для рейтинга"""
    # Convert rating to string to match BOOK_RATINGS dictionary keys
    return BOOK_RATINGS.get(str(rating), ("⚪️", ""))[0]


def create_back_button(context) -> list:
    """Создает кнопку возврата в настройки"""
    #TODO: add context parameter to call t('common.back',context) instead of "🔙 Назад"
    return [[InlineKeyboardButton(t('common.back',context), callback_data="back_to_settings")]]


def add_close_button(keyboard, context):
    """Добавляем к клавиатуре кнопку закрытия"""
    return keyboard.append([InlineKeyboardButton(t('common.close', context), callback_data="close_message")])


# ===== CSV EXPORT =====
def generate_books_csv(pages_of_books: List[List[Any]]) -> tuple[str, BytesIO]:
    """
    Generate CSV content from paginated books.

    The csv.writer automatically quotes fields containing:
    - Commas (,)
    - Double quotes (")
    - Newlines (\n)

    This ensures proper CSV formatting for all field values.

    Args:
        pages_of_books: List of pages, each containing Book namedtuples

    Returns:
        Tuple of (filename, BytesIO buffer with CSV content)
    """
    # Flatten pages to single list
    all_books = []
    for page in pages_of_books:
        all_books.extend(page)

    # Create CSV in memory
    buffer = BytesIO()
    # Add BOM for Excel UTF-8 compatibility
    buffer.write(b'\xef\xbb\xbf')

    # Wrap with TextIOWrapper for csv module
    text_buffer = TextIOWrapper(buffer, encoding='utf-8', newline='')

    # Use default quoting behavior: csv.QUOTE_MINIMAL
    # This quotes fields only when necessary (containing special characters)
    writer = csv.writer(text_buffer, quoting=csv.QUOTE_MINIMAL)

    # Write header - book_url first as primary identifier
    writer.writerow([
        'book_url', 'title', 'author_name', 'genre', 'series',
        'year_of_publication', 'size', 'rating'
    ])

    # Write data rows
    for book in all_books:
        # Generate book URL using FlibustaClient
        book_url = FlibustaClient.get_book_url(book.FileName) or ''
        author_name = f"{book.LastName or ''} {book.FirstName or ''} {book.MiddleName or ''}".strip()
        size_formatted = format_size(book.BookSize) if book.BookSize else ''

        writer.writerow([
            book_url,
            book.Title or '',
            author_name,
            book.Genre or '',          # Auto-quoted if contains commas
            book.SeriesTitle or '',    # Auto-quoted if contains commas
            book.SearchYear if book.SearchYear else '',
            size_formatted,
            book.LibRate if book.LibRate else ''
        ])

    # Flush text buffer and detach
    text_buffer.detach()

    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"books_{timestamp}.csv"

    return filename, buffer


# ===== КЛАВИАТУРЫ И ИНТЕРФЕЙС =====
def add_navigation_buttons(keyboard, search_type, page, pages, context):
    navigation_buttons = []
    if page > 0:
        navigation_buttons.append(InlineKeyboardButton(t("search.pagination.home",context), callback_data=f"{search_type}_page_0"))
        navigation_buttons.append(
            InlineKeyboardButton(t("search.pagination.prev",context), callback_data=f"{search_type}_page_{page - 1}"))
    if page < len(pages) - 1:
        navigation_buttons.append(
            InlineKeyboardButton(t("search.pagination.next",context), callback_data=f"{search_type}_page_{page + 1}"))
        navigation_buttons.append(
            InlineKeyboardButton(t("search.pagination.end",context), callback_data=f"{search_type}_page_{len(pages) - 1}"))
    if navigation_buttons:
        keyboard.append(navigation_buttons)


def create_books_keyboard(page, pages_of_books, context, search_context=SEARCH_TYPE_BOOKS, from_book_info=False):
    """Создание клавиатуры с кнопками книг и кнопками навигации"""
    keyboard = []

    if pages_of_books:
        books_in_page = pages_of_books[page]

        if books_in_page:
            for book in books_in_page:
                # ДОБАВЛЯЕМ ЭМОДЗИ РЕЙТИНГА
                rating_emoji = get_rating_emoji(book.LibRate)
                text = f"{rating_emoji} {book.Title} ({book.LastName} {book.FirstName}) {format_size(book.BookSize)}/{book.Genre}"
                if book.SearchYear != 0:
                    text += f"/{str(book.SearchYear)}"
                keyboard.append([InlineKeyboardButton(
                    text,
                    callback_data = f"book_info:{book.FileName}"
                )])

            # Добавляем кнопки для навигации
            add_navigation_buttons(keyboard, SEARCH_TYPE_BOOKS, page, pages_of_books, context)

            # Добавляем кнопку скачивания CSV
            keyboard.append([InlineKeyboardButton(t("search.download",context), callback_data="download_books_csv")])

            # Добавляем кнопку "Назад к сериям" только при поиске по сериям (не из карточки книги)
            if search_context == SEARCH_TYPE_SERIES and not from_book_info:
                keyboard.append([InlineKeyboardButton(t("search.pagination.series",context), callback_data="back_to_series")])

            # Добавляем кнопку "Назад к авторам" только если пользователь в режиме поиска по авторам (не из аннотации)
            elif search_context == SEARCH_TYPE_AUTHORS and get_user_params(context).SearchType == SEARCH_TYPE_AUTHORS:
                # Добавляем кнопку "Об авторе/переводчике" при поиске по авторам
                author_id = get_current_author_id(context)
                person_type = get_current_person_type(context)
                # Используем специфичный текст для автора или переводчика
                if person_type == 'translator':
                    about_button_text = t("search.author_about_translator", context)
                else:
                    about_button_text = t("search.author_about_author", context)
                keyboard.append([InlineKeyboardButton(about_button_text, callback_data=f"author_info:{author_id}")])
                keyboard.append([InlineKeyboardButton(t("search.pagination.authors",context), callback_data="back_to_authors")])

            add_close_button(keyboard, context)

    return keyboard


def create_series_keyboard(page, pages_of_series, context):
    """ Создание клавиатуры с кнопками из найденных серий книг """
    keyboard = []

    if pages_of_series:
        series_in_page = pages_of_series[page]

        if series_in_page:
            for idx, (series_name, series_id, book_count) in enumerate(series_in_page):
                text = f"{series_name} ({book_count})"
                keyboard.append([InlineKeyboardButton(
                    text,
                    callback_data = f"show_series:{series_id}"
                )])

            # Добавляем кнопки для навигации
            add_navigation_buttons(keyboard, SEARCH_TYPE_SERIES, page, pages_of_series, context)

            add_close_button(keyboard, context)

    return keyboard


def create_authors_keyboard(page, pages_of_authors, context):
    """ создание клавиатуры для авторов/переводчиков """
    keyboard = []

    if pages_of_authors:
        authors_in_page = pages_of_authors[page]

        if authors_in_page:
            for idx, (author_name, book_count, author_id, person_type) in enumerate(authors_in_page):
                text = f"{author_name.strip()} ({book_count}){(' ' + t('author.translator',context)) if person_type != 'author' else ''}"
                keyboard.append([InlineKeyboardButton(
                    text,
                    callback_data = f"show_author:{author_id}:{person_type}"
                )])

            # Добавляем кнопки для навигации
            add_navigation_buttons(keyboard, SEARCH_TYPE_AUTHORS, page, pages_of_authors, context)

            add_close_button(keyboard, context)

    return keyboard


def create_genre_filter_keyboard(parent_genre_index: int, current_genre_ids: list, genres: list, context,
                                 back_callback: str = "back_to_settings") -> InlineKeyboardMarkup:
    """
    Creates keyboard for child genre selection with checkmarks.

    Args:
        parent_genre_index: Index of parent genre category
        current_genre_ids: List of currently selected genre IDs
        genres: List of (genre_name, count, genre_id) tuples
        context: Telegram callback context
        back_callback: Callback data for back button (default: "back_to_settings")

    Returns:
        InlineKeyboardMarkup with child genre buttons
    """
    keyboard = []

    for genre_name, count, genre_id in genres:
        is_selected = str(genre_id) in current_genre_ids
        emoji = "✔" if is_selected else ""
        count_text = f" ({count:,})".replace(",", " ") if count else " (0)"
        button_text = f"{emoji} {genre_name}{count_text}"
        keyboard.append([InlineKeyboardButton(
            button_text,
            callback_data=f"toggle_genre:{genre_id}:{parent_genre_index}"
        )])

    # Add Select All / Clear All button
    all_selected = all(str(g[2]) in current_genre_ids for g in genres)
    switch_text = t("common.clear_all", context) if all_selected else t("common.select_all", context)

    keyboard.append([InlineKeyboardButton(
        switch_text,
        callback_data=f"switch_genre_group_{parent_genre_index}"
    )])

    # Add back button
    keyboard.append([InlineKeyboardButton(
        t('common.back', context),
        callback_data=back_callback
    )])

    return InlineKeyboardMarkup(keyboard)


# def get_book_title_safe(context: CallbackContext, book_id: int) -> str:
#     """
#     Получает название книги безопасно (кеш → БД → fallback)
#
#     Args:
#         context: Telegram context
#         book_id: ID книги
#
#     Returns:
#         Название книги или "Book #{book_id}"
#     """
#
#     # 2. Запрашиваем из БД (используем старый класс)
#     try:
#         from database import DB_BOOKS
#
#         # Используем метод connect() старого класса
#         with DB_BOOKS.connect() as conn:
#             cursor = conn.cursor()
#             cursor.execute("SELECT Title FROM cb_libbook WHERE BookID = %s LIMIT 1", (book_id,))
#             result = cursor.fetchone()
#
#             if result and result[0]:
#                 title = str(result[0])
#                 # print(f"DEBUG: get book title from DB")
#                 return title
#     except Exception as e:
#         print(f"Error fetching book title from DB: {e}")
#
#     # 3. Fallback - если всё упало
#     return f"Book #{book_id}"