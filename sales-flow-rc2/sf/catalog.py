"""Source catalogue shown in the UI. Only entries with status 'available' are real.
Everything else is deliberately marked as not connected: nobody has verified an
official API/RSS/webhook for these services yet (see docs/SOURCES_RESEARCH.md)."""

CATALOG = [
    {"id": "tg_channels", "name": "Telegram-каналы и группы", "status": "available",
     "note": "Вставьте ссылку на канал или группу — приложение подпишется и начнёт читать."},
    {"id": "shikari", "name": "Shikari", "status": "research",
     "note": "Нет оплаченной подписки, способ подключения не проверен."},
    {"id": "tghunter", "name": "TG Hunter", "status": "research", "note": "Способ подключения не проверен."},
    {"id": "lidopad", "name": "Лидопад", "status": "research", "note": "Способ подключения не проверен."},
    {"id": "clientscan", "name": "КлиентСкан", "status": "research", "note": "Способ подключения не проверен."},
    {"id": "parsum", "name": "Parsum", "status": "research", "note": "Способ подключения не проверен."},
    {"id": "orunt", "name": "Orunt", "status": "research", "note": "Способ подключения не проверен."},
]
