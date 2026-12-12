#!/usr/bin/env python3

import os
import sys
import csv
import argparse
from typing import List, Dict, Tuple

def get_db_connection():
    try:
        import psycopg2
        import psycopg2.extras
    except ImportError:
        print("[!] Ошибка: Для работы скрипта требуется psycopg2-binary (pip install psycopg2-binary)")
        sys.exit(1)

    host = os.getenv("POSTGRES_HOST", "localhost")
    port = int(os.getenv("POSTGRES_PORT", "5432"))
    dbname = os.getenv("POSTGRES_DB", "flower_marketplace")
    user = os.getenv("POSTGRES_USER", "flower_app_user")
    password = os.environ["POSTGRES_PASSWORD"]

    try:
        conn = psycopg2.connect(
            host=host, port=port, dbname=dbname, user=user, password=password
        )
        return conn
    except Exception as e:
        print(f"[!] Не удалось подключиться к базе данных {dbname} на {host}:{port}: {e}")
        sys.exit(1)

def validate_and_load_supply(csv_path: str):
    if not os.path.exists(csv_path):
        print(f"[!] Файл {csv_path} не найден")
        sys.exit(1)

    print(f"[*] Начало пакетной загрузки из: {csv_path}")
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT shop_id, name FROM shops")
    shops = {row[0]: row[1] for row in cur.fetchall()}

    cur.execute("SELECT item_id, name FROM items")
    items = {row[1]: row[0] for row in cur.fetchall()}

    valid_rows: List[Dict] = []
    errors: List[Tuple[int, str, str]] = []

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for line_num, row in enumerate(reader, start=2):
            raw_shop_id = (row.get("shop_id") or "").strip()
            item_name = (row.get("item_name") or "").strip()
            raw_qty = (row.get("quantity") or "").strip()
            comment = (row.get("comment") or "").strip()

            try:
                shop_id = int(raw_shop_id)
                if shop_id not in shops:
                    errors.append((line_num, f"Магазин с id {shop_id} не существует", str(row)))
                    continue
            except ValueError:
                errors.append((line_num, f"Некорректный shop_id: '{raw_shop_id}'", str(row)))
                continue

            if item_name not in items:
                errors.append((line_num, f"Номенклатура '{item_name}' не найдена в таблице items", str(row)))
                continue
            item_id = items[item_name]

            try:
                qty = int(raw_qty)
                if not 1 <= qty <= 2147483647:
                    errors.append((line_num, f"Количество должно быть в пределах 1..2147483647, получено {qty}", str(row)))
                    continue
            except ValueError:
                errors.append((line_num, f"Некорректное число количества: '{raw_qty}'", str(row)))
                continue

            valid_rows.append({
                "shop_id": shop_id,
                "item_id": item_id,
                "quantity": qty,
                "comment": comment
            })

    print(f"[*] Строк прочитано: {len(valid_rows) + len(errors)}")
    print(f"[+] Прошли валидацию: {len(valid_rows)}")
    print(f"[-] Ошибочных строк: {len(errors)}")

    if errors:
        print("\n--- Список обнаруженных ошибок валидации ---")
        for line, err, data in errors:
            print(f"  Строка {line}: {err} | Данные: {data}")
        print("-------------------------------------------\n")

    if valid_rows:
        try:
            print("[*] Выполнение хранимой процедуры receive_supply для валидных строк...")
            for item in valid_rows:
                cur.execute(
                    "CALL receive_supply(%s, %s, %s, %s)",
                    (item["shop_id"], item["item_id"], item["quantity"], item["comment"])
                )
            conn.commit()
            print(f"[✓] Успешно загружено {len(valid_rows)} партий в базу данных!")
        except Exception as e:
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()
    else:
        cur.close()
        conn.close()
        print("[!] Нет валидных строк для вставки.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Пакетная загрузка поставок из CSV")
    parser.add_argument("--file", default="data/supply_sample.csv", help="Путь к CSV файлу")
    args = parser.parse_args()

    validate_and_load_supply(args.file)
