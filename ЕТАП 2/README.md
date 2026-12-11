# ЕТАП 2

Етап додає REST API для ресурсів і бронювань: CRUD-операції, зв'язки між сутностями, пагінацію, фільтрацію, сортування, валідацію та узгоджене подання помилок.

## Запуск

Потрібні Python 3.11+ і pip. Команди запускаються з кореня репозиторію:

```powershell
Set-Location "ЕТАП 2"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000

OpenAPI: http://127.0.0.1:8000/docs

Перевірка стану: http://127.0.0.1:8000/health

## Основні маршрути

| Метод | Маршрут | Опис |
|---|---|---|
| `POST` | `/api/v1/users` | Створити користувача для прив'язки до ресурсу або бронювання |
| `GET` | `/api/v1/users` | Список користувачів із пагінацією |
| `GET` | `/api/v1/users/{id}` | Отримати користувача |
| `GET`, `POST` | `/api/v1/resources` | Переглянути або створити ресурс |
| `GET`, `PUT`, `DELETE` | `/api/v1/resources/{id}` | Отримати, повністю оновити або видалити ресурс |
| `GET`, `POST` | `/api/v1/bookings` | Переглянути або створити бронювання |
| `GET`, `PUT`, `DELETE` | `/api/v1/bookings/{id}` | Отримати, повністю оновити або видалити бронювання |

Колекції ресурсів і бронювань підтримують `limit` (1–100), `offset`, сортування через `sort_by` і `sort_order`. Для ресурсів доступні фільтри `search`, `resource_type`, `min_price`, `max_price`, `is_active`; для бронювань — `resource_id`, `client_id`, `status`.

Колекції повертають `items`, `total`, `limit` і `offset`. Відповідь ресурсу містить власника та бронювання з даними клієнтів; бронювання містить вкладені дані ресурсу й клієнта. Зв'язки завантажуються пакетно, щоб уникати N+1 запитів.

Помилки повертаються у форматі `application/problem+json` (RFC 7807), зокрема помилки валідації `422`, відсутніх записів `404` і конфліктів `409`.

## Перевірки

```powershell
pytest -q
ruff check .
ruff format --check .
```

