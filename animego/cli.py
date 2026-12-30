"""Консольный парсер: ищет онгоинги с нужной озвучкой и пишет их в Excel."""

from __future__ import annotations

import argparse
import json
import logging

from animego import excel, parser
from animego.config import BASE_DIR


def print_results(anime_list: list, dubbings: tuple[str, ...]) -> None:
    """Печатает результат в читаемом виде."""
    dubbing_names = ", ".join(dubbings)
    if not anime_list:
        print(f"\nАниме с озвучкой «{dubbing_names}» не найдено.")
        return

    print(f"\nНайдено аниме с озвучкой «{dubbing_names}»: {len(anime_list)}\n")
    for number, anime in enumerate(anime_list, start=1):
        title = anime.title
        if anime.original_title:
            title += f" / {anime.original_title}"

        print(f"{number:>2}. {title}")
        print(f"    Ссылка:  {anime.url}")
        print(f"    Статус:  {anime.status}")

        if anime.episodes_total is not None:
            aired = anime.episodes_aired if anime.episodes_aired is not None else "?"
            print(f"    Эпизоды: {aired} из {anime.episodes_total}")

        episode = anime.released_episode
        if episode is not None:
            line = f"{episode.number} серия — {episode.date_text}"
            if episode.title and episode.title != "---":
                line += f" ({episode.title})"
            print(f"    Вышедшая серия: {line}")

        if anime.rating is not None:
            print(f"    Рейтинг: {anime.rating} ({anime.rating_count} оценок)")

        print(f"    Озвучки: {', '.join(d.name for d in anime.dubbings)}")
        print()


def main() -> None:
    argument_parser = argparse.ArgumentParser(
        description="Ищет аниме на animego.me с нужной озвучкой (по умолчанию — онгоинги с AniLiberty) "
                    "и сохраняет результат в Excel."
    )
    argument_parser.add_argument(
        "--dubbing", default="aniliberty",
        help="слаг(и) озвучки из URL /anime/dubbing/<слаг> через запятую "
             "(по умолчанию: aniliberty; AniLibria — это anilibria)",
    )
    argument_parser.add_argument(
        "--status", default="ongoing",
        help="статусы через запятую: ongoing, anons, released (по умолчанию: ongoing)",
    )
    argument_parser.add_argument(
        "--excel", dest="excel_path", default=None,
        help="куда сохранить Excel (по умолчанию: anime_<озвучка>.xlsx рядом с кодом); "
             "если файл уже есть — новые аниме дописываются в него",
    )
    argument_parser.add_argument(
        "--no-excel", action="store_true",
        help="не создавать и не трогать Excel-файл",
    )
    argument_parser.add_argument(
        "--json", dest="json_path", default=None,
        help="дополнительно сохранить результат в JSON-файл",
    )
    args = argument_parser.parse_args()

    # Прогресс парсера пишется через logging — показываем его в консоли.
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    dubbings = tuple(s.strip() for s in args.dubbing.split(",") if s.strip())
    statuses = tuple(s.strip() for s in args.status.split(",") if s.strip())

    session = parser.make_session()
    anime_list = parser.find_anime(session, dubbings=dubbings, statuses=statuses)
    print_results(anime_list, dubbings)

    if not args.no_excel:
        excel_path = args.excel_path or str(BASE_DIR / f"anime_{'_'.join(dubbings)}.xlsx")
        added, skipped, created = excel.save_to_excel(session, anime_list, excel_path)
        if created:
            print(f"Excel создан: {excel_path} (записей: {added})")
        elif added:
            print(f"Excel дополнен: {excel_path} (добавлено: {added}, уже было в таблице: {skipped})")
        else:
            print(f"Excel: {excel_path} — новых записей нет (все {skipped} уже в таблице)")

    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as file:
            json.dump([anime.to_dict() for anime in anime_list], file, ensure_ascii=False, indent=2)
        print(f"JSON сохранён: {args.json_path} ({len(anime_list)} шт.)")
