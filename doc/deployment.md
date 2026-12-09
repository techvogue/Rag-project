# Deployment

## Login cookies need one site

The session is an HttpOnly cookie. Browsers increasingly block it when the frontend and API are on
different sites, such as `*.vercel.app` and `*.onrender.com`. Choose one:

1. **Own domain (recommended):** `app.example.com` for the frontend and `api.example.com` for the API.
   Keep `COOKIE_SAMESITE=lax`.
2. **Vercel rewrite:** set `VITE_API_BASE_URL=/api` and add this as the *first* entry of `rewrites` in
   `frontend/vercel.json`, with your API address. Check that your plan's proxy limits allow 50 MB uploads
   and long answers.

   ```json
   { "source": "/api/:path*", "destination": "https://YOUR-API-HOST/api/:path*" }
   ```

3. **Different sites (not recommended):** `COOKIE_SAMESITE=none`. Safari and others will not stay logged in.

## Backend settings

See `backend/.env.example`. In production set `ENVIRONMENT=production`, `FRONTEND_URL` and a random
`JWT_SECRET`. Changing `JWT_SECRET` logs everyone out and fails waiting uploads.

`TRUSTED_PROXY_COUNT` is the number of proxies that add to `X-Forwarded-For` before the app (the Vercel
rewrite adds to it too). Too low and visitors share one limit; too high and they can fake their address.

## Email (verification and password reset)

Accounts confirm their email address before they can upload, and users can reset a forgotten
password through an emailed link. Emails are sent with [Resend](https://resend.com):

1. Add and verify your domain in Resend, then create an API key.
2. Set `RESEND_API_KEY` and `EMAIL_FROM` (for example `InsightFlow <no-reply@yourdomain.com>`) in
   `backend/.env`. Production refuses to start without them.
3. Links point to `APP_URL` (default: the first `FRONTEND_URL`). Set it to the public website address.

Without a key, development prints each email, with its link, to the API log. Reset links work once,
for `RESET_LINK_MINUTES` (30); confirmation links for `VERIFY_LINK_HOURS` (24). Only a hash of each
link is stored. A reset logs the account out everywhere. Document passwords of confidential
documents are separate and cannot be reset. Accounts created before this change count as confirmed.

## Running

### Docker Compose (one machine)

```bash
cp backend/.env.example backend/.env   # fill in JWT_SECRET, COHERE_API_KEY, ASSEMBLYAI_API_KEY
docker compose up --build -d
```

Open http://localhost:8080. Compose starts MongoDB, PostgreSQL with pgvector, the API and the
frontend. The frontend's nginx serves the site and forwards `/api` to the API, so the browser sees one
site and the login cookie works. Only port 8080 is published; the databases are reachable only inside
Compose, and their data is kept in the `mongo-data` and `postgres-data` volumes.

- Set `POSTGRES_PASSWORD` (and `PORT` to change 8080) in a `.env` file next to `docker-compose.yml`.
- For a public server, put HTTPS in front of port 8080, set `PUBLIC_URL=https://your.domain`, and
  `ENVIRONMENT=production` in `backend/.env`.
- Back up both volumes; see the backup tools of MongoDB (`mongodump`) and Postgres (`pg_dump`).

### Separate hosts

```bash
docker build -t insightflow-api backend
docker run --env-file backend/.env -p 8000:8000 insightflow-api
```

The API needs `MONGO_URI` and `POSTGRES_URI`. Any Postgres 13+ with the `vector` extension available
works (for example Neon, Supabase or a managed Postgres that offers pgvector); the API creates the
extension and its table on startup, so its user needs permission to do that once.

Existing normal documents keep working: their old search index (in MongoDB GridFS) is copied into
Postgres the first time someone asks a question about them, without calling Cohere again.

For a separate worker, set `RUN_WORKER=false` on the API and run `python -m app.worker` from the same image.

### Search cache

Each API process keeps the built search indexes of recently used documents in memory, so follow-up
questions skip downloading, decrypting and rebuilding the index. `SEARCH_CACHE_SIZE` (default 32)
caps how many documents are kept per process; plan for a few MB per typical document, more for very
long ones. Entries unused for `SEARCH_CACHE_IDLE_SECONDS` (default 600) are dropped. Set the size to
0 to turn the cache off.

An entry is only reused while the stored index is unchanged, so re-processing a document (in any
process) takes effect at once. For confidential documents the decrypted index stays only in memory,
and only a request with the same password can use it.

## Tests

Most tests need a real MongoDB, and the search index tests a real Postgres with pgvector. Each MongoDB
test uses its own temporary database and drops it afterwards.

```bash
docker run -d --name insightflow-test-mongo -p 27017:27017 mongo:8
docker run -d --name insightflow-test-pg -p 5432:5432 -e POSTGRES_PASSWORD=postgres pgvector/pgvector:pg17
cd backend
pip install --require-hashes -r requirements.txt -r requirements-dev.txt
MONGO_TEST_URI=mongodb://localhost:27017 \
POSTGRES_TEST_URI=postgresql://postgres:postgres@localhost:5432/postgres python -m pytest -q
```

Without `MONGO_TEST_URI` / `POSTGRES_TEST_URI`, those tests are skipped. In CI (`CI=true`) they fail instead, so they can't be skipped unnoticed.

## Monitoring

- `/livez`: the process is up. `/readyz`: MongoDB and Postgres are reachable.
- Logs are JSON, with a request ID that is also returned as `X-Request-ID`.
- Set `SENTRY_DSN` for error reports (no request bodies or local variables are sent).
- Set up alerts for `/readyz`, 5xx rate, failed jobs, and spending limits at Cohere and AssemblyAI.

## Backups

Use MongoDB Atlas continuous backup, limit access with Atlas IP rules, and test a restore every quarter.
MongoDB holds users, documents, chat history, uploads and the encrypted indexes of confidential documents.
Postgres holds the search index of normal documents; back it up too (managed backups or `pg_dump`).
If it is lost, those documents need to be processed again to become searchable.

## RAG evaluation

Run `python -m evals.run_eval --judge` in `backend` before changing the model, prompt, chunking or search.
It uses paid Cohere calls. Thresholds are starting points; replace the sample data with documents and
questions like your users'. The judge uses the same model as the answers, so review a sample by hand.
