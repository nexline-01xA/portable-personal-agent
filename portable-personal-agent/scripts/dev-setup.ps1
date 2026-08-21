$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example - edit it before starting the stack."
} else {
    Write-Host ".env already exists; leaving it unchanged."
}

Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Edit .env and set JWT_SECRET_KEY and POSTGRES_PASSWORD"
Write-Host '     Generate a JWT secret with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
Write-Host "  2. docker compose up --build"
Write-Host "  3. In a second terminal: docker compose exec api alembic upgrade head"
Write-Host "  4. API docs: http://localhost:8000/docs   Web: http://localhost:3000"
