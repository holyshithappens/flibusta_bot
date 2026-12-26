from datetime import datetime
from typing import Any, List, Optional

from telegram.ext import Application, CallbackContext

from .database import DatabaseSettings, UserSettingsType
# from custom_types import UserSettingsType


# Константы для ключей контекста
class CMConst:
    class CMC_UserParams:
        USER_PARAMS = "USER_PARAMS"

    class CMC_Proc:
        LAST_ACTIVITY = "last_activity"
        LAST_SERIES_PAGE = "last_series_page"
        LAST_AUTHORS_PAGE = "last_authors_page"
        CURRENT_AUTHOR_ID = "author_id"
        CURRENT_PERSON_TYPE = "person_type"
        CURRENT_SERIES_NAME = "current_series_name"
        CURRENT_AUTHOR_NAME = "current_author_name"
        LAST_BOT_MESSAGE_ID = "last_bot_message_id"
        LAST_SEARCH_QUERY = "last_search_query"
        SWITCH_SEARCH = "switch_search"  # переключатель поиска по популярным и новинкам
        DOWNLOAD_ACTIVITY = "download_activity"

    # Ключи для поисковых данных
    class CMC_SearchData:
        PAGES_OF_BOOKS = "PAGES_OF_BOOKS"
        FOUND_BOOKS_COUNT = "FOUND_BOOKS_COUNT"
        PAGES_OF_SERIES = "PAGES_OF_SERIES"
        FOUND_SERIES_COUNT = "FOUND_SERIES_COUNT"
        PAGES_OF_AUTHORS = "PAGES_OF_AUTHORS"
        FOUND_AUTHORS_COUNT = "FOUND_AUTHORS_COUNT"


class ContextManager:
    _instance = None
    _db_settings = None

    @classmethod
    def _init_db(cls):
        """Ленивая инициализация БД"""
        if cls._db_settings is None:
            cls._db_settings = DatabaseSettings()
            # Очищаем устаревшие значения фильтра размера (less800/more800) один раз
            try:
                cls._db_settings.clear_legacy_size_filters()
            except Exception as e:
                print(f"Note: Could not clear legacy size filters: {e}")

    @classmethod
    def _get_ids_from_context(cls, context: CallbackContext) -> tuple[Optional[int], Optional[int]]:
        """Извлекает user_id и chat_id из контекста"""
        user_id = getattr(context, "_user_id", None)
        chat_id = getattr(context, "_chat_id", None)
        return user_id, chat_id

    @classmethod
    def _get_bot_context_key(cls, context: CallbackContext) -> str:
        """Формирует ключ данных в контексте бота по char_id"""
        user_id, chat_id = cls._get_ids_from_context(context)
        return f"group_search_{chat_id}"

    @classmethod
    def _get_context_data(cls, context: CallbackContext) -> dict[str, Any]:
        """Получает соответствующий словарь контекста с автоматическим определением типа чата"""
        user_id, chat_id = cls._get_ids_from_context(context)
        is_private_chat = (user_id == chat_id)

        if is_private_chat:
            if hasattr(context, 'user_data'):
                return context.user_data  # type: ignore[return-value]
            return {}
        else:
            if chat_id and hasattr(context, 'bot_data'):
                search_context_key = cls._get_bot_context_key(context)
                if search_context_key not in context.bot_data:
                    context.bot_data[search_context_key] = {}
                return context.bot_data[search_context_key]  # type: ignore [no-any-return]
            return {}

    @classmethod
    def get(cls, context: CallbackContext, key: str, default: Optional[Any] = None) -> Optional[Any]:
        """Универсальный геттер для контекста"""
        # Особый случай для USER_PARAMS - загружаем из БД при необходимости
        if key == CMConst.CMC_UserParams.USER_PARAMS:
            return cls._get_user_params(context)

        data = cls._get_context_data(context)
        return data.get(key, default)

    @classmethod
    def set(cls, context: CallbackContext, key: str, value: Optional[Any]) -> None:
        """Универсальный сеттер для контекста"""
        # Особый случай для USER_PARAMS - обновляем в БД
        if key == CMConst.CMC_UserParams.USER_PARAMS:
            if value is not None:
                cls._update_user_params(context, value)
            return

        data = cls._get_context_data(context)
        data[key] = value

    @classmethod
    def delete(cls, context: CallbackContext, key: str) -> None:
        """Удаляет ключ из контекста"""
        data = cls._get_context_data(context)
        if key in data:
            del data[key]

    # @classmethod
    # def clear_search_data(cls, context: CallbackContext) -> None:
    #     """Очищает все поисковые данные"""
    #     search_keys = [value for key, value in vars(CMConst.CMC_SearchData).items() if not key.startswith("_")]
    #
    #     data = cls._get_context_data(context)
    #     for key in search_keys:
    #         if key in data:
    #             del data[key]

    @classmethod
    def _get_user_params(cls, context: CallbackContext) -> Optional[UserSettingsType]:
        """Получает настройки пользователя из контекста или БД"""
        cls._init_db()
        user_id, chat_id = cls._get_ids_from_context(context)

        if not user_id:
            return None

        # Пытаемся получить из контекста
        data = cls._get_context_data(context)
        if CMConst.CMC_UserParams.USER_PARAMS in data:
            cached = data[CMConst.CMC_UserParams.USER_PARAMS]
            # Проверяем что это правильный тип
            if isinstance(cached, tuple):  # UserSettingsType это namedtuple
                return cached  # type: ignore[return-value]
            return None

        # Загружаем из БД
        if cls._db_settings is None:  # ← Проверка
            return None

        user_settings: UserSettingsType = cls._db_settings.get_user_settings(user_id)

        # Сохраняем в контекст
        data[CMConst.CMC_UserParams.USER_PARAMS] = user_settings

        return user_settings

    @classmethod
    def _update_user_params(cls, context: CallbackContext, user_params: UserSettingsType) -> None:
        """Обновляет настройки пользователя в БД и контексте"""
        cls._init_db()
        user_id, chat_id = cls._get_ids_from_context(context)

        if not user_id or cls._db_settings is None:
            return

        # Обновляем в БД - преобразуем в dict явно
        if hasattr(user_params, "_asdict"):
            update_dict: dict[str, Any] = dict(user_params._asdict())  # ← Явное dict()
        else:
            # На случай если передали что-то другое
            return

        cls._db_settings.update_user_settings(user_id, **update_dict)

        # Обновляем в контексте
        data = cls._get_context_data(context)
        data[CMConst.CMC_UserParams.USER_PARAMS] = user_params

    @classmethod
    def update_user_params_partial(cls, context: CallbackContext, **kwargs: Any) -> None:
        """Частичное обновление настроек пользователя"""
        cls._init_db()
        user_id, chat_id = cls._get_ids_from_context(context)

        if not user_id or cls._db_settings is None:
            return

        # Получаем текущие настройки
        current_params = cls._get_user_params(context)
        if not current_params:
            return

        # Обновляем в БД
        cls._db_settings.update_user_settings(user_id, **kwargs)

        # Обновляем в контексте
        if hasattr(current_params, "_asdict"):
            current_dict = current_params._asdict()
            current_dict.update(kwargs)
            data = cls._get_context_data(context)
            data[CMConst.CMC_UserParams.USER_PARAMS] = UserSettingsType(**current_dict)

    @classmethod
    def cleanup_inactive_sessions(cls, app: Application, cleanup_interval: int) -> Any:
        """Очищает неактивные сессии"""
        cleaned_count_private = 0
        cleaned_count_group = 0

        # Очистка личных чатов
        if hasattr(app, "user_data"):
            for user_id, user_data in app.user_data.items():
                if cls._should_cleanup_session(user_data, cleanup_interval):
                    cls._cleanup_user_session(user_data)
                    cleaned_count_private += 1

        # Очистка групповых чатов
        if hasattr(app, "bot_data"):
            for key in list(app.bot_data.keys()):
                if key.startswith("group_search_"):
                    bot_data = app.bot_data[key]
                    if cls._should_cleanup_session(bot_data, cleanup_interval):
                        del app.bot_data[key]
                        cleaned_count_group += 1

        return cleaned_count_private, cleaned_count_group

    @classmethod
    def _should_cleanup_session(cls, session_data: dict[Any, Any], cleanup_interval: int) -> bool:
        """Проверяет, нужно ли очищать сессию"""
        if not isinstance(session_data, dict):
            return False

        last_activity = session_data.get(CMConst.CMC_Proc.LAST_ACTIVITY)
        return (
            isinstance(last_activity, datetime) and (datetime.now() - last_activity).total_seconds() > cleanup_interval
        )

    @classmethod
    def _cleanup_user_session(cls, user_data):
        """Очищает данные пользовательской сессии"""
        """Очищает данные пользовательской сессии"""
        for key in [
            value
            for cls in [CMConst.CMC_Proc, CMConst.CMC_SearchData]
            for key, value in vars(cls).items()
            if not key.startswith("_") and value != CMConst.CMC_Proc.DOWNLOAD_ACTIVITY
        ]:
            user_data.pop(key, None)

# Специализированные геттеры для часто используемых ключей
def set_last_activity(context: CallbackContext, dt: Any) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.LAST_ACTIVITY, dt)


def get_last_series_page(context: CallbackContext) -> int:
    result = ContextManager.get(context, CMConst.CMC_Proc.LAST_SERIES_PAGE, 0)
    return int(result)  # type: ignore[arg-type]


def set_last_series_page(context: CallbackContext, page: int) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.LAST_SERIES_PAGE, page)


def get_last_authors_page(context: CallbackContext) -> int:
    result = ContextManager.get(context, CMConst.CMC_Proc.LAST_AUTHORS_PAGE, 0)
    return int(result)  # type: ignore[arg-type]


def set_last_authors_page(context: CallbackContext, page: int) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.LAST_AUTHORS_PAGE, page)


def get_current_series_name(context: CallbackContext) -> str:
    result = ContextManager.get(context, CMConst.CMC_Proc.CURRENT_SERIES_NAME, "")
    return str(result)


def set_current_series_name(context: CallbackContext, series: str) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.CURRENT_SERIES_NAME, series)


def get_current_author_id(context: CallbackContext) -> int:
    result = ContextManager.get(context, CMConst.CMC_Proc.CURRENT_AUTHOR_ID, 0)
    # print(f"DEBUG: get_current_author_id={result}")
    return int(result)  # type: ignore[arg-type]


def set_current_author_id(context: CallbackContext, author_id: int) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.CURRENT_AUTHOR_ID, author_id)
    # print(f"DEBUG: set_current_author_id={author_id}")


def get_current_person_type(context: CallbackContext) -> str:
    result = ContextManager.get(context, CMConst.CMC_Proc.CURRENT_PERSON_TYPE, "author")
    return str(result)


def set_current_person_type(context: CallbackContext, person_type: str) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.CURRENT_PERSON_TYPE, person_type)


def get_current_author_name(context: CallbackContext) -> str:
    result = ContextManager.get(context, CMConst.CMC_Proc.CURRENT_AUTHOR_NAME, "")
    return str(result)


def set_current_author_name(context: CallbackContext, author_name: str) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.CURRENT_AUTHOR_NAME, author_name)


def get_last_bot_message_id(context: CallbackContext) -> Optional[int]:
    return ContextManager.get(context, CMConst.CMC_Proc.LAST_BOT_MESSAGE_ID)


def set_last_bot_message_id(context: CallbackContext, message_id: int) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.LAST_BOT_MESSAGE_ID, message_id)


def get_last_search_query(context: CallbackContext) -> Optional[str]:
    return ContextManager.get(context, CMConst.CMC_Proc.LAST_SEARCH_QUERY)


def set_last_search_query(context: CallbackContext, query: Optional[str]) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.LAST_SEARCH_QUERY, query)


def get_switch_search(context: CallbackContext) -> Optional[str]:
    return ContextManager.get(context, CMConst.CMC_Proc.SWITCH_SEARCH)


def set_switch_search(context: CallbackContext, value: Optional[str]) -> None:
    ContextManager.set(context, CMConst.CMC_Proc.SWITCH_SEARCH, value)


# ===== Лимиты скачиваний =====

# Реестр активности скачиваний всех пользователей (для админ-панели), память только
_DOWNLOAD_ACTIVITY_REGISTRY: dict = {}


def _download_clock_keys() -> tuple:
    """Возвращает текущие ключи часа и дня для сброса счётчиков"""
    now = datetime.now()
    return now.strftime("%Y-%m-%dT%H"), now.strftime("%Y-%m-%d")


def get_download_activity(context: CallbackContext) -> dict:
    """Возвращает словарь активности скачиваний пользователя, сбрасывая счётчики при смене часа/дня"""
    data = ContextManager.get(context, CMConst.CMC_Proc.DOWNLOAD_ACTIVITY)
    if not isinstance(data, dict):
        data = {"hour_count": 0, "day_count": 0, "hour_key": None, "day_key": None}
    hour_key, day_key = _download_clock_keys()
    if data.get("hour_key") != hour_key:
        data["hour_count"] = 0
        data["hour_key"] = hour_key
    if data.get("day_key") != day_key:
        data["day_count"] = 0
        data["day_key"] = day_key
    ContextManager.set(context, CMConst.CMC_Proc.DOWNLOAD_ACTIVITY, data)
    return data


def check_download(context: CallbackContext) -> tuple:
    """Проверяет лимиты скачиваний перед скачиванием. Возвращает (allowed, reason).
    Счётчики не увеличивает — инкремент происходит только после успешного скачивания (record_download)."""
    from .constants import MAX_DOWNLOADS_PER_HOUR, MAX_DOWNLOADS_PER_DAY

    activity = get_download_activity(context)
    hour_count = int(activity.get("hour_count") or 0)
    day_count = int(activity.get("day_count") or 0)
    reason = None
    if hour_count >= MAX_DOWNLOADS_PER_HOUR:
        reason = "hour"
    elif day_count >= MAX_DOWNLOADS_PER_DAY:
        reason = "day"

    allowed = reason is None
    return allowed, reason


def record_download(context: CallbackContext) -> None:
    """Увеличивает счётчики скачиваний только после успешного скачивания книги."""
    activity = get_download_activity(context)
    activity["hour_count"] = int(activity.get("hour_count") or 0) + 1
    activity["day_count"] = int(activity.get("day_count") or 0) + 1
    ContextManager.set(context, CMConst.CMC_Proc.DOWNLOAD_ACTIVITY, activity)
    user_id = ContextManager._get_ids_from_context(context)[0]
    if user_id is not None:
        _DOWNLOAD_ACTIVITY_REGISTRY[user_id] = dict(activity)


def get_all_download_activity() -> dict:
    """Возвращает копию реестра активности скачиваний всех пользователей"""
    return {user_id: dict(activity) for user_id, activity in _DOWNLOAD_ACTIVITY_REGISTRY.items()}


# Данные поиска
def get_pages_of_books(context: CallbackContext) -> List[List[Any]]:
    result = ContextManager.get(context, CMConst.CMC_SearchData.PAGES_OF_BOOKS, [])
    return result if isinstance(result, list) else []


def get_pages_of_series(context: CallbackContext) -> List[List[Any]]:
    result = ContextManager.get(context, CMConst.CMC_SearchData.PAGES_OF_SERIES, [])
    return result if isinstance(result, list) else []


def get_pages_of_authors(context: CallbackContext) -> List[List[Any]]:
    result = ContextManager.get(context, CMConst.CMC_SearchData.PAGES_OF_AUTHORS, [])
    return result if isinstance(result, list) else []


def get_found_books_count(context: CallbackContext) -> Optional[int]:
    return ContextManager.get(context, CMConst.CMC_SearchData.FOUND_BOOKS_COUNT)


def get_found_series_count(context: CallbackContext) -> Optional[int]:
    return ContextManager.get(context, CMConst.CMC_SearchData.FOUND_SERIES_COUNT)


def get_found_authors_count(context: CallbackContext) -> Optional[int]:
    return ContextManager.get(context, CMConst.CMC_SearchData.FOUND_AUTHORS_COUNT)


def set_books(context: CallbackContext, pages_of_books: List[List[Any]], count: int) -> None:
    # ContextManager.set(context, CMConst.CMC_SearchData.BOOKS, books)
    ContextManager.set(context, CMConst.CMC_SearchData.PAGES_OF_BOOKS, pages_of_books)
    ContextManager.set(context, CMConst.CMC_SearchData.FOUND_BOOKS_COUNT, count)


def set_series(context: CallbackContext, pages_of_series: List[List[Any]], count: int) -> None:
    # ContextManager.set(context, CMConst.CMC_SearchData.SERIES, series)
    ContextManager.set(context, CMConst.CMC_SearchData.PAGES_OF_SERIES, pages_of_series)
    ContextManager.set(context, CMConst.CMC_SearchData.FOUND_SERIES_COUNT, count)


def set_authors(context: CallbackContext, pages_of_authors: List[List[Any]], count: int) -> None:
    # ContextManager.set(context, CMConst.CMC_SearchData.AUTHORS, authors)
    ContextManager.set(context, CMConst.CMC_SearchData.PAGES_OF_AUTHORS, pages_of_authors)
    ContextManager.set(context, CMConst.CMC_SearchData.FOUND_AUTHORS_COUNT, count)


# Специальные функции для USER_PARAMS
def get_user_params(context: CallbackContext) -> Optional[UserSettingsType]:
    """Получает настройки пользователя (с загрузкой из БД при необходимости)"""
    return ContextManager.get(context, CMConst.CMC_UserParams.USER_PARAMS)


def update_user_params(context, **kwargs: Any) -> None:
    """Обновляет настройки пользователя в БД и контексте"""
    ContextManager.update_user_params_partial(context, **kwargs)
