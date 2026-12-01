# PLAYORA — Esports Scrims Platform

A full-stack starter for a multi-game scrims platform supporting BGMI, Free Fire, Valorant and Call of Duty Mobile.

## Stack
- Frontend: React + Vite
- Backend: Python FastAPI
- Database: PostgreSQL + SQLAlchemy
- Frontend hosting: Vercel
- Backend hosting: Render

## Project structure
```text
PLAYORA/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── data/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── backend/
    ├── app/
    │   ├── routers/
    │   ├── database.py
    │   ├── main.py
    │   ├── models.py
    │   └── schemas.py
    ├── requirements.txt
    └── .env.example
```

## Run locally

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
# Edit DATABASE_URL in .env for your PostgreSQL database.
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

### 2. Frontend
In another terminal:
```bash
cd frontend
npm install
npm run dev
```
Open the local URL printed by Vite (normally http://localhost:5173).

The homepage currently uses sample scrim data so the visual experience can be built before connecting live API data. The backend includes a health endpoint and initial scrim-list endpoint.

## Deployment outline

### PostgreSQL
Create a PostgreSQL database (Render PostgreSQL or another managed PostgreSQL provider). Keep its connection string private.

### Render — backend
- Create a new **Web Service** from the repository.
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Add environment variables:
  - `DATABASE_URL`: PostgreSQL connection string
  - `FRONTEND_ORIGIN`: deployed Vercel URL
- After deployment, test `/health` and `/docs`.

### Vercel — frontend
- Import the repository into Vercel.
- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Add `VITE_API_URL` with the deployed Render backend URL, including `https://`.
- Redeploy after setting environment variables.

## Product requirements locked in
- Games: BGMI, Free Fire, Valorant, Call of Duty Mobile
- Roles: Player, Team, Organizer, Admin
- Scrims: Free and paid (paid registration is currently disabled and marked Coming Soon)
- Design: original PLAYORA identity inspired by the reference platform, not a pixel-for-pixel copy.

## Build sequence
1. Foundation and responsive homepage (included).
2. Authentication and role-based access.
3. Teams, rosters and player profiles.
4. Organizer scrim creation and slot registration.
5. Paid entry and refund workflows (planned; currently Coming Soon).
6. Match rooms, results, leaderboards and admin moderation.
7. Deployment, security review and testing.

**Current transaction status:** All financial transactions are disabled and displayed as Coming Soon. Free scrim registration remains available. Paid scrim registration is blocked by the backend until a payment system is deliberately added in a future release.


## Step 2 — Authentication
- `POST /api/auth/register` — register as player, team manager or organizer.
- `POST /api/auth/login` — validate credentials and issue a signed JWT.
- `GET /api/auth/me` — return the signed-in user's profile.
- Passwords are hashed with Argon2.
- Admin accounts cannot be created through public registration; provision them through a controlled admin process.

Set `JWT_SECRET` to a long random secret in Render. `ACCESS_TOKEN_MINUTES` controls token lifetime. This starter stores the bearer token in localStorage; before production, switch to secure HttpOnly cookies with CSRF protection, add rate limiting, email verification, password reset and audit logs. Use Alembic migrations for production schema changes.


## Step 3 — Team Management

### Features
- Create a game-specific team for BGMI, Free Fire, Valorant or Call of Duty Mobile.
- The creator becomes the captain and is added to the roster automatically.
- Team captain can invite an existing PLAYORA user by registered email.
- Players can accept or decline invitations from their Teams page.
- Team members can view their private roster; only the captain can send invitations or remove other members.
- Team list includes teams the signed-in user belongs to.
- One captain-owned team per game per user is enforced.

### Team API
- `POST /api/teams` — create a team (authenticated).
- `GET /api/teams?mine=true` — list the signed-in user's teams.
- `GET /api/teams?game=BGMI` — list teams for a game (authenticated).
- `GET /api/teams/{team_id}` — view roster (team members only).
- `POST /api/teams/{team_id}/invites` — captain invites a registered player by email.
- `GET /api/team-invites/me` — list pending invitations for the current user.
- `POST /api/team-invites/{invite_id}/respond` — accept or decline.
- `DELETE /api/teams/{team_id}/members/{user_id}` — captain removes a member.

### Notes
- Invite codes are generated for each team. Direct invite-code joining and captain transfer are not enabled in this iteration.
- Public team discovery is not exposed; roster details are private to team members.
- `Base.metadata.create_all()` creates new tables for local development. For an existing production PostgreSQL database, add and run Alembic migrations before deploying this step.
- Team authorization is enforced by the API, not just by hiding frontend controls.


## Step 4 — Scrim Registration System

### Player/team features
- Browse published scrims and filter by BGMI, Free Fire, Valorant or Call of Duty Mobile.
- View game, mode, map, start time, available slots, prize, entry fee, description and rules.
- Register solo or as a team according to the organizer's registration settings.
- Only a team's captain can submit that team to a scrim; the team must match the scrim's game.
- Free registrations are confirmed immediately and consume one slot. Paid registrations are currently blocked with HTTP 503 and a Coming Soon message; no payment order is created.
- View personal registration history and payment/registration status.

### Organizer features
- Organizer/admin can create scrim drafts, publish them, delete unfilled drafts and view registrants.
- Organizer can set game, mode, map, date/time, slot capacity, entry fee, prize, solo/team/both registration mode, description and rules.
- Organizers can only manage their own scrims; admins can manage all.

### API endpoints
- `GET /api/scrims?game=BGMI` — published scrim discovery.
- `GET /api/scrims/{id}` — published scrim details.
- `POST /api/scrims` — organizer creates a draft.
- `GET /api/scrims/manage` — organizer's drafts and published scrims.
- `PATCH /api/scrims/{id}/publish` — publish a draft.
- `DELETE /api/scrims/{id}` — delete an unfilled scrim.
- `POST /api/scrims/{id}/register` — solo/team registration.
- `GET /api/registrations/me` — current user's registration history.
- `GET /api/organizer/scrims/{id}/registrations` — organizer registration list.

### Transaction availability
- Free scrim registration is available.
- Paid scrim registration is marked **Coming Soon** in the UI and rejected by the backend before a registration or payment record is created.
- Payment order, payment verification and payment webhook endpoints have been removed.
- No payment-provider script, credentials or webhook configuration is required.
- Membership purchases, wallet top-ups/debits, promo redemption and referral payouts are also marked **Coming Soon**.
- Legacy payment tables are retained only to avoid destructive changes to existing databases; no new provider transactions are created by this version.

### Database migration warning
The existing app currently calls `Base.metadata.create_all()` for development. This creates new Step 4 tables on a fresh database but does not alter existing `scrims` columns safely. Before using an existing database, create and apply an Alembic migration adding `registration_type`, `description`, `rules`, and `organizer_id` to `scrims`, plus `scrim_registrations` and `payments`. Back up production data first.


### Organizer account provisioning
Public signup only allows Player and Team Manager accounts. Do not allow users to self-select Organizer/Admin roles. From a trusted backend admin shell, promote an existing account with `cd backend && python -m scripts.promote_organizer user@example.com`. Admin accounts must be provisioned through a separate trusted database/admin process.

---

# Step 5 — Organizer Control Panel & Match Management

Step 5 extends the Step 1–4 PLAYORA project without replacing the existing authentication, teams, free scrim discovery and registration, registration history, or the wider organizer/match functionality. Paid registrations are temporarily disabled.

## New capabilities

- Organizer match creation for an owned scrim, including round/stage and scheduled date/time.
- Match lifecycle: `upcoming`, `live`, `completed`, and `cancelled`.
- Encrypted room ID and room password storage using Fernet (derived from `JWT_SECRET`).
- Organizer-controlled lobby release. Credentials are returned only to confirmed participants; team members in the registered team are eligible too.
- Optional organizer approval per scrim (disabled by default to preserve Step 4 instant confirmation). When enabled, free registrations reserve a slot and wait in `pending_approval`; paid registrations wait for payment capture and then organizer approval. A pending payment cannot be approved; rejecting a reserved/confirmed registration frees its slot.
- Match results with placement, kills, points, one required winner, optional PNG/JPEG/WebP screenshot proof (5 MB maximum), and participant notifications.
- Player leaderboard based on published results.
- In-app notifications for match creation/status updates, registration decisions, and results; users can mark notifications as read.
- Protected proof-image endpoint. Proof files are not exposed through a public static directory; an authenticated participant or the owning organizer/admin must request them.

## Step 5 API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/organizer/scrims/{scrim_id}/matches` | Create a match |
| GET | `/api/organizer/scrims/{scrim_id}/matches` | List matches for an owned scrim |
| PATCH | `/api/organizer/matches/{match_id}` | Update status, schedule, lobby credentials and release flag |
| POST | `/api/organizer/registrations/{registration_id}/decision` | Approve/reject a registration |
| GET | `/api/matches/me` | List matches accessible to the signed-in participant |
| GET | `/api/matches/{match_id}/lobby` | Retrieve released lobby credentials (confirmed participants only) |
| POST | `/api/organizer/matches/{match_id}/results` | Publish results and optional screenshot proof (multipart form) |
| GET | `/api/matches/{match_id}/results` | View results (confirmed participants or owning organizer/admin) |
| GET | `/api/matches/proofs/{filename}` | Retrieve proof image with access control |
| GET | `/api/leaderboard` | Player leaderboard (`limit` up to 100) |
| GET | `/api/notifications/me` | Current user's notifications |
| PATCH | `/api/notifications/{notification_id}/read` | Mark notification as read |

## Run locally

Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The frontend expects the API at `http://localhost:8000` unless `VITE_API_URL` is set.

## Configuration and deployment notes

- Keep `JWT_SECRET` stable across deploys and backups. It signs access tokens and derives the Fernet encryption key for lobby credentials. Rotating it invalidates existing JWTs and makes previously encrypted lobby credentials unreadable unless you implement a key-rotation migration.
- Add `python-multipart` (included in `requirements.txt`) for screenshot uploads.
- Set a persistent disk/storage location for `backend/uploads` in production. The sample stores proof files locally; ephemeral hosting filesystems may discard them on redeploy. For production, prefer private object storage and short-lived signed URLs.
- `Base.metadata.create_all()` creates the new tables for a fresh database and adds missing tables to an existing database, but it does not manage schema alterations. Use Alembic migrations before production schema changes.
- Configure CORS with the exact Vercel frontend origin. Do not use wildcard origins with credentials.
- Add rate limiting, audit logging, retention rules, malware scanning/image decoding, and stronger organizer/admin account controls before public production launch.
- The leaderboard currently attributes a team registration's result to the registering captain account. A future team leaderboard can distribute the team's points to all roster members or rank teams separately.
- Notifications are persisted in-app. Step 8 adds WebSocket delivery for chat alerts and live match events; email and mobile push remain out of scope.
- Organizer approval is optional per scrim and defaults off, preserving Step 4 instant confirmation. Enable “Require organizer approval” when creating a scrim to queue registrations for review. Free registrations can be queued for organizer approval. Paid registrations are blocked until transaction processing is reintroduced; no payment or refund is initiated.

## Validation notes

The Step 5 Python source passed `python -m compileall`. A full runtime API/database test and frontend production build require installing the pinned backend and frontend dependencies; they were not run in this build environment. Production PostgreSQL, Vercel and Render deployment must be tested with your own services. Financial transaction functionality is intentionally disabled in this release.


## Step 6 — Tournament Brackets, Scheduling, Prizes & Analytics

Step 6 extends the Step 1–5 project with tournament creation for a managed scrim, single-elimination bracket generation from confirmed registrations, scheduled round placeholders, manual advancement after match results are published, prize commitments and payout-status tracking, player tournament view, and organizer analytics.

### New APIs
- `POST /api/organizer/scrims/{scrim_id}/tournament` — create tournament and prize commitments.
- `GET /api/organizer/scrims/{scrim_id}/tournament` — organizer tournament, bracket and prize view.
- `POST /api/organizer/tournaments/{id}/generate-bracket` — seed confirmed registrations and create knockout schedule.
- `POST /api/organizer/tournaments/{id}/advance` — advance winners from completed Step 5 match results.
- `PATCH /api/organizer/tournaments/{id}/prizes/{prize_id}` — update prize and payout tracking.
- `GET /api/tournaments/me` and `GET /api/tournaments/{id}/bracket` — participant and public bracket views.
- `GET /api/analytics/overview` — organizer-scoped analytics.

### Database migration warning
The project currently uses SQLAlchemy `Base.metadata.create_all()`. It creates new Step 6 tables on an empty/new database but does not add Step 6 columns to an existing `matches` table. Existing installations should back up the database, then run `cd backend && python -m scripts.migrate_step6`. The migration creates the three new tournament tables and adds `matches.tournament_id`, `bracket_round`, `bracket_position`, `participant_a_registration_id`, `participant_b_registration_id`, and `winner_registration_id` where missing.

### Operational notes
The bracket generator creates single-elimination round slots and timestamps using the configured interval. It does not execute games or automatically detect match completion; organizers publish results through the Step 5 match center, then use **Advance completed rounds**. Prize statuses are a tracking ledger only: no bank transfer, UPI, or payment-provider payout is initiated. Organizer analytics are scoped to the organizer's own scrims (admins see all).


## Step 7 — Platform Admin, Trust & Safety

New administrator console: platform overview, user search/role activation, anti-cheat report review, match dispute resolution, refund-case tracking, and immutable-style admin audit history. Player-facing endpoints accept cheating reports (`POST /api/reports/cheating`) and participant disputes (`POST /api/matches/{match_id}/disputes`). Admin endpoints are under `/api/admin`; every route requires an authenticated `admin` role.

### Step 7 database migration
Back up PostgreSQL, then run `cd backend && python -m scripts.migrate_step7`. This creates the new `cheat_reports`, `disputes`, `refund_cases`, and `admin_audit_logs` tables. It does not alter existing columns.

### Admin provisioning
Do not expose public admin registration. Promote a trusted existing account through a secured database/admin shell process, for example: `UPDATE users SET role='admin' WHERE email='trusted-admin@example.com';`. Use a unique strong password and restrict database access.

### Important operational boundaries
Anti-cheat reports are human-reviewed reports, not automated cheat detection; no client-side telemetry or game anti-cheat integration is claimed. Disputes are reviewed by administrators. Refund cases track approval and gateway processing; the current implementation deliberately does not mark a refund paid without verified gateway confirmation. Refunds cannot be processed while financial transactions are disabled; add a verified payment-provider integration before enabling refunds. User disabling blocks future authentication, but does not erase historical records.


## Step 8 — Real-Time Communications & Live Match Events

Step 8 preserves Steps 1–7 and adds persistent direct player conversations, team channels, match channels, message history, unread counts, read markers, typing indicators, online/offline presence events, and a live activity feed. Match creation, status/details changes and result publication broadcast events to connected participants and any existing match channel. The dashboard includes the Communications Center.

### Step 8 APIs
- `GET /api/chat/rooms` — list the signed-in user's accessible conversations.
- `GET /api/chat/players?query=...` — search active players by name or numeric user ID for direct messages.
- `POST /api/chat/direct/{other_user_id}` — create or reopen a direct player conversation.
- `POST /api/chat/team/{team_id}` — open the current team roster channel; caller must be a current team member/captain.
- `POST /api/chat/match/{match_id}` — open a channel for confirmed match participants and the owning organizer/admin.
- `GET /api/chat/rooms/{room_id}/messages` — fetch the latest messages (`before_id` and `limit` support pagination).
- `POST /api/chat/rooms/{room_id}/read` — update the current member's read marker.
- `WS /ws?token=<JWT>&room_id=<optional-room-id>` — authenticated real-time connection. A socket joins the user's private event stream and, when supplied, an authorized room.

### WebSocket client events
- Client sends `{"type":"message","body":"..."}` to persist and broadcast a message.
- Client sends `{"type":"typing","active":true}` for typing status, and `{"type":"ping"}` for a heartbeat.
- Server emits `connected`, `message`, `typing`, `presence`, `chat_notification`, `match_update`, `error`, and `pong` events.
- Messages are limited to 2,000 characters and the socket enforces a basic per-connection burst limit (8 messages per 10 seconds). React renders message bodies as text, not HTML.

### Step 8 database migration
Back up the database, then run from the backend folder:

```bash
python -m scripts.migrate_step8
```

This creates `chat_rooms`, `chat_room_members`, and `chat_messages`. It does not modify earlier tables. Fresh databases are also initialized by the existing metadata setup.

### Frontend WebSocket configuration
Copy `frontend/.env.example` to `frontend/.env` if you need custom URLs. `VITE_WS_URL` is optional; by default the client derives `ws://` or `wss://` from `VITE_API_URL`. Production must use HTTPS/WSS and `FRONTEND_ORIGIN` must exactly match the deployed frontend origin.

### Security and deployment boundaries
- WebSocket authentication verifies the existing JWT and rejects inactive accounts. Browser origins are checked against `FRONTEND_ORIGIN` and the local Vite origin.
- Direct/team/match room membership is checked for REST history, read markers and WebSocket handshakes; team roster and confirmed match participation are revalidated while a socket is active. Removed team members or cancelled participants lose room access.
- The JWT is passed as a WebSocket query parameter because browser WebSocket APIs do not allow arbitrary Authorization headers. Query strings can appear in reverse-proxy logs; for a public production deployment, replace this with a short-lived, single-use WebSocket ticket exchanged over authenticated HTTPS. Never run the production socket over plain `ws://`.
- The in-memory connection hub works for a single backend process. Multiple Render instances/workers need Redis Pub/Sub (or another shared broker) for cross-worker broadcasts and coordinated presence. The included burst limiter is per connection, not a distributed abuse-control system. Add shared rate limiting, moderation/reporting workflows, retention/deletion policies, and monitoring before public launch.
- Presence is ephemeral and best-effort. Messages are persisted in PostgreSQL. No voice/video calls, attachment uploads, end-to-end encryption, or external game-server telemetry are included.

### Validation
Backend source compilation and SQLAlchemy table creation were checked for Step 8. Full API/WebSocket integration and frontend production build require the pinned dependencies to be installed; they were not completed in this environment. Test with two real accounts, multiple browsers, PostgreSQL and the deployed WSS endpoint before launch.

## Step 9 — Player progression, reputation and rewards

Step 9 adds competitive player profiles, per-game statistics, player/team leaderboards, XP progression, milestone achievements and an XP reward catalogue.

### Database migration

Back up the database, then from `backend/` run:

```bash
python -m scripts.migrate_step9
```

### Progression APIs

- `GET /api/progression/me` — current profile, game stats, earned achievements and XP history.
- `PATCH /api/progression/me/profile` — update gamer tag, bio, region, favourite game, platform and social link.
- `POST /api/progression/sync` — recompute stats from published match-result records and award idempotent XP/achievement grants.
- `GET /api/progression/players/{user_id}` — public competitive profile.
- `GET /api/leaderboards/players?game=BGMI` and `GET /api/leaderboards/teams?game=BGMI` — game-filterable rankings.
- `GET /api/rewards` and `POST /api/rewards/{reward_id}/redeem` — catalogue and XP redemption request.

### Scoring and fulfilment notes

- Match XP is calculated server-side from stored result points, with a winner bonus. A unique source key prevents duplicate XP if the player syncs more than once.
- Game stats and rankings use `MatchResult` rows joined to confirmed registration records; ensure organizers/admins validate results before publishing them.
- The current schema associates each registration with one registering user and optional team. For team registrations, individual member attribution requires a product decision about roster snapshots at match time; this release does not silently split team points among roster members.
- Reputation is currently a neutral starting score and tier display; anti-cheat/dispute outcomes are not automatically translated into score changes. Add an audited moderation policy before applying penalties or bonuses.
- Rewards create fulfilment requests, not automatic cash payouts or voucher delivery. Operations must fulfil requests and update redemption status through a future admin workflow.
- XP is a platform progression score, not money and cannot be purchased or transferred.

### Reputation moderation

- `POST /api/admin/reputation/{user_id}` — admin-only adjustment. JSON body: `{"delta": 5, "reason": "Verified sportsmanship award"}`. Adjustments are limited to -25..+25 per event and clamped to a 0..200 score.
- `ReputationEvent` records the actor, reason, delta and resulting score; each adjustment also creates an `AdminAuditLog` record. Reputation starts at 100 and is not automatically changed by unreviewed reports.


## Step 10 — Community, matchmaking and social features

Step 10 adds an authenticated community hub with player/team search, skill-based player suggestions, friend requests, following, team recruitment and a social feed with likes and comments.

### Migration
Run from the `backend` directory after backing up your database:

```bash
python -m scripts.migrate_step10
```

The migration uses SQLAlchemy `create_all` to create the seven Step 10 tables: `friend_requests`, `user_follows`, `team_recruitments`, `recruitment_applications`, `social_posts`, `social_post_likes`, and `social_post_comments`. For an existing production database, use a versioned Alembic migration instead of relying on `create_all` for schema alterations.

### Community endpoints
- `GET /api/community/search?q=...&kind=all` — player and team directory.
- `POST /api/community/friends/{target_id}`, `GET /api/community/friends`, `PATCH /api/community/friends/{request_id}`, `DELETE /api/community/friends/{target_id}` — friend graph and request handling.
- `POST /api/community/follow/{target_id}`, `GET /api/community/following` — follow graph.
- `GET /api/community/matchmaking?game=BGMI` — level, region, K/D and activity-based suggestions.
- `GET/POST /api/community/recruitments` and `POST /api/community/recruitments/{id}/apply` — roster openings and applications. Captains can view applications and review them through `GET /api/community/recruitments/{id}/applications` and `PATCH /api/community/applications/{id}`.
- `GET/POST /api/community/feed`, `POST /api/community/feed/{id}/like`, and `GET/POST /api/community/feed/{id}/comments` — social updates and engagement.

### Matching and moderation notes
Matchmaking is a transparent heuristic, not an ML model or a guarantee of balanced teams. It currently compares game activity, player level, K/D and optional region. Search and feed results are authenticated; friend actions, team captain recruitment permissions, application eligibility and duplicate applications are checked server-side. Add moderation/reporting, content rate limits, spam detection and pagination before opening the feed to a large public audience.

## Step 11 — Premium membership and monetization

Step 11 adds subscription plans, account subscription records, a wallet ledger, referral codes, promo-code administration and an admin monetization console. All financial transaction actions are intentionally disabled and marked Coming Soon.

### Migration and seed plans

```bash
cd backend
python -m scripts.migrate_step11
```

The migration creates the new billing tables and seeds Rookie (free), PLAYORA Pro (₹199/30 days), and PLAYORA Elite (₹499/30 days) plans. Existing tables and earlier features are preserved. Back up PostgreSQL before production migrations.

### Transaction status — Coming Soon
No payment gateway is connected. There are no provider credentials to configure and no payment webhook endpoint. Paid membership checkout, wallet top-ups/spending, promo redemption, referral payouts and paid scrim registration are disabled. The frontend displays Coming Soon and the backend rejects legacy billing actions without creating a payment order.

### Main routes

- `GET /api/billing/plans`, `GET /api/billing/me`
- `GET /api/billing/wallet/transactions` (read-only legacy ledger)
- Legacy checkout/top-up routes return HTTP 503 Coming Soon and never initiate a payment.
- `GET /api/billing/referral`, `POST /api/billing/referral/apply`
- Admin: `/api/admin/monetization/overview`, `/payments`, `/promos`

Wallet balances are internal platform credits with an auditable ledger; they are not a bank account and cash withdrawals are not implemented. Referral reward values are retained as planned product settings but are not credited while transactions are disabled. No revenue or wallet top-up is processed in this release. Reintroduce a payment provider, signed notifications, refund/chargeback handling, invoicing and applicable compliance controls only when ready to launch transactions.
