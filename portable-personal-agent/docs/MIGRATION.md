# Migration & backup

## Today (Phase 1) — what already works

Because config lives in `.env` and schema lives in Alembic migrations,
moving to a new machine today already looks like:

```bash
git clone https://github.com/nexline-01xA/portable-personal-agent.git
cd portable-personal-agent
cp .env.example .env        # fill in real values
docker compose up --build
docker compose exec api alembic upgrade head
```

To carry your actual data over, dump and restore the Postgres volume
yourself in the meantime:

```bash
# old machine
docker compose exec db pg_dump -U agent portable_agent > backup.sql

# new machine, after `docker compose up` once so the empty db exists
docker compose exec -T db psql -U agent -d portable_agent < backup.sql
```

## Planned — `agent backup` / `agent restore` (Phase 8)

Not built yet. The target is a single command wrapping the steps above
plus everything else that makes the agent "yours":

```bash
agent backup     # -> pg_dump + .env (encrypted) + connector account
                  #    metadata + memory + preferences, as one archive
agent restore    # <- reverses it on a fresh clone
```

Secrets inside that archive must never be plaintext — the plan is to
encrypt the archive with a passphrase you provide at backup time, prompted
for again at restore time. This doc will be updated with the real command
once Phase 8 implements it — until then, use the manual steps above.
