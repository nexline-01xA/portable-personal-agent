#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example — edit it before running 'make up'."
else
  echo ".env already exists, leaving it as-is."
fi

echo ""
echo "Next steps:"
echo "  1. Edit .env — set JWT_SECRET_KEY and POSTGRES_PASSWORD to real values"
echo "     (generate a secret with: python3 -c \"import secrets; print(secrets.token_urlsafe(48))\")"
echo "  2. make up"
echo "  3. In a second terminal, once containers are healthy: make migrate"
echo "  4. API docs: http://localhost:8000/docs   Web: http://localhost:3000"
