"""Выгрузка аниме в Excel-таблицу: обложки, ссылки, дозапись без дубликатов."""

from __future__ import annotations

import io
import os
import time
from pathlib import Path

import requests

from animego.models import Anime
from animego.parser import REQUEST_DELAY, TIMEOUT

EXCEL_HEADERS = [
    "№",
    "Обложка",
    "Название",
    "Оригинальное название",
    "Вышедшая серия",
    "Дата выхода серии",
    "Ссылка",
]


def normalize_url(url: str) -> str:
    """Приводит ссылку к единому виду, чтобы сравнивать без ложных различий."""
    return url.strip().rstrip("/")


def existing_urls(path: str | Path) -> set[str]:
    """
    Возвращает нормализованные ссылки (колонка G) из уже существующей таблицы.
    Если файла ещё нет или он пуст — пустое множество.
    """
    path = Path(path)
    if not (path.exists() and path.stat().st_size > 0):
        return set()

    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True)
    try:
        sheet = workbook["Аниме"] if "Аниме" in workbook.sheetnames else workbook.active
        urls: set[str] = set()
        for row in range(2, sheet.max_row + 1):
            value = sheet.cell(row=row, column=7).value
            if value:
                urls.add(normalize_url(str(value)))
        return urls
    finally:
        workbook.close()


def download_thumbnail(session: requests.Session, url: str, max_size: tuple[int, int]):
    """
    Скачивает обложку и уменьшает её до max_size (ширина, высота).
    Возвращает (BytesIO с PNG, (ширина, высота)) или (None, None) при ошибке.
    """
    try:
        from PIL import Image as PILImage
    except ImportError:
        return None, None

    try:
        response = session.get(url, timeout=TIMEOUT)
        response.raise_for_status()
        image = PILImage.open(io.BytesIO(response.content))
        image = image.convert("RGB")
        image.thumbnail(max_size)

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer, image.size
    except Exception:
        # Обложка — не критичная часть: если не скачалась, просто пропустим.
        return None, None


def save_to_excel(session: requests.Session, anime_list: list[Anime], path: str | Path) -> tuple[int, int, bool]:
    """
    Записывает аниме в Excel-таблицу с обложками и ссылками.

    - Если файла ещё нет — создаёт новый со шапкой и стилями.
    - Если файл уже есть — открывает его и ДОПИСЫВАЕТ в конец только те аниме,
      которых в таблице ещё нет. Дубликаты определяются по ссылке (колонка G),
      поэтому повторный запуск не создаёт копий строк.

    Возвращает (сколько добавлено, сколько пропущено как дубликаты, создан ли файл).
    """
    try:
        from openpyxl import Workbook, load_workbook
        from openpyxl.drawing.image import Image as XLImage
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    except ImportError as error:
        raise SystemExit(
            "Для Excel нужны библиотеки openpyxl и pillow. Установите: "
            "python3 -m pip install openpyxl pillow"
        ) from error

    path = Path(path)
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)

    # --- 1. Открываем существующую таблицу или готовим новую
    created = not (path.exists() and path.stat().st_size > 0)
    if created:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Аниме"
    else:
        workbook = load_workbook(path)
        sheet = workbook["Аниме"] if "Аниме" in workbook.sheetnames else workbook.active

    header_fill = PatternFill("solid", fgColor="FF5C57")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # Шапку пишем только если её нет (новый файл или пустой лист).
    has_header = (
        sheet.max_row >= 1
        and all(
            str(sheet.cell(row=1, column=column).value or "").strip() == title
            for column, title in enumerate(EXCEL_HEADERS, start=1)
        )
    )
    if not has_header:
        for column, title in enumerate(EXCEL_HEADERS, start=1):
            cell = sheet.cell(row=1, column=column, value=title)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center
            cell.border = border
        sheet.row_dimensions[1].height = 26

        # Ширина колонок (в символах Excel)
        column_widths = {"A": 5, "B": 15, "C": 40, "D": 32, "E": 15, "F": 18, "G": 52}
        for column, width in column_widths.items():
            sheet.column_dimensions[column].width = width

    # --- 2. Смотрим, что уже есть в таблице: ссылки (колонка G) и последнюю строку
    existing_urls: set[str] = set()
    last_used_row = 1
    links_fixed = False
    for row in range(2, sheet.max_row + 1):
        row_has_data = any(
            sheet.cell(row=row, column=column).value not in (None, "")
            for column in range(1, 8)
        )
        if not row_has_data:
            continue

        last_used_row = row
        url_value = sheet.cell(row=row, column=7).value
        if url_value:
            url = normalize_url(str(url_value))
            existing_urls.add(url)

            # Чиним старые ссылки: раньше они вели на url#player, и некоторые
            # программы (Numbers и т.п.) открывали такой адрес как обычный путь
            # и получали 404. Теперь ссылка ведёт просто на страницу аниме.
            link_cell = sheet.cell(row=row, column=7)
            if link_cell.hyperlink is not None and "#" in (link_cell.hyperlink.target or ""):
                link_cell.hyperlink = url
                links_fixed = True

    # --- 3. Оставляем только те аниме, которых в таблице ещё нет
    new_anime: list[Anime] = []
    skipped = 0
    for anime in anime_list:
        key = normalize_url(anime.url)
        if key in existing_urls:
            skipped += 1
            continue
        existing_urls.add(key)  # защита от дублей и внутри самого списка
        new_anime.append(anime)

    if not new_anime and not created and not links_fixed:
        # Всё уже есть — файл даже не пересохраняем.
        return 0, skipped, created

    # --- 4. Дописываем новые строки в конец таблицы
    cover_size = (95, 135)  # размер обложки в пикселях внутри ячейки
    next_row = last_used_row + 1

    for anime in new_anime:
        episode = anime.released_episode
        if episode is None:
            continue  # без вышедшей серии строку не пишем

        row = next_row

        sheet.cell(row=row, column=1, value=row - 1)
        sheet.cell(row=row, column=2, value="")  # сюда вставим обложку
        sheet.cell(row=row, column=3, value=anime.title)
        sheet.cell(row=row, column=4, value=anime.original_title or "")
        sheet.cell(row=row, column=5, value=episode.number)
        sheet.cell(row=row, column=6, value=episode.date)
        # Формат в нижнем регистре: так дату одинаково верно показывают
        # и Excel, и Numbers, и быстрый просмотр macOS.
        sheet.cell(row=row, column=6).number_format = "dd.mm.yyyy"

        # Ссылка ведёт на страницу аниме (без якорей вроде #player —
        # на них некоторые программы открывают 404).
        link_cell = sheet.cell(row=row, column=7, value=anime.url)
        link_cell.hyperlink = anime.url
        link_cell.font = Font(color="0563C1", underline="single")

        # Обложка
        row_height = 22
        if anime.poster:
            buffer, size = download_thumbnail(session, anime.poster, cover_size)
            if buffer is not None:
                image = XLImage(buffer)
                image.width, image.height = size
                sheet.add_image(image, f"B{row}")
                row_height = max(row_height, size[1] * 0.75 + 6)  # px -> пункты
            else:
                sheet.cell(row=row, column=2, value="нет обложки")
            time.sleep(REQUEST_DELAY)
        else:
            sheet.cell(row=row, column=2, value="нет обложки")

        sheet.row_dimensions[row].height = row_height

        for column in range(1, 8):
            cell = sheet.cell(row=row, column=column)
            cell.border = border
            if column in (1, 2, 5, 6):
                cell.alignment = center
            else:
                cell.alignment = left

        next_row += 1

    # Закрепляем шапку и включаем фильтры по столбцам.
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:G{max(next_row - 1, 2)}"

    workbook.save(path)
    return len(new_anime), skipped, created
