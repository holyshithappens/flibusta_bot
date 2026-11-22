from typing import Dict, List, Set, Tuple
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import CallbackContext

from .handlers_utils import add_close_button, edit_or_reply_message, create_back_button, create_genre_filter_keyboard
from .database import DB_BOOKS
from .constants import SETTING_MAX_BOOKS, SETTING_LANG_SEARCH, SETTING_SIZE_LIMIT, \
    SETTING_BOOK_FORMAT, SETTING_SEARCH_TYPE, SETTING_OPTIONS, SETTING_TITLES, SETTING_RATING_FILTER, BOOK_RATINGS, \
    SETTING_SEARCH_AREA, SETTING_LOCALE, UI_SEPARATOR, SETTING_GENRE_FILTER, SETTING_YEAR_FILTER, \
    ANCIENT_YEARS_THRESHOLD, BOOK_SIZE_RANGES, BOOK_SIZE_RANGE_MAP, BOOK_SIZE_RANGE_ORDER
from .context import get_user_params, update_user_params
from .core.structured_logger import structured_logger
from .i18n import t, set_user_locale, get_setting_title


# ===== НАСТРОЙКИ =====
async def show_settings_menu(update, context, from_callback=False):
    """Показывает главное меню настроек"""
    if from_callback:
        settings_keyboard = create_settings_menu(context)
        add_close_button(settings_keyboard, context)
        reply_markup = InlineKeyboardMarkup(settings_keyboard)
        await update.edit_message_text(t('settings.menu.title', context), reply_markup=reply_markup)
    else:
        # query = update.callback_query
        settings_keyboard = create_settings_menu(context)
        add_close_button(settings_keyboard, context)
        reply_markup = InlineKeyboardMarkup(settings_keyboard)
        await update.message.reply_text(t('settings.menu.title', context), reply_markup=reply_markup)
        # user = update.message.from_user

    # logger.log_user_action(user, "showed settings menu")


async def handle_set_max_books(update, context, action, params):
    """Показывает настройки максимального вывода"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.MaxBooks

    options =  SETTING_OPTIONS[SETTING_MAX_BOOKS]
    reply_markup = create_settings_keyboard(SETTING_MAX_BOOKS, current_value, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_MAX_BOOKS, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed max books setting for user")


async def handle_set_lang_search(update, context, action, params):
    """Показывает настройки языка поиска"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.Lang

    # Получаем языки из БД и преобразуем в нужный формат
    langs = DB_BOOKS.get_langs()
    options = [(lang[0], lang[0]) for lang in langs if lang[0]]

    reply_markup = create_settings_keyboard(SETTING_LANG_SEARCH, current_value, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_LANG_SEARCH, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed langs of books setting for user")


# async def handle_set_sort_order(query, context, action, params):
#     """Показывает настройки сортировки"""
#     user_params = get_user_params(context)
#     current_value = user_params.DateSortOrder
#
#     options = SETTING_OPTIONS[SETTING_SORT_ORDER]
#     reply_markup = create_settings_keyboard(SETTING_SORT_ORDER, current_value, options)
#
#     await edit_or_reply_message(query, SETTING_TITLES[SETTING_SORT_ORDER], reply_markup)
#     logger.log_user_action(query.from_user, "showed sort order setting for user")


async def handle_set_size_limit(update, context, action, params):
    """Показывает настройки ограничения размера"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.BookSize or ''

    # Преобразуем текущее значение в список выбранных диапазонов
    current_sizes = [s for s in current_value.split(',') if s]

    options = [
        (size_id, t(label_key, context))
        for size_id, label_key in SETTING_OPTIONS[SETTING_SIZE_LIMIT]
    ]
    reply_markup = create_size_filter_keyboard(current_sizes, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_SIZE_LIMIT, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed size limit setting for user")


async def handle_set_book_format(update, context, action, params):
    """Показывает настройки формата книг"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.BookFormat

    options = [
        (value, t(label, context))
        for value, label in SETTING_OPTIONS[SETTING_BOOK_FORMAT]
    ]
    reply_markup = create_settings_keyboard(SETTING_BOOK_FORMAT, current_value, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_BOOK_FORMAT, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed book format setting for user")


async def handle_set_search_type(update, context, action, params):
    """Показывает настройки типа поиска"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.SearchType

    # options = [
    #     (value, t(label, context))
    #     for value, label in SETTING_OPTIONS[SETTING_SEARCH_TYPE]
    # ]
    options = [
        x if x == UI_SEPARATOR else (x[0], t(x[1], context))
        for x in SETTING_OPTIONS[SETTING_SEARCH_TYPE]
    ]

    reply_markup = create_settings_keyboard(SETTING_SEARCH_TYPE, current_value, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_SEARCH_TYPE, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed search type setting")


async def handle_set_rating_filter(update, context, action, params):
    """Показывает настройки фильтра по рейтингу"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.Rating

    # Преобразуем текущее значение в список для отображения
    current_ratings = current_value.split(',') if current_value else []

    options = [
        (key, t(label, context))
        for key, label in SETTING_OPTIONS[SETTING_RATING_FILTER]
    ]
    # print(f"DEBUG: options={options}")
    reply_markup = create_rating_filter_keyboard(current_ratings, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_RATING_FILTER, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed rating filter setting")


def create_size_filter_keyboard(current_sizes, options, context):
    """Создает клавиатуру для множественного выбора диапазонов размера"""
    keyboard = []
    selected = set(current_sizes)

    row = []
    for value, display_text in options:
        is_selected = str(value) in selected
        emoji = "✔" if is_selected else ""
        button_text = f"{emoji} {display_text}"

        row.append(InlineKeyboardButton(
            button_text,
            callback_data=f"toggle_size_{value}"
        ))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    # Кнопка сброса
    keyboard.append([InlineKeyboardButton(t("common.reset_all", context), callback_data="reset_sizes")])

    # Кнопка назад
    keyboard += create_back_button(context)

    return InlineKeyboardMarkup(keyboard)


async def handle_toggle_size(update, context, action, params):
    """Обрабатывает переключение диапазона размера в фильтре"""
    query = update.callback_query
    size_value = action.removeprefix('toggle_size_')

    if size_value not in BOOK_SIZE_RANGE_MAP:
        return

    current_filter = get_user_params(context).BookSize or ''
    current_sizes = [s for s in current_filter.split(',') if s]

    if size_value in current_sizes:
        current_sizes.remove(size_value)
    else:
        current_sizes.append(size_value)

    # Сохраняем в порядке, определенном BOOK_SIZE_RANGE_ORDER
    current_sizes.sort(key=lambda s: BOOK_SIZE_RANGE_ORDER.get(s, 0))
    new_filter = ','.join(current_sizes)
    update_user_params(context, BookSize=new_filter)

    # Обновляем клавиатуру
    options = [
        (size_id, t(label_key, context))
        for size_id, label_key in SETTING_OPTIONS[SETTING_SIZE_LIMIT]
    ]
    reply_markup = create_size_filter_keyboard(current_sizes, options, context)

    try:
        await query.edit_message_text(t(SETTING_TITLES[SETTING_SIZE_LIMIT], context), reply_markup=reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e

    structured_logger.log_settings_change(
        user_id=query.from_user.id,
        username=query.from_user.username or query.from_user.first_name or "Unknown",
        setting_name="BookSize",
        old_value=current_filter,
        new_value=new_filter,
        chat_type=query.message.chat.type,
        chat_id=query.message.chat.id
    )


async def handle_reset_sizes(update, context, action, params):
    """Сбрасывает все выбранные диапазоны размера"""
    query = update.callback_query
    current_filter = get_user_params(context).BookSize or ''
    update_user_params(context, BookSize='')

    # Обновляем клавиатуру
    options = [
        (size_id, t(label_key, context))
        for size_id, label_key in SETTING_OPTIONS[SETTING_SIZE_LIMIT]
    ]
    reply_markup = create_size_filter_keyboard([], options, context)

    await query.edit_message_text(t(SETTING_TITLES[SETTING_SIZE_LIMIT], context), reply_markup=reply_markup)
    structured_logger.log_settings_change(
        user_id=query.from_user.id,
        username=query.from_user.username or query.from_user.first_name or "Unknown",
        setting_name="BookSize",
        old_value=current_filter,
        new_value="",
        chat_type=query.message.chat.type,
        chat_id=query.message.chat.id
    )


async def handle_set_actions(update, context, action, params):
    """Обрабатывает все set_ действия"""
    query = update.callback_query
    user = query.from_user
    action = query.data
    user_params = get_user_params(context)

    # Определяем тип настройки из action
    if action.startswith(f'set_{SETTING_MAX_BOOKS}_to_'):
        setting_type = SETTING_MAX_BOOKS
        old_value = user_params.MaxBooks
        new_value = int(action.removeprefix(f'set_{SETTING_MAX_BOOKS}_to_'))
        update_user_params(context, MaxBooks=new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="MaxBooks",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )

    elif action.startswith(f'set_{SETTING_LANG_SEARCH}_to_'):
        setting_type = SETTING_LANG_SEARCH
        old_value = user_params.Lang
        new_value = action.removeprefix(f'set_{SETTING_LANG_SEARCH}_to_')
        update_user_params(context, Lang=new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="Lang",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )

    # elif action.startswith(f'set_{SETTING_SORT_ORDER}_to_'):
    #     setting_type = SETTING_SORT_ORDER
    #     new_value = action.removeprefix(f'set_{SETTING_SORT_ORDER}_to_')
    #     update_user_params(context, DateSortOrder=new_value)

    elif action.startswith(f'set_{SETTING_BOOK_FORMAT}_to_'):
        setting_type = SETTING_BOOK_FORMAT
        old_value = user_params.BookFormat
        new_value = action.removeprefix(f'set_{SETTING_BOOK_FORMAT}_to_')
        update_user_params(context, BookFormat=new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="BookFormat",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )

    elif action.startswith(f'set_{SETTING_SEARCH_TYPE}_to_'):
        setting_type = SETTING_SEARCH_TYPE
        old_value = user_params.SearchType
        new_value = action.removeprefix(f'set_{SETTING_SEARCH_TYPE}_to_')
        update_user_params(context, SearchType=new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="SearchType",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )

    elif action.startswith(f'set_{SETTING_SEARCH_AREA}_to_'):
        setting_type = SETTING_SEARCH_AREA
        old_value = user_params.SearchArea
        new_value = action.removeprefix(f'set_{SETTING_SEARCH_AREA}_to_')
        update_user_params(context, SearchArea=new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="SearchArea",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )
    
    elif action.startswith(f'set_{SETTING_LOCALE}_to_'):
        setting_type = SETTING_LOCALE
        old_value = getattr(user_params, 'Locale', '') or 'ru'
        new_value = action.removeprefix(f'set_{SETTING_LOCALE}_to_')
        # Update locale using the i18n function (handles DB and context cache)
        set_user_locale(context, user.id, new_value)
        structured_logger.log_settings_change(
            user_id=user.id,
            username=user.username or user.first_name or "Unknown",
            setting_name="Locale",
            old_value=old_value,
            new_value=new_value,
            chat_type="private",
            chat_id=user.id
        )
    elif action == f'set_{SETTING_YEAR_FILTER}':
        setting_type = SETTING_YEAR_FILTER
        await handle_set_year_filter(update, context, action, params)
        return
    else:
        return

    # Создаем обновленную клавиатуру
    if setting_type == 'lang_search':
        langs = DB_BOOKS.get_langs()
        options = [(lang[0], lang[0]) for lang in langs if lang[0]]
    else:
        options = [
            x if x == UI_SEPARATOR else (x[0], t(x[1],context))
            for x in SETTING_OPTIONS[setting_type]
        ]

    reply_markup = create_settings_keyboard(setting_type, new_value, options, context)

    # print(f"DEBUG: {setting_type} {new_value}")

    # Обновляем сообщение
    # For locale setting, use localized title
    title = get_setting_title(setting_type, context)
    
    try:
        await query.edit_message_text(title, reply_markup=reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e

    # Логируем действие
    # logger.log_user_action(user, f"set {setting_type} to {new_value}")


async def handle_set_search_area(update, context, action, params):
    """Показывает настройки дополнительного поиска"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = user_params.SearchArea

    options = [
        x if x == UI_SEPARATOR else (x[0], t(x[1], context))
        for x in SETTING_OPTIONS[SETTING_SEARCH_AREA]
    ]

    reply_markup = create_settings_keyboard(SETTING_SEARCH_AREA, current_value, options, context)

    await edit_or_reply_message(query, get_setting_title(SETTING_SEARCH_AREA, context), reply_markup)
    # logger.log_user_action(query.from_user, "showed search area setting")


async def handle_set_locale(update, context, action, params):
    """Shows language selection menu"""
    query = update.callback_query
    user_params = get_user_params(context)
    current_value = getattr(user_params, 'Locale', '') or 'ru'
    
    options = [
        (value, t(label,context)) for value, label in
        SETTING_OPTIONS[SETTING_LOCALE]
    ]
    reply_markup = create_settings_keyboard(SETTING_LOCALE, current_value, options, context)
    
    title = t('settings.menu.locale', context)
    await edit_or_reply_message(query, title, reply_markup)


def create_settings_menu(context:CallbackContext):
    """Создает главное меню настроек"""
    keyboard = []

    for setting_type, text in SETTING_TITLES.items():
        # Получаем текущее значение настройки, если передан контекст
        current_display = ""
        try:
            user_params = get_user_params(context)
            # Форматируем значение для отображения
            if setting_type == SETTING_MAX_BOOKS:
                current_value = user_params.MaxBooks
                current_display = f"({current_value})"

            elif setting_type == SETTING_LANG_SEARCH:
                current_value = user_params.Lang
                current_display = f"({current_value})" if current_value else ""

            # elif setting_type == SETTING_SORT_ORDER:
            #     # Ищем отображаемое значение в списке настроек
            #     current_value = user_params.DateSortOrder
            #     for value, display in SETTING_OPTIONS[SETTING_SORT_ORDER]:
            #         if value == current_value:
            #             current_display = f"({display})"
            #             break

            elif setting_type == SETTING_SIZE_LIMIT:
                current_value = getattr(user_params, 'BookSize', '') or ''
                if current_value:
                    size_count = len([s for s in current_value.split(',') if s in BOOK_SIZE_RANGE_MAP])
                    current_display = f"({size_count})" if size_count else ""

            elif setting_type == SETTING_BOOK_FORMAT:
                # Ищем отображаемое значение в списке настроек
                current_value = user_params.BookFormat
                current_display = f"({t(current_value,context)})"

            elif setting_type == SETTING_SEARCH_TYPE:
                # Ищем отображаемое значение в списке настроек
                current_value = user_params.SearchType
                for option in SETTING_OPTIONS[SETTING_SEARCH_TYPE]:
                    if option == UI_SEPARATOR:
                        continue
                    value, display = option
                    if value == current_value:
                        current_display = f"({t(display,context)})"
                        break

            elif setting_type == SETTING_RATING_FILTER:
                current_value = user_params.Rating
                if current_value:
                    # Для рейтинга показываем только эмодзи
                    ratings = current_value.split(',')
                    emojis = "".join([BOOK_RATINGS.get(r, ("⚪️", ""))[0] for r in ratings if r])
                    current_display = f"({emojis})" if emojis else ""

            elif setting_type == SETTING_SEARCH_AREA:
                # Ищем отображаемое значение в списке настроек
                current_value = user_params.SearchArea
                for option in SETTING_OPTIONS[SETTING_SEARCH_AREA]:
                    if option == UI_SEPARATOR:
                        continue
                    value, display = option
                    if value == current_value:
                        current_display = f"({t(display,context)})"
                        break
            
            elif setting_type == SETTING_LOCALE:
                # Display current locale with flag
                current_value = getattr(user_params, 'Locale', '') or 'ru'
                for option in SETTING_OPTIONS[SETTING_LOCALE]:
                    value, display = option
                    if value == current_value:
                        current_display = f"({t(display,context)})"
                        break

            elif setting_type == SETTING_GENRE_FILTER:
                current_value = getattr(user_params, 'GenreFilter', '')
                if current_value:
                    genre_count = len([g for g in current_value.split(',') if g])
                    current_display = f"({genre_count})" if genre_count else ""

            elif setting_type == SETTING_YEAR_FILTER:
                current_value = getattr(user_params, 'YearFilter', '')
                if current_value:
                    year_count = len([y for y in current_value.split(',') if y])
                    current_display = f"({year_count})" if year_count else ""

        except Exception as e:
            print(f"Error getting setting {setting_type}: {e}")

        button_text = f"{t(text,context)} {current_display}".strip()
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"set_{setting_type}")])

    return keyboard


def create_settings_keyboard(setting_type, current_value, options, context):
    """
    Создает клавиатуру для настроек с галочками и кнопкой назад
    :param setting_type: тип настройки (для callback_data)
    :param current_value: текущее значение настройки
    :param options: список опций в формате [(value, display_text), ...]
    """
    keyboard = []

    if setting_type == SETTING_LANG_SEARCH:
        # Особый случай для языка - добавляем кнопку сброса
        if current_value:
            keyboard.append([
                InlineKeyboardButton(
                    # f"✔ {current_value} - сбросить",
                    t("common.reset_lang",context,lang=current_value),
                    callback_data=f"set_{setting_type}_to_"
                )
            ])

        # Создаем кнопки языков
        buttons = []
        for value, display_text in options:
            buttons.append(InlineKeyboardButton(
                f"{display_text}",
                callback_data=f"set_{setting_type}_to_{value}"
            ))

        # Группируем по 8 кнопок в строку
        keyboard.extend([buttons[i:i + 8] for i in range(0, len(buttons), 8)])

    else:
        # Для остальных настроек - кнопки в строку
        row = []
        for option in options:
            if option == UI_SEPARATOR:
                if row:  # не добавляем пустую строку
                    keyboard.append(row)
                    row = []
                continue

            value, display_text = option
            row.append(InlineKeyboardButton(
                f"{'✔️ ' if str(value) == str(current_value) else ''}{display_text}",
                callback_data=f"set_{setting_type}_to_{value}"
            ))
        if row: # Добавляем последнюю строку
            keyboard.append(row)

    # Добавляем кнопку "Назад"
    keyboard += create_back_button(context)

    return InlineKeyboardMarkup(keyboard)


def create_rating_filter_keyboard(current_ratings, options, context):
    """Создает клавиатуру для множественного выбора рейтингов"""
    keyboard = []

    for value, display_text in options:
        is_selected = str(value) in current_ratings
        emoji = "✔" if is_selected else ""
        button_text = f"{emoji} {display_text}"

        keyboard.append([InlineKeyboardButton(
            button_text,
            callback_data=f"toggle_rating_{value}"
        )])

    # Кнопка сброса
    keyboard.append([InlineKeyboardButton(t("common.reset_all", context), callback_data="reset_ratings")])

    # Кнопка назад
    keyboard += create_back_button(context)

    return InlineKeyboardMarkup(keyboard)


def get_parent_genre_state(parent_genre: str, child_genre_list: List[Tuple],
                           active_genre_ids: Set[str]) -> str:
    """
    Returns emoji indicator for parent genre based on child selection state.

    Args:
        parent_genre: Name of parent genre category
        child_genre_list: List of (genre_name, count, genre_id) tuples
        active_genre_ids: Set of currently selected genre IDs

    Returns:
        Empty string, "🔸", or "🔹" based on selection state
    """
    child_ids = {str(g[2]) for g in child_genre_list}
    if not child_ids:
        return ""

    selected_count = len(child_ids & active_genre_ids)
    total_count = len(child_ids)

    if selected_count == 0:
        return ""
    elif selected_count == total_count:
        # return "✔"
        return "🔹"
    else:
        return "🔸"


def create_genre_filter_parent_keyboard(context, parent_genres: List[Tuple],
                                         active_genre_ids: Set[str], locale: str,
                                         all_child_genres: Dict[str, List[Tuple]]) -> List[List[InlineKeyboardButton]]:
    """
    Creates parent genre keyboard with 3-state indicators.

    Args:
        context: Telegram callback context
        parent_genres: List of (genre_name, count) tuples
        active_genre_ids: Set of genre ID strings currently active as filters
        locale: User's locale for fetching child genres
        all_child_genres: Pre-fetched dict of {parent_genre_name: [(genre_name, count, genre_id), ...]}
                           to avoid N+1 query problem

    Returns:
        List of keyboard button rows
    """
    keyboard = []

    for idx, (genre_name, count) in enumerate(parent_genres):
        # Use pre-fetched child genres (avoids N+1 query)
        child_genres = all_child_genres.get(genre_name, [])

        # Calculate 3-state indicator
        state_emoji = get_parent_genre_state(genre_name, child_genres, active_genre_ids)

        # Show book count in brackets (not active count)
        count_text = f" ({count:,})".replace(",", " ") if count else " (0)"
        button_text = f"{state_emoji} {genre_name}{count_text}".strip()

        keyboard.append([InlineKeyboardButton(
            button_text,
            callback_data=f"show_genre_filter:{idx}"
        )])

        # print(f"[DEBUG] button_text={button_text}, callback_data={idx}")

    # Add Clear All Genres button
    if active_genre_ids:
        keyboard.append([InlineKeyboardButton(
            t("common.clear_all_genres", context),
            callback_data="clear_all_genres"
        )])

    # Add back button
    keyboard += create_back_button(context)

    return keyboard


async def handle_set_genre_filter(update, context, action, params):
    """
    Shows genre filter settings menu.
    Entry point from main settings menu (/set).
    """
    query = update.callback_query
    user_params = get_user_params(context)
    locale = user_params.Locale or 'ru'

    # Get parent genres
    parent_genres = DB_BOOKS.get_parent_genres_count(locale)

    # Preload child genres cache for all parent genres (one query)
    DB_BOOKS.load_all_child_genres_cache(locale)

    # Get current active genre IDs (filter out empty strings from split)
    current_filter = user_params.GenreFilter
    active_genre_ids = set(g for g in current_filter.split(',') if g) if current_filter else set()

    # Pre-fetch all child genres to avoid N+1 query in keyboard builder
    all_child_genres = {}
    for genre_name, *_ in parent_genres:
        all_child_genres[genre_name] = DB_BOOKS.get_genres_with_counts(genre_name, locale)

    keyboard = create_genre_filter_parent_keyboard(
        context, parent_genres, active_genre_ids, locale, all_child_genres
    )
    reply_markup = InlineKeyboardMarkup(keyboard)

    try:
        await edit_or_reply_message(query, t('settings.menu.genre_filter', context), reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e


async def handle_set_year_filter(update, context, action, params):
    """Shows year filter settings menu."""
    query = update.callback_query
    user_params = get_user_params(context)
    current_filter = user_params.YearFilter

    # Get year bins
    year_bins = DB_BOOKS.get_year_bins()

    # Parse current filter
    current_selected = set(b.strip() for b in current_filter.split(',') if b)

    # Build merged list: current bins + any stored bin_ids not found in current bins
    current_bin_ids = {b[0] for b in year_bins}
    all_bin_ids = set(b[0] for b in year_bins)

    # Add orphaned stored filters
    for bin_id in current_selected:
        if bin_id not in current_bin_ids:
            all_bin_ids.add(bin_id)

    # Build keyboard
    reply_markup = create_year_filter_keyboard(year_bins, current_selected, all_bin_ids, context)

    try:
        await edit_or_reply_message(query, t('settings.menu.year_filter', context), reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e


async def handle_toggle_year(update, context, action, params):
    """Toggles a year bin in the year filter."""
    query = update.callback_query
    bin_id = params[0]
    user_params = get_user_params(context)

    current_filter = user_params.YearFilter
    current_selected = set(b.strip() for b in current_filter.split(',') if b)

    if bin_id in current_selected:
        current_selected.remove(bin_id)
    else:
        current_selected.add(bin_id)

    new_filter = ','.join(sorted(current_selected))
    update_user_params(context, YearFilter=new_filter)

    # Refresh keyboard
    year_bins = DB_BOOKS.get_year_bins()
    current_bin_ids = {b[0] for b in year_bins}
    all_bin_ids = set(b[0] for b in year_bins)
    for b_id in current_selected:
        if b_id not in current_bin_ids:
            all_bin_ids.add(b_id)

    keyboard = create_year_filter_keyboard(year_bins, current_selected, all_bin_ids, context)
    reply_markup = keyboard

    try:
        await query.edit_message_text(t('settings.menu.year_filter', context), reply_markup=reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e

    structured_logger.log_settings_change(
        user_id=query.from_user.id,
        username=query.from_user.username or query.from_user.first_name or "Unknown",
        setting_name="year_filter",
        old_value=current_filter,
        new_value=new_filter,
        chat_type="private",
        chat_id=query.message.chat.id
    )


async def handle_clear_all_years(update, context, action, params):
    """Clears all year filters."""
    query = update.callback_query
    old_filter = get_user_params(context).YearFilter
    update_user_params(context, YearFilter='')

    # Refresh keyboard
    year_bins = DB_BOOKS.get_year_bins()
    keyboard = create_year_filter_keyboard(year_bins, set(), set(), context)
    reply_markup = keyboard

    try:
        await query.edit_message_text(t('settings.menu.year_filter', context), reply_markup=reply_markup)
    except BadRequest as e:
        if "Message is not modified" not in str(e):
            raise e

    structured_logger.log_settings_change(
        user_id=query.from_user.id,
        username=query.from_user.username or query.from_user.first_name or "Unknown",
        setting_name="year_filter",
        old_value=old_filter,
        new_value="",
        chat_type="private",
        chat_id=query.message.chat.id
    )


def get_year_bin_display(bin_id: str, context) -> str:
    """Возвращает локализованное название корзины годов по её bin_id."""
    if bin_id == '0':
        return t('common.year_bins.unknown', context)
    if bin_id == 'negative':
        return t('common.year_bins.negative', context)
    if bin_id == 'ancient':
        return t('common.year_bins.ancient', context, year=ANCIENT_YEARS_THRESHOLD)
    if bin_id == 'future':
        return t('common.year_bins.future', context, year=datetime.now().year)
    return bin_id


def create_year_filter_keyboard(year_bins, selected_bins, all_bin_ids, context):
    """
    Creates keyboard for year filter selection with checkmarks and book counts.

    Args:
        year_bins: List of (bin_id, book_count) tuples from DB
        selected_bins: Set of currently selected bin_ids
        all_bin_ids: Set of all bin_ids including orphaned stored filters
        context: Telegram callback context
    """
    keyboard = []
    row = []
    rendered = set()

    for bin_id, book_count in year_bins:
        if bin_id in rendered:
            continue
        rendered.add(bin_id)
        is_selected = bin_id in selected_bins
        emoji = "✔" if is_selected else ""
        count_text = f" ({book_count:,})".replace(",", " ") if book_count else " (0)"
        button_text = f"{emoji} {get_year_bin_display(bin_id, context)}{count_text}"

        row.append(InlineKeyboardButton(
            button_text,
            callback_data=f"toggle_year:{bin_id}"
        ))
        if len(row) == 2:
            keyboard.append(row)
            row = []

    if row:
        keyboard.append(row)
        row = []

    # Add orphaned stored filters that are not in current bins
    for bin_id in sorted(all_bin_ids - rendered):
        if bin_id in rendered:
            continue
        rendered.add(bin_id)
        emoji = "✔" if bin_id in selected_bins else ""
        button_text = f"{emoji} {get_year_bin_display(bin_id, context)}"
        row.append(InlineKeyboardButton(
            button_text,
            callback_data=f"toggle_year:{bin_id}"
        ))
        if len(row) == 2:
            keyboard.append(row)
            row = []

    if row:
        keyboard.append(row)

    # Add Clear All button if selections exist
    if selected_bins:
        keyboard.append([InlineKeyboardButton(
            t("common.clear_all_years", context),
            callback_data="clear_all_years"
        )])

    # Add back button
    keyboard += create_back_button(context)

    return InlineKeyboardMarkup(keyboard)


# def create_settings_menu(context:CallbackContext):
#     """Создает главное меню настроек"""
#     keyboard = []
#
#     for setting_type, text in SETTING_TITLES.items():
#         # Получаем текущее значение настройки, если передан контекст
#         current_display = ""
#         try:
#             user_params = get_user_params(context)
#             # Форматируем значение для отображения
#             if setting_type == SETTING_MAX_BOOKS:
#                 current_value = user_params.MaxBooks
#                 current_display = f"({current_value})"
#
#             elif setting_type == SETTING_LANG_SEARCH:
#                 current_value = user_params.Lang
#                 current_display = f"({current_value})" if current_value else ""
#
#             elif setting_type == SETTING_SIZE_LIMIT:
#                 current_value = user_params.BookSize
#                 for option in SETTING_OPTIONS[SETTING_SIZE_LIMIT]:
#                     if option == UI_SEPARATOR:
#                         continue
#                     value, display = option
#                     if value == current_value:
#                         current_display = f"({t(display,context)})" if value else ""
#                         break
#
#             elif setting_type == SETTING_BOOK_FORMAT:
#                 current_value = user_params.BookFormat
#                 current_display = f"({t(current_value,context)})"
#
#             elif setting_type == SETTING_SEARCH_TYPE:
#                 current_value = user_params.SearchType
#                 for option in SETTING_OPTIONS[SETTING_SEARCH_TYPE]:
#                     if option == UI_SEPARATOR:
#                         continue
#                     value, display = option
#                     if value == current_value:
#                         current_display = f"({t(display,context)})"
#                         break
#
#             elif setting_type == SETTING_RATING_FILTER:
#                 current_value = user_params.Rating
#                 if current_value:
#                     ratings = current_value.split(',')
#                     emojis = "".join([BOOK_RATINGS.get(r, ("⚪️", ""))[0] for r in ratings if r])
#                     current_display = f"({emojis})" if emojis else ""
#
#             elif setting_type == SETTING_SEARCH_AREA:
#                 current_value = user_params.SearchArea
#                 for option in SETTING_OPTIONS[SETTING_SEARCH_AREA]:
#                     if option == UI_SEPARATOR:
#                         continue
#                     value, display = option
#                     if value == current_value:
#                         current_display = f"({t(display,context)})"
#                         break
#
#             elif setting_type == SETTING_LOCALE:
#                 current_value = getattr(user_params, 'Locale', '') or 'ru'
#                 for option in SETTING_OPTIONS[SETTING_LOCALE]:
#                     value, display = option
#                     if value == current_value:
#                         current_display = f"({t(display,context)})"
#                         break
#
#             elif setting_type == SETTING_GENRE_FILTER:
#                 current_value = getattr(user_params, 'GenreFilter', '')
#                 if current_value:
#                     genre_count = len([g for g in current_value.split(',') if g])
#                     current_display = f"({genre_count})" if genre_count else ""
#
#             elif setting_type == SETTING_YEAR_FILTER:
#                 current_value = getattr(user_params, 'YearFilter', '')
#                 if current_value:
#                     year_count = len([y for y in current_value.split(',') if y])
#                     current_display = f"({year_count})" if year_count else ""
#
#         except Exception as e:
#             print(f"Error getting setting {setting_type}: {e}")
#
#         button_text = f"{t(text,context)} {current_display}".strip()
#         keyboard.append([InlineKeyboardButton(button_text, callback_data=f"set_{setting_type}")])
#
#     return keyboard