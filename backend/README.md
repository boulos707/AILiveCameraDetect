# Laravel Backend

Laravel 13 + PostgreSQL API for the Kitchen Safety Monitoring system. It stores violation events forwarded by the Python camera service and serves monitoring statistics and violation history to the React dashboard.

The Python service remains a separate process. Laravel never imports or starts the detector.

## Requirements

- PHP 8.4 with `pdo_pgsql`
- Composer
- PostgreSQL

## Setup

```bash
cd backend
composer install
cp .env.example .env
php artisan key:generate
```

Create the database (adjust credentials to your local PostgreSQL install):

```bash
psql -U postgres -c "CREATE DATABASE ailive_camera_detect;"
```

Set `DB_USERNAME`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in `backend/.env`, then run:

```bash
php artisan migrate
php artisan db:seed   # optional demo user/session/event data
php artisan serve --port=8001
```

The seeded login is `test@example.com` / `password`.

> If PostgreSQL is not reachable, `php artisan test` still runs because `phpunit.xml` overrides the connection with an in-memory SQLite database.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_URL` | `http://127.0.0.1:8001` | Laravel server URL |
| `DB_CONNECTION` | `pgsql` | Database driver |
| `DB_DATABASE` | `ailive_camera_detect` | PostgreSQL database |
| `CORS_ALLOWED_ORIGINS` | localhost Vite ports | Comma-separated dashboard origins |
| `INGEST_API_KEY` | `change-me` | Key required from Python via `X-Ingest-Key` |
| `CAMERA_EVENTS_URL` | `http://127.0.0.1:8000/api/detection/events` | Polling endpoint on the camera service |
| `CAMERA_SNAPSHOT_URL` | `http://127.0.0.1:8000/api/camera/snapshot` | Evidence screenshot endpoint |
| `CAMERA_SESSION_REFERENCE` | `kitchen-camera-01` | Session used when polling has no session payload |
| `EVIDENCE_DISK` | `local` | Laravel filesystem disk for snapshots |
| `EVIDENCE_DIRECTORY` | `evidence` | Directory below `storage/app/` |

All environment values are read in `config/` files only.

## API

All routes are served under `/api/v1`.

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | public | Create a dashboard user and return a Sanctum token |
| `POST` | `/auth/login` | public | Return a Sanctum token |
| `POST` | `/auth/logout` | bearer token | Revoke the current token |
| `GET` | `/auth/me` | bearer token | Return the current user |
| `POST` | `/ingest/violation-events` | `X-Ingest-Key` | Accept a batch from Python |
| `GET` | `/monitoring/statistics` | bearer token | Dashboard counters and breakdowns |
| `GET` | `/violations` | bearer token | Paginated, filterable history |
| `GET` | `/violations/{id}` | bearer token | Single event |
| `GET` | `/violations/{id}/evidence` | bearer token | Stored JPEG snapshot |

Dashboard filters: `violation_type`, `from`, `to`, `per_page`, `page`.

Ingest payload:

```json
{
  "session": {
    "reference": "kitchen-camera-01",
    "name": "Kitchen Camera 01",
    "location": "Main kitchen"
  },
  "events": [
    {
      "event_id": 1,
      "worker_id": "worker-001",
      "track_id": 3,
      "violation_type": "NO-Mask",
      "timestamp": "2026-11-26T12:34:56+00:00",
      "confidence": 0.87,
      "frames_confirmed": 2,
      "box": {"x1": 120, "y1": 110, "x2": 180, "y2": 170}
    }
  ]
}
```

`evidence_path` is optional. When it is missing, Laravel calls the camera snapshot endpoint once and saves the JPEG in `storage/app/evidence/{event_key}.jpg`. Event identity is a hash of the event fields, so retries and Python event IDs that reset on Start/Stop do not create duplicates.

## Polling recovery

Webhook delivery is primary. A scheduled poll catches events missed while Laravel was offline:

```bash
php artisan camera:sync-events
```

`routes/console.php` schedules this command every minute. For local development, run the scheduler in a separate terminal:

```bash
php artisan schedule:work
```

Polled events are stored with `source = polling`; webhook events use `source = webhook`. The unique event key deduplicates across both transports.

## Tests

```bash
php artisan test --compact
vendor/bin/pint --dirty --format agent
```
