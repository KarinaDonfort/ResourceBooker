# ЕТАП 5 — Автентифікація

Етап продовжує систему з попередніх папок і додає реєстрацію, вхід та захищені маршрути з JWT-автентифікацією.

## Запуск

Потрібні Python 3.11+ і pip. Команди запускаються з кореня репозиторію:

```powershell
Set-Location "ЕТАП 5"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
Документація API: http://127.0.0.1:8000/docs

## Автентифікація

- `POST /api/v1/auth/register` створює клієнта; пароль зберігається як Argon2-хеш.
- `POST /api/v1/auth/login` перевіряє пароль та повертає access і refresh JWT.
- `POST /api/v1/auth/refresh` одноразово обмінює refresh-токен на нову пару токенів.
- `POST /api/v1/auth/logout` відкликає переданий refresh-токен.
- `GET /api/v1/auth/me` повертає поточного користувача з access-токеном у заголовку `Authorization: Bearer <token>`.

Refresh-токени зберігаються у БД за унікальним ідентифікатором; повторне використання після ротації або відкликання відхиляється. Міграція `20261211_0003` додає таблицю refresh-токенів.

## Налаштування

Скопіюйте `.env.example` у `.env`. Для production обов'язково задайте `APP_ENV=production` та унікальний `JWT_SECRET_KEY` довжиною щонайменше 32 символи через безпечне середовище виконання. Не використовуйте секрет із прикладу в production.

## Перевірки

```powershell
pytest -q
ruff check .
ruff format --check .
alembic upgrade head
```

Тести використовують тимчасову SQLite-базу та не звертаються до зовнішніх сервісів.
