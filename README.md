# Маркетплейс цветов

PostgreSQL 16 и FastAPI. Покупатель заказывает готовый букет магазина или задаёт состав вручную. При оформлении сервер сохраняет цену и состав позиции, резервирует доступные партии по ближайшему сроку годности (FEFO) и проводит складскую операцию в одной транзакции.

## Запуск

В каталоге проекта скопируйте `.env.example` в `.env`, задайте два разных пароля в `POSTGRES_PASSWORD` и `APP_DB_PASSWORD`, затем выполните команды.

```sh
docker compose up -d --build
docker compose ps
```

Swagger доступен по адресу http://localhost:8000/docs. Порты можно задать через `APP_PORT` и `DB_PORT`. Начальные SQL-скрипты выполняются при создании тома. Для проверки с чистого состояния используйте отдельное имя проекта Compose и свободные порты. Для существующего тома применяйте миграции отдельно.

## Команды для проверки

Сначала запустите тесты на чистом начальном наборе. Проверка конкурентных заказов создаёт отдельный тестовый магазин. Прикладные проверки используют роль API. Два теста ограничений выполняют прямую запись в защищённые таблицы через отдельную фикстуру владельца БД в тестовом контейнере.

```sh
docker compose --profile test run --rm --build tests
docker compose exec app python scripts/load_supply.py --file data/supply_sample.csv
docker compose exec -T db psql -U postgres -d flower_marketplace -v ON_ERROR_STOP=1 -f /queries/queries.sql
docker compose exec -T db psql -U postgres -d flower_marketplace -v ON_ERROR_STOP=1 -f /queries/reports.sql
docker compose exec -T db psql -U postgres -d flower_marketplace -v ON_ERROR_STOP=1 < db/migrations/001_migration.sql
```

Для замеров поднимите отдельный Compose-проект с собственным томом. Профиль perf наполняет его от имени владельца БД и формирует исторические поставки и проводки для сгенерированных продаж. В одном терминале выполните команды ниже.

```sh
export COMPOSE_PROJECT_NAME=flowers_perf DB_PORT=0 APP_PORT=0
docker compose up -d --build
docker compose --profile perf run --rm --build benchmark
docker compose exec -T db psql -U postgres -d flower_marketplace -v ON_ERROR_STOP=1 < db/explain/explain.sql
```

## Два покупателя и одна партия

Сценарий создаёт новый магазин, партию из 10 цветов и два заказа на 8 и 5 штук. Запомните оба выведенных ID. Запустите первую команду обработки в одном терминале, вторую в другом, пока первая транзакция удерживает блокировку. Подставьте фактические ID вместо A и B.

```sh
docker compose exec -T db psql -U postgres -d flower_marketplace < db/concurrency/anomaly_demo.sql
docker compose exec -T db psql -U flower_app_user -d flower_marketplace -v order_id=A -v hold_seconds=10 < db/concurrency/anomaly_demo.sql
docker compose exec -T db psql -U flower_app_user -d flower_marketplace -v order_id=B -v hold_seconds=0 < db/concurrency/anomaly_demo.sql
```

Если оба покупателя прочитают остаток 10 и запишут посчитанные отдельно значения 2 и 5, последняя запись затрёт первую. В рабочей процедуре обе сессии блокируют строку своего магазина через FOR NO KEY UPDATE, а выбранные партии — через FOR UPDATE. Вторая сессия ждёт освобождения магазина, затем читает остаток 2 и ошибку о нехватке трёх цветов. Проверьте остаток в stock_batches и статусы заказов. Первый заказ перейдёт в assembling, второй сохранит статус new.
