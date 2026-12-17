# Маркетплейс цветов

PostgreSQL 16 и FastAPI. Покупатель заказывает готовый букет магазина или задаёт состав вручную. При оформлении сервер сохраняет цену и состав позиции, резервирует доступные партии по ближайшему сроку годности (FEFO) и проводит складскую операцию в одной транзакции.

## Запуск

В каталоге проекта скопируйте `.env.example` в `.env`, задайте два разных пароля в `POSTGRES_PASSWORD` и `APP_DB_PASSWORD`, затем выполните команды.

```sh
docker compose up -d --build
docker compose ps
```

Swagger доступен по адресу http://localhost:8000/docs. Порты можно задать через `APP_PORT` и `DB_PORT`. Начальные SQL-скрипты выполняются при создании тома. Для проверки с чистого состояния используйте отдельное имя проекта Compose и свободные порты. Для существующего тома применяйте миграции отдельно.

## Повторное оформление заказа

Для нового заказа клиент один раз генерирует UUID (например, командой `uuidgen`) и передаёт его в заголовке `Idempotency-Key` вместе с `POST /orders/`. В Swagger поле заголовка появляется после **Try it out**. При сетевой ошибке повторите тот же JSON с тем же UUID, включая исходное время доставки. Для отдельной покупки с такой же корзиной сгенерируйте другой UUID.

На пустом томе таблица `order_requests` создаётся при первом запуске. Для ранее созданного тома из каталога проекта выполните команды ниже. Скрипт можно применить повторно. Учебная миграция промоакций для этого обновления не требуется.

```sh
docker compose up -d --wait db
docker compose exec -T db psql -U postgres -d flower_marketplace -v ON_ERROR_STOP=1 < db/init/08_order_requests.sql
docker compose up -d --build --wait app
```

### Демонстрация

На стенде с начальными справочниками выполните команду. Каждый прогон создаёт своего покупателя, магазин, товар и поставку из десяти роз. Скрипт печатает ID магазина и заказов, проверяет ответы HTTP и считывает остаток через API.

```sh
docker compose exec -T app python scripts/demo_order_retries.py
```

| Действие | Ответ | Доступно роз |
|---|---|---|
| Два параллельных запроса на две розы с одним ключом | Оба дают `201` с одинаковым `order_id` | 8 |
| Изменить количество на три и отправить со старым ключом | `409` | 8 |
| Отправить исходную корзину с новым ключом | `201` с новым `order_id` | 6 |
| Отменить первый заказ и повторить его исходный POST со старым ключом | POST возвращает исходный `201`, GET показывает текущий статус `cancelled` | 8 |
| Оформить без ключа | `422` | 8 |
| Заказать девять роз с новым UUID | `409` из-за нехватки | 8 |
| Пополнить склад на одну розу и повторить заказ девяти с тем же UUID | `201` | 0 |

Для ручной проверки в Swagger отправьте любое успешное оформление дважды подряд с тем же ключом. Второй ответ повторяет первый даже после перезапуска API. Пустой, пропущенный или некорректный UUID даёт `422`. Если первоначальная попытка откатилась из-за нехватки, пополните склад и повторите исходный запрос с тем же ключом.

В DBeaver подставьте ID заказа из демонстрации. Сразу после оформления запрос покажет одно списание, после отмены появится один возврат.

```sql
SELECT r.order_id, r.request_key, r.response->>'status' AS status_at_creation,
       o.status AS current_status, s.operation_type, count(s.operation_id) AS operations
FROM order_requests r
INNER JOIN orders o USING (order_id)
INNER JOIN stock_operations s USING (order_id)
WHERE r.order_id = 123
GROUP BY r.order_id, r.request_key, r.response->>'status', o.status, s.operation_type
ORDER BY s.operation_type
```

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
