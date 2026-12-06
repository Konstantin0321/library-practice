import json
import os
import sqlite3
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from library.models import AvailableTable, Book, BookCopy, BookSelection

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "results.sqlite3"

# Вариант 13232 (student_21, Бровко Константин):
# 1. Фильтрация (1): книги Пушкина (ID и названия).
# 2. Сортировка (3): 5 книг от А до Я (при равенстве — по ID по возрастанию).
# 3. Связь таблиц (2): ID, название и доступные экземпляры книг жанра «повесть» (включая 0).
# 4. Подсчёт (3): количество книг в наличии (available_copies > 0).
# 5. Подборка (2): минимум 3 разные прочитанные книги в book_selection.
SELECTED_BOOK_IDS = [1, 6, 8]


def save_results_to_sqlite(db_path: Path, results: dict[int, object]) -> None:
    """Создаёт results.sqlite3 и сохраняет (или обновляет) пять результатов."""
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS results (
                    task_no INTEGER PRIMARY KEY,
                    result_json TEXT NOT NULL
                )
                """
            )
            for task_no, value in sorted(results.items()):
                payload = json.dumps(value, ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO results (task_no, result_json)
                    VALUES (?, ?)
                    ON CONFLICT(task_no) DO UPDATE SET
                        result_json = excluded.result_json
                    """,
                    (task_no, payload),
                )
    finally:
        conn.close()


def read_results_from_sqlite(db_path: Path) -> list[tuple[int, object]]:
    """Открывает results.sqlite3 заново и считывает сохранённые результаты."""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(
            "SELECT task_no, result_json FROM results ORDER BY task_no ASC"
        )
        return [(task_no, json.loads(result_json)) for task_no, result_json in cursor.fetchall()]
    finally:
        conn.close()


def main():
    print("Книг в общем каталоге:", Book.objects.count())

    # Знакомство со структурой: доступные пользовательские таблицы.
    tables = list(
        AvailableTable.objects.exclude(
            table_schema__in=["pg_catalog", "information_schema"]
        )
        .order_by("table_schema", "table_name")
        .values_list("table_schema", "table_name")
    )
    print("Доступные таблицы:", [f"{schema}.{name}" for schema, name in tables])

    # Задание 1, пункт 1 (код 1): книги, у которых author равен «Пушкин» (ID и названия).
    task1_result = list(
        Book.objects.filter(author="Пушкин")
        .order_by("id")
        .values("id", "title")
    )
    print("\nПункт 1 — Книги Пушкина:")
    for item in task1_result:
        print(f"  {item['id']}: {item['title']}")

    # Задание 1, пункт 2 (код 3): пять книг от А до Я (при равенстве — по ID по возрастанию).
    task2_result = list(
        Book.objects.order_by("title", "id")
        .values("id", "title", "author", "genre", "publication_year")[:5]
    )
    print("\nПункт 2 — Пять книг от А до Я:")
    for item in task2_result:
        print(
            f"  {item['id']}: {item['title']} "
            f"({item['author']}, {item['genre']}, {item['publication_year']})"
        )

    # Задание 1, пункт 3 (код 2): ID, название и доступные экземпляры книг жанра «повесть» (включая 0).
    task3_books = (
        Book.objects.select_related("bookcopy")
        .filter(genre="повесть")
        .order_by("id")
    )
    task3_result = []
    for book in task3_books:
        try:
            available_copies = book.bookcopy.available_copies
        except BookCopy.DoesNotExist:
            available_copies = 0
        task3_result.append(
            {
                "id": book.id,
                "title": book.title,
                "available_copies": available_copies,
            }
        )
    print("\nПункт 3 — Наличие повестей:")
    for item in task3_result:
        print(
            f"  {item['id']}: {item['title']} — доступно: {item['available_copies']}"
        )

    # Задание 1, пункт 4 (код 3): количество книг в наличии (available_copies > 0).
    task4_result = Book.objects.filter(bookcopy__available_copies__gt=0).count()
    print(f"\nПункт 4 — Книг в наличии (available_copies > 0): {task4_result}")

    # Задание 1, пункт 5 (код 2): добавление прочитанных книг в личную book_selection.
    for book_id in SELECTED_BOOK_IDS:
        BookSelection.objects.get_or_create(book_id=book_id)
    task5_result = list(
        BookSelection.objects.order_by("book_id").values_list("book_id", flat=True)
    )
    print(f"\nПункт 5 — ID книг в личной book_selection: {task5_result}")

    # Задание 3. Сохраните пять полученных результатов в results.sqlite3.
    all_results = {
        1: task1_result,
        2: task2_result,
        3: task3_result,
        4: task4_result,
        5: task5_result,
    }
    save_results_to_sqlite(SQLITE_PATH, all_results)

    # Повторное открытие results.sqlite3 и вывод сохранённых данных.
    saved_rows = read_results_from_sqlite(SQLITE_PATH)
    print(f"\nДанные, прочитанные из {SQLITE_PATH.name}:")
    for task_no, data in saved_rows:
        print(f"  task_no={task_no}: {json.dumps(data, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
