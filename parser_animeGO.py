#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Консольный запуск парсера animego.me.

Сам код теперь живёт в пакете animego/:
    animego/parser.py  — запросы к сайту и разбор HTML (requests + BeautifulSoup)
    animego/excel.py   — запись и дозапись Excel-таблицы с обложками
    animego/models.py  — модели данных (Anime, ReleasedEpisode, Dubbing)
    animego/cli.py     — этот консольный интерфейс
    animego/bot/       — Telegram-бот

Примеры:
    python parser_animeGO.py
    python parser_animeGO.py --dubbing aniliberty,anilibria --status ongoing,anons
    python parser_animeGO.py --excel my.xlsx --json result.json
"""

from animego.cli import main

if __name__ == "__main__":
    main()
