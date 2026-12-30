# AnimeGO → AniLiberty: парсер онгоингов + Telegram-бот

Парсер сайта [animego.me](https://animego.me): находит выходящие аниме (онгоинги)
с озвучкой **AniLiberty**, берёт **только уже вышедшие серии** (без запланированных)
и складывает результат в Excel-таблицу. Сверху — Telegram-бот (aiogram 3),
который умеет по расписанию сам обновлять таблицу и сообщать об этом подписчикам.

## Структура проекта

```
python_animeGO_parser_for_AniLiberty/
├── run_bot.py                  # запуск Telegram-бота
├── parser_animeGO.py           # запуск консольного парсера (тонкая обёртка)
├── requirements.txt            # зависимости
├── .env                        # СЕКРЕТЫ и настройки (в .gitignore, права 600)
├── .env.example                # шаблон настроек без секретов
├── .gitignore
├── deploy/
│   └── animego-bot.service     # пример systemd-сервиса для домашнего сервера
├── anime_aniliberty.xlsx       # общая Excel-таблица (создаётся/дополняется сама)
├── data/                       # данные бота: subscribers.db (в .gitignore)
└── animego/                    # пакет с кодом
    ├── config.py               # настройки из окружения/.env (Settings, load_settings)
    ├── models.py               # модели данных: Anime, ReleasedEpisode, Dubbing, AnimeCard
    ├── parser.py               # запросы к animego.me и разбор HTML (requests + bs4)
    ├── excel.py                # запись/дозапись xlsx, обложки, защита от дубликатов
    ├── updater.py              # «спарсить + обновить таблицу» → UpdateResult
    ├── subscribers.py          # база подписчиков на уведомления (SQLite)
    ├── cli.py                  # консольный интерфейс (argparse)
    └── bot/
        ├── app.py              # сборка Bot/Dispatcher, меню команд, запуск polling
        ├── scheduler.py        # ежедневное обновление по расписанию и рассылка
        ├── keyboards.py        # клавиатуры
        ├── texts.py            # тексты сообщений и форматирование списков
        └── handlers/
            ├── __init__.py     # get_root_router(): подключение всех роутеров
            ├── common.py       # /start, /help, кнопка «Помощь»
            ├── anime.py        # /anime (список), /excel (таблица файлом)
            └── notifications.py # /notifications, /subscribe, /unsubscribe, кнопки
```

Почему не один файл: у проекта несколько ролей (парсер, Excel, бот, планировщик),
разные точки входа и секреты. Разделение по слоям позволяет менять парсер,
не трогая бота, добавлять новые команды отдельными роутерами и тестировать
части независимо.

## Установка

```bash
cd python_animeGO_parser_for_AniLiberty
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chmod 600 .env
```

Затем открой `.env` и впиши токен от [@BotFather](https://t.me/BotFather):

```
BOT_TOKEN=123456789:AA...
DEFAULT_DUBBING=aniliberty
STATUSES=ongoing
DAILY_UPDATE_ENABLED=false
DAILY_UPDATE_TIME=23:30
TIMEZONE=Europe/Moscow
```

`.env` добавлен в `.gitignore` — в репозиторий и архивы он не попадёт.
На сервере можно вместо `.env` передавать переменные окружения
(например, через systemd `EnvironmentFile=` или `Environment=`).

## Запуск

### Telegram-бот

```bash
python run_bot.py
```

Команды бота:

| Команда | Что делает |
|---|---|
| `/start` | приветствие и главное меню |
| `/anime` | список онгоингов с озвучкой (номер вышедшей серии, дата, ссылка) |
| `/excel` | обновляет общую таблицу и присылает её файлом |
| `/notifications` | показывает статус уведомлений и кнопку «Включить/Выключить» |
| `/subscribe` | включить ежедневные уведомления об обновлении таблицы |
| `/unsubscribe` | выключить ежедневные уведомления |
| `/help` | справка |

Кнопки главного меню: «🎬 Онгоинги», «📊 Скачать Excel», «🔔 Уведомления», «ℹ️ Помощь».

### Консольный парсер

```bash
python parser_animeGO.py                          # онгоинги с AniLiberty
python parser_animeGO.py --status ongoing,anons   # + анонсы
python parser_animeGO.py --dubbing aniliberty,anilibria
python parser_animeGO.py --excel my.xlsx --json result.json
```

Важно: на animego.me есть две разные озвучки — **AniLiberty** (`aniliberty`)
и **AniLibria** (`anilibria`). По умолчанию используется AniLiberty.

## Excel-таблица

Колонки: `№`, `Обложка` (картинка), `Название`, `Оригинальное название`,
`Вышедшая серия`, `Дата выхода серии`, `Ссылка` (на страницу аниме).

- файла нет → создаётся новый;
- файл есть → новые аниме **дописываются в конец**, уже существующие
  пропускаются (дубликаты определяются по ссылке в колонке G);
- если новых записей нет, файл не изменяется.

Бот, планировщик и консольный парсер используют одну и ту же таблицу
`anime_<озвучка>.xlsx` в корне проекта.

## Ежедневное обновление и уведомления

Бот умеет раз в день сам парсить онгоинги и дописывать новые аниме в таблицу —
например, в **23:30**, чтобы захватить все изменения за день. Настройки в `.env`:

| Переменная | По умолчанию | Что значит |
|---|---|---|
| `DAILY_UPDATE_ENABLED` | `false` | `true` — включить ежедневное автообновление |
| `DAILY_UPDATE_TIME` | `23:30` | во сколько обновлять (формат `ЧЧ:ММ`) |
| `TIMEZONE` | `Europe/Moscow` | часовой пояс расписания (`Asia/Yekaterinburg` и т.п.) |

Автообновление **выключено по умолчанию**: на домашнем сервере впиши
`DAILY_UPDATE_ENABLED=true` (и при необходимости поправь время и пояс).
Планировщик работает, пока запущен бот (`python run_bot.py` / systemd-сервис),
и не мешает командам: парсинг идёт в отдельном потоке.

**Уведомления подписчиков** — отдельная настройка каждого пользователя:

- по умолчанию уведомления **выключены**, бот никому ничего не навязывает;
- включить: `/subscribe` или кнопка «🔔 Уведомления» → «🔔 Включить уведомления»;
- выключить: `/unsubscribe` или кнопка «🔕 Выключить уведомления»;
- после каждого ежедневного обновления подписчикам приходит сообщение:
  «Таблица обновлена: добавлено новых — N, всего в таблице — M» и список новых
  аниме со ссылками и вышедшими сериями; если новых нет — «Новых аниме нет,
  в таблице по-прежнему M шт.»;
- если пользователь заблокировал бота, его подписка автоматически удаляется;
- подписчики хранятся в `data/subscribers.db` (SQLite, стандартная библиотека)
  и в git не попадают (`data/` в `.gitignore`).

Если `DAILY_UPDATE_ENABLED=false`, подписаться всё равно можно — бот покажет
предупреждение, что автообновление по расписанию выключено на сервере.

## Домашний сервер (systemd)

```bash
sudo mkdir -p /opt/animego_bot
sudo cp -r . /opt/animego_bot          # кроме .venv и data/
cd /opt/animego_bot
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo chown -R animego:animego /opt/animego_bot
sudo chmod 600 /opt/animego_bot/.env
sudo cp deploy/animego-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now animego-bot
journalctl -u animego-bot -f            # смотреть логи
```

На сервере в `.env` не забудь `DAILY_UPDATE_ENABLED=true`. Папка `data/`
с базой подписчиков создастся сама при первом запуске; при обновлении кода
с GitHub её не удаляй, иначе подписки потеряются.

## Как расширять бота

1. **Новая команда/раздел** — создай файл в `animego/bot/handlers/`
   (например, `admin.py`) с `router = Router(...)` и обработчиками,
   затем подключи его в `handlers/__init__.py` в `get_root_router()`.
2. **Тексты и форматирование** — в `animego/bot/texts.py`.
3. **Кнопки** — в `animego/bot/keyboards.py`.
4. **Настройки** — добавляй поля в `Settings` и читай env в `config.py`.
5. **Общая логика** (получить список, обновить таблицу, подписки) — в модулях
   `animego/` (`updater.py`, `subscribers.py`), чтобы её могли использовать
   и бот, и консоль, и планировщик.
6. **Долгие операции** выполняй через `asyncio.to_thread(...)`, чтобы не
   блокировать event loop бота (см. `handlers/anime.py`, `bot/scheduler.py`).
