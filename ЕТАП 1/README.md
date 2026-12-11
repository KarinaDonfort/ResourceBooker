# ЕТАП 1

На цьому етапі створено каркас FastAPI, доменну модель, міграцію бази даних і багатошарову структуру репозиторію та сервісу.

## Вимоги

- Python 3.11+
- pip

## Запуск

```powershell
cd "C:\Users\karin\Downloads\ЕТАПИ\ЕТАП 1"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Адреси:

- Health endpoint: http://127.0.0.1:8000/health
- Interactive API docs: http://127.0.0.1:8000/docs

## Склад етапу

- FastAPI application with a working health endpoint.
- SQLAlchemy ORM and Alembic migrations.
- Domain entities: `User`, `Resource`, `Booking`, and `Review`.
- Repository and service layers with clear responsibilities.
- SQLite database for local development.
- Environment-based configuration.

## ER-діаграма

```mermaid
erDiagram
    USER ||--o{ RESOURCE : owns
    USER ||--o{ BOOKING : creates
    RESOURCE ||--o{ BOOKING : receives
    RESOURCE ||--o{ REVIEW : receives
    USER ||--o{ REVIEW : writes
    BOOKING ||--o| REVIEW : has

    USER {
        integer id PK
        string email UK
        string full_name
        string role
    }
    RESOURCE {
        integer id PK
        integer owner_id FK
        string name
        string resource_type
        text description
        numeric hourly_price
        boolean is_active
    }
    BOOKING {
        integer id PK
        integer resource_id FK
        integer client_id FK
        datetime start_at
        datetime end_at
        string status
    }
    REVIEW {
        integer id PK
        integer resource_id FK
        integer user_id FK
        integer booking_id FK
        integer rating
        text comment
    }
```

## Перевірки

```powershell
pytest -q
ruff check .
ruff format --check .
```

