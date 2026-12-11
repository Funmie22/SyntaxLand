# SyntaxLand API Foundation

This is the FastAPI application foundation for SyntaxLand. It intentionally excludes
authentication, learner-code execution, queue workers and AI provider integrations.

## Local development

From this directory:

```powershell
uv sync --group dev
Copy-Item .env.example .env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

PostgreSQL development and test services can be started from the repository root:

```powershell
docker compose -f infrastructure/compose/docker-compose.yml up -d postgres postgres_test
```

## Checks

```powershell
uv run ruff check .
uv run mypy app tests
uv run pytest --cov=app --cov-report=term-missing
uv run alembic upgrade head
```
