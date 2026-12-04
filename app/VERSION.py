"""
Версия проекта
"""

__version__ = "1.12.0"
__version_info__ = (1, 12, 0)

# История версий:
# 1.12.0 (2026-12-04) - Feat: чтение лёгких FB2-книг на telegra.ph (кнопка «Читать», /pub, публикация сносок и навигацией), удаление публикации для админов (IsAdmin), FLOOD_WAIT-ретраи
# 1.11.0 (2026-11-22) - Feat: фильтр размера заменён на 10 диапазонов с множественным выбором (вместо <800K/>800K), устаревшие значения сбрасываются при старте
# 1.10.3 (2026-11-20) - Feat: отображение формата книги в карточке, кнопка «Книги серии» на карточке, умный возврат к сериям при поиске из карточки, загрузка через tmpfiles только для книг до 99 МБ
# 1.10.2 (2026-11-18) - Fix: увеличены таймауты Flibusta, увеличен read_timeout Telegram (60→300с) для снижения TimedOut при отправке книг, отключено IPv6 в контейнерах
# 1.10.1 (2026-11-18) - Fix: tor connection mode refactor, big-book delivery via tmpfiles/buzzheavier fallback, link expiry 1h
# 1.10.0 (2026-11-08) - Feat: Tor/I2P connection support with priority-based fallback
# 1.9.5 (2026-11-05) - Hotfix: download timeout increased, proxy support for DB backup, cleanup interval restored
# 1.9.4 (2026-10-27) - Hotfix: add download connection via proxy
# 1.9.3 (2026-10-16) - Fix: genre filtering moved into subquery in get_base_joins across all search variants
# 1.9.2 (2026-10-15) - Docs: update about section filter list with years of publication (ru/en)
# 1.9.1 (2026-10-15) - Hotfix: fix searching author's books
# 1.9.0 (2026-10-13) - Feat: filter by years of publication, fix genre filtering
# 1.8.0 (2026-09-12) - Feat: block users on broadcast delivery failure
# 1.7.6 (2026-07-06) - Fix: correct genre filtering
# 1.7.4 (2026-07-03) - Fix: remove null genre from output and filtering
# 1.7.3 (2026-07-01) - Fix: fix TypeError in get_parent_genres_count
# 1.7.2 (2026-06-30) - Maintenance release
# 1.7.1 (2026-06-29) - Imp: improve caching of genres
# 1.7.0 (2026-06-11) - Feat: add genre filtering in search, author and series views
# 1.6.0 (2026-06-03) - Docs: update README and spec with recent improvements
# 1.5.1 (2026-06-02) - Feat: log date of user received broadcast message
# 1.5.0 (2026-06-02) - Feat: display person_type (author/translator) in UI, fix author/translator info view from book info
# 1.4.0 (2026-05-31) - Feat: add translator search, DB update scripts config, reduce resource consumption
# 1.3.3 (2026-05-25) - Fix: add book_title to BOOK_INFO_VIEW log event for admin panel display
# 1.3.2 (2026-05-24) - Fix: use real book title from Content-Disposition header in download logging
# 1.3.1 (2026-05-24) - Fix: correct search query logging in structured_logger
# 1.3.0 (2026-05-21) - Feat: admin broadcast feature with test mode and structured logging
# 1.2.0 (2026-05-05) - Feat: add i18n support for ru/en locales
# 1.1.11 (2026-04-28) - Fix: correct the queries for searching novelties and popular books
# 1.1.10 (2026-04-10) - Fix: remove error nested query limitations for pop/nov book search
# 1.1.9 (2026-03-19) - Feat: show current bot version in admin panel
# 1.1.8 (2026-03-09) - Fix: resolve log_payment error
# 1.1.7 (2026-03-05) - Fix: correct number of authors calculation
# 1.1.6 (2026-02-15) - Hotfix: remove cache repopulation
# 1.1.5 (2026-02-15) - Hotfix cleanup interval to 3600 secs
# 1.1.4 (2026-02-07) - Invalidate cache if DB updated and hotfix cleanup inactive sessions
# 1.1.0 (2025-12-14) - Migration to cb_ tables for safe updates
# 1.0.0 (2025-01-15) - Initial production version