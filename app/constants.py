import os

# Пути к базам данных и файлам
PREFIX_FILE_PATH = "./data"
PREFIX_TMP_PATH = "./tmp"  # путь для временных файлов и резервных копий
FLIBUSTA_LOG_PATH = './logs'

#FLIBUSTA_DB_BOOKS_PATH = f"{PREFIX_FILE_PATH}/Flibusta_FB2_local.hlc2"
FLIBUSTA_DB_SETTINGS_PATH = f"{PREFIX_FILE_PATH}/FlibustaSettings.sqlite"
FLIBUSTA_DB_LOGS_PATH = f"{PREFIX_FILE_PATH}/FlibustaLogs.sqlite"
FLIBUSTA_DB_PUBLISHED_PATH = f"{PREFIX_FILE_PATH}/FlibustaPublished.sqlite"

# пути для резервных копий
BACKUP_TMP_PATH = PREFIX_TMP_PATH
BACKUP_DB_FILES = [
    FLIBUSTA_DB_SETTINGS_PATH,
    FLIBUSTA_DB_LOGS_PATH
]
BACKUP_LOG_PATTERN = f"{FLIBUSTA_LOG_PATH}/*log*"

# Лимиты скачиваний для одного пользователя (в памяти, сбрасываются каждый час/день)
MAX_DOWNLOADS_PER_HOUR = 20
MAX_DOWNLOADS_PER_DAY = 100

# Максимальное количество книг для поиска
MAX_BOOKS_SEARCH = 1000
# Максимальное количество авторов для поиска
MAX_AUTHORS_SEARCH = 100
# Максимальное количество серий для поиска
MAX_SERIES_SEARCH = 100

#WEB
FLIBUSTA_BASE_URL = "https://www.flibusta.is"

# Telegraph (telegra.ph) reading settings
TELEGRAPH_API_BASE = "https://api.telegra.ph"
# Максимальный размер "лёгкой" FB2-книги для чтения (в байтах)
TELEGRAPH_MAX_BOOK_SIZE = int(os.getenv("TELEGRAPH_MAX_BOOK_SIZE", 1048576))
# Максимальный размер JSON-контента одной страницы Telegraph (в байтах)
TELEGRAPH_PAGE_CONTENT_LIMIT = int(os.getenv("TELEGRAPH_PAGE_CONTENT_LIMIT", 65536))
# Имя автора, под которым публикуются страницы
TELEGRAPH_AUTHOR_NAME = os.getenv("TELEGRAPH_AUTHOR_NAME", "Holy")

# Tor/Onion settings
FLIBUSTA_ONION_URL = os.getenv("FLIBUSTA_ONION_URL", "http://flibustaongezhld6dibs2dps6vm4nvqg2kp7vgowbu76tzopgnhazqd.onion")
FLIBUSTA_TOR_PROXY = os.getenv("FLIBUSTA_TOR_PROXY", "socks5://127.0.0.1:9050")

BOOK_FORMAT_FB2 = 'fb2'
BOOK_FORMAT_MOBI = 'mobi'
BOOK_FORMAT_EPUB = 'epub'
DEFAULT_BOOK_FORMAT = BOOK_FORMAT_FB2  # По умолчанию формат не установлен

# Интервалы мониторинга загрузки и очистки ресурсов
# MONITORING_INTERVAL=1800 # каждые полчаса мониторим потребление памяти
CLEANUP_INTERVAL=3600 # каждый час, 3600сек, очищаем старые сохранённые контексты поисков, кэш БД и соединения

# Константы для типов настроек
SETTING_MAX_BOOKS = 'max_books'
SETTING_LANG_SEARCH = 'lang_search'
# SETTING_SORT_ORDER = 'sort_order'
SETTING_SIZE_LIMIT = 'size_limit'
SETTING_BOOK_FORMAT = 'book_format'
SETTING_SEARCH_TYPE = 'search_type'
# Константа для типа настройки рейтинга
SETTING_RATING_FILTER = 'rating_filter'
SETTING_SEARCH_AREA = 'search_area' #'aux_search'
SETTING_SEARCH_AREA_B = 'b' # Поиск по основной информации
SETTING_SEARCH_AREA_BA = 'ba' # Поиск по аннотации книг
SETTING_SEARCH_AREA_AA = 'aa' # Поиск по аннотации авторов
SETTING_LOCALE = 'locale'  # User interface language
SETTING_GENRE_FILTER = 'genre_filter'  # Genre-based filtering for book searches
SETTING_YEAR_FILTER = 'year_filter'  # Year-based filtering for book searches

# Граница "древних" книг: книги с Year < этого значения попадают в корзину ancient
ANCIENT_YEARS_THRESHOLD = 1850

# SETTING_SORT_ORDER_ASC = 'asc'
# SETTING_SORT_ORDER_DESC = 'desc'

# Словарь соответствия setting_type -> заголовок
SETTING_TITLES = {
    SETTING_MAX_BOOKS: 'settings.menu.max_books',
    SETTING_LANG_SEARCH: 'settings.menu.lang_search',
    SETTING_SIZE_LIMIT: 'settings.menu.size_limit',
    SETTING_RATING_FILTER: 'settings.menu.rating_filter',
    SETTING_GENRE_FILTER: 'settings.menu.genre_filter',
    SETTING_YEAR_FILTER: 'settings.menu.year_filter',
    SETTING_BOOK_FORMAT: 'settings.menu.book_format',
    SETTING_SEARCH_TYPE: 'settings.menu.search_type',
    SETTING_SEARCH_AREA: 'settings.menu.search_area',
    SETTING_LOCALE: 'settings.menu.locale'
}

SEARCH_TYPE_BOOKS = 'books'
SEARCH_TYPE_SERIES = 'series'
SEARCH_TYPE_AUTHORS = 'authors'

# Рейтинги книг с эмодзи
BOOK_RATINGS = {
    "0": ("⚪️", "common.ratings.0"),
    "1": ("🔴", "common.ratings.1"),
    "2": ("🟠", "common.ratings.2"),
    "3": ("🟡", "common.ratings.3"),
    "4": ("🟢", "common.ratings.4"),
    "5": ("🔵", "common.ratings.5")
}

UI_SEPARATOR = "__NEWLINE__"

# Size filter ranges: (size_id, lower_bytes, upper_bytes, label_key)
# Ranges are half-open [lower, upper), except the last which is [lower, ∞).
BOOK_SIZE_RANGES = (
    ('size_0_94k', 0, 94_413, 'common.size_limits.size_0_94k'),
    ('size_94_320k', 94_413, 321_677, 'common.size_limits.size_94_320k'),
    ('size_320_550k', 321_677, 554_501, 'common.size_limits.size_320_550k'),
    ('size_550_770k', 554_501, 771_786, 'common.size_limits.size_550_770k'),
    ('size_770_990k', 771_786, 993_081, 'common.size_limits.size_770_990k'),
    ('size_990_1300k', 993_081, 1_295_216, 'common.size_limits.size_990_1300k'),
    ('size_1300_1700k', 1_295_216, 1_792_410, 'common.size_limits.size_1300_1700k'),
    ('size_1700_2700k', 1_792_410, 2_799_511, 'common.size_limits.size_1700_2700k'),
    ('size_2700_5800k', 2_799_511, 5_868_471, 'common.size_limits.size_2700_5800k'),
    ('size_5800_plus', 5_868_471, None, 'common.size_limits.size_5800_plus'),
)
BOOK_SIZE_RANGE_MAP = {size_id: (lower, upper) for size_id, lower, upper, _label in BOOK_SIZE_RANGES}
BOOK_SIZE_RANGE_ORDER = {size_id: index for index, (size_id, _l, _u, _label) in enumerate(BOOK_SIZE_RANGES)}
LEGACY_SIZE_FILTERS = {"less800", "more800"}

# Словарь опций для настроек
SETTING_OPTIONS = {
    SETTING_MAX_BOOKS: [
        (20, '20'),
        (40, '40')
    ],
    SETTING_SIZE_LIMIT: [
        (size_id, label_key) for size_id, _lower, _upper, label_key in BOOK_SIZE_RANGES
    ],
    SETTING_BOOK_FORMAT: [
        (BOOK_FORMAT_FB2, 'common.formats.fb2'),
        (BOOK_FORMAT_MOBI, 'common.formats.mobi'),
        (BOOK_FORMAT_EPUB, 'common.formats.epub')
    ],
    SETTING_SEARCH_TYPE: [
        (SEARCH_TYPE_BOOKS, 'common.search_types.books'),
        (SEARCH_TYPE_SERIES, 'common.search_types.series'),
        UI_SEPARATOR,
        (SEARCH_TYPE_AUTHORS, 'common.search_types.authors')
    ],
    SETTING_RATING_FILTER: [
        (key, f"{value[1]}") for key, value in BOOK_RATINGS.items()
    ],
    SETTING_SEARCH_AREA: [
        (SETTING_SEARCH_AREA_B, 'common.search_areas.b'),
        UI_SEPARATOR,
        (SETTING_SEARCH_AREA_BA, 'common.search_areas.ba'),
        UI_SEPARATOR,
        (SETTING_SEARCH_AREA_AA, 'common.search_areas.aa')
    ],
    SETTING_LOCALE: [
        ('ru', 'common.locale_select.ru'),
        ('en', 'common.locale_select.en')
    ]
}

SHOW_POPULAR_ALL_TIME = 'show_pop_999'
SHOW_POPULAR_30_DAYS = 'show_pop_30'
SHOW_POPULAR_7_DAYS = 'show_pop_7'
SHOW_NOVELTY = 'show_pop_0'

# ============================================================
# POPULARITY WEIGHTS CONFIGURATION
# ============================================================
# Weights for calculating book popularity score
# Formula: (rate_count * W_RATE) + (recs_count * W_RECS) + (reviews_count * W_REVIEWS)
# These weights can be adjusted to change the relative importance of each source

POPULARITY_WEIGHT_RATE = 1.0   # Weight for ratings count (cb_librate)
POPULARITY_WEIGHT_RECS = 1.5   # Weight for recommendations count (cb_librecs)
POPULARITY_WEIGHT_REVIEWS = 2.0  # Weight for reviews count (cb_libreviews)

HEADING_POP = {
    SHOW_POPULAR_ALL_TIME: 'popular.headings.all_time',
    SHOW_POPULAR_30_DAYS: 'popular.headings.days_30',
    SHOW_POPULAR_7_DAYS: 'popular.headings.days_7',
    SHOW_NOVELTY: 'popular.headings.novelty'
}

# # Путь к файлу с новостями (теперь Python файл)
# BOT_NEWS_FILE_PATH = "./data/bot_news.py"

