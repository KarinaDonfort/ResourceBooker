# ЕТАП 7 — Google OAuth та додатковий захист

Етап продовжує систему з попередніх папок. Додає вхід через Google OAuth 2.0 Authorization Code, обмеження розміру запитів і додатковий захист від підміни полів.

## Запуск

Потрібні Python 3.11+ і pip. Команди запускаються з кореня репозиторію:

```powershell
Set-Location "ЕТАП 7"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
Документація API: http://127.0.0.1:8000/docs

## Google OAuth

Створіть OAuth 2.0 Web application credentials у Google Cloud Console та вкажіть точний callback URL:

```text
http://127.0.0.1:8000/api/v1/auth/oauth/google/callback
```

Задайте секрети й callback лише у локальному `.env` або deployment secret store (не в Git):

```dotenv
GOOGLE_OAUTH_CLIENT_ID=your-client-id
GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret
GOOGLE_OAUTH_REDIRECT_URI=http://127.0.0.1:8000/api/v1/auth/oauth/google/callback
```

1. `GET /api/v1/auth/oauth/google/start` повертає Google authorization URL.
2. Після згоди Google перенаправляє браузер на callback із `code` і `state`.
3. `GET /api/v1/auth/oauth/google/callback?code=...&state=...` перевіряє одноразовий state, обмінює код на токен, отримує Google-профіль і повертає пару JWT ResourceBooker.

State генерується криптографічно стійким генератором, у БД зберігається його SHA-256-хеш із 10-хвилинним терміном дії. Його використання атомарно позначається в БД, тому повторний callback відхиляється. Google identity прив'язується до локального користувача лише після підтвердження провайдером email; нові OAuth-користувачі отримують лише роль `client`. OAuth secrets не повертаються клієнту.

Без налаштованих Google credentials endpoint `/oauth/google/start` відповідає `503`. У тестах зовнішній Google API підмінений HTTP mock-транспортом.

## Ліміти та mass assignment

- Максимальне тіло HTTP-запиту задається `MAX_REQUEST_BODY_BYTES` (типово 6 MiB, щоб умістити multipart-заголовки).
- Максимальний розмір файла окремо задається `MAX_UPLOAD_SIZE_BYTES` (типово 5 MiB); файл зчитується лише до ліміту плюс один байт.
- Pydantic request-схеми відхиляють невідомі поля. Клієнт не може призначити собі роль; owner/client identifiers для неадміністративних сценаріїв визначаються сервером відповідно до авторизованого користувача.
- OAuth callback і запити перевіряються на обов'язкові поля та обмеження довжини.

## Перевірки

```powershell
pytest -q
ruff check .
ruff format --check .
alembic upgrade head
```

Міграція `20261211_0004` створює таблиці для одноразового OAuth state та прив'язок зовнішніх identities.

## Звіт

Результати та отримані навички описані у [ЗВІТ.md](./ЗВІТ.md).
