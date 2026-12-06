# Photo Keychain

## Запуск через Docker

Дефолтные значения для разработки: пароль БД и `ADMIN_TOKEN` = `123`. Перед выкладкой на продакшн поменяйте их в `.env`.

```bash
cp .env.example .env        # уже с паролями 123
docker compose up -d --build
```

- сайт: http://localhost:8080
- админка: http://localhost:8080/admin (токен `123`)
- health: `curl http://localhost:8080/api/health`
- Swagger: http://localhost:8080/api/docs

Логи и остановка:

```bash
docker compose logs -f api
docker compose down        # остановить
docker compose down -v     # остановить и стереть БД и фото
```

## Что уже работает
- Каталог карабинов и подвесов (тестовые позиции создаются при первом запуске)
- Загрузка фото (`POST /api/uploads`) с проверкой формата и размера до 15 МБ
- Конструктор: комплекты (добавить, дублировать, удалить, тираж 1–100), рамки квадрата, прямоугольника и кругов, кадрирование X/Y/Z, drag пальцем, предупреждение о dpi ниже 150
- Заказ (`POST /api/orders`): цены считаются на сервере, два сценария (с чеком и без)
- Админка: список и карточка заказа, смена статуса, скачивание оригиналов и файлов для печати (PNG 300 dpi, круги с маской)

## Ещё не сделано
- Редактирование и добавление каталога через админку (сейчас только API)
- Alembic-миграции (таблицы создаются через `create_all`)
- Google Sheets и Telegram (outbox-воркер)
- Авторизация админки сильнее, чем один токен

## Тесты

Бэкенд (22 теста: загрузка, валидация, расчёт цен на сервере, статусы, выгрузка PNG 300 dpi, админка):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest httpx
python -m pytest tests -q
```

Фронт: проверка типов и сборка.

```bash
cd frontend && npm install && npm run build
```
