# RailDesk · Railway Reservation and Management System

[Open the live demo](https://shiva-9006.github.io/raildesk/) · [Integration tests](https://github.com/shiva-9006/raildesk/actions)

A reservation simulator for 18 daily services between Patna, New Delhi and Kolkata. All timetables, fares and tickets are fictional. No association with Indian Railways, CRIS or NISG.

## Try the last-seat scenario

1. Keep the default route and date. Choose **Moonlight Mail**, which has one seat. Book as Asha and note the PNR.
2. Sign out, book the same departure as Ravi and check the waitlist position in **My trips**.
3. Sign back in as Asha, open **My trips** and cancel the reservation.
4. Switch to Ravi and check that the same PNR now has seat 1. Open **Operations** as Operator to see aggregate totals.

The live demo loads Python through Pyodide from jsDelivr and packages from PyPI. A Web Worker runs the Flask test client with an isolated SQLite database per tab. It uses preset profiles and resets on reload. The server version below supports password authentication, persistent local storage and concurrent clients.

## Run the server

Use Python 3.12 in a virtual environment. From the repository root:

~~~sh
python -m venv .venv
# Activate with .venv\Scripts\Activate.ps1 on Windows or source .venv/bin/activate on Linux.
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m flask --app app run
~~~

Open http://127.0.0.1:5000 and register a fictional username. Use separate browser profiles for different accounts. To promote a trusted local account named operator, register it first and run this in the SQLite shell connected to rail.db:

~~~sql
UPDATE users SET admin=1 WHERE username='operator';
~~~

Refresh after the change. Only the operator can access aggregate statistics. The server uses Werkzeug password hashes, signed session cookies, JSON-only mutations and owner-scoped ticket lookups. Set SECRET_KEY to a private random value for sessions that survive restarts. RAIL_DB selects the database file. Never commit these values.

## Design

~~~mermaid
flowchart LR
  UI[HTML and JavaScript] --> API[Flask JSON routes]
  API --> Service[Reservations]
  Service --> DB[(SQLite)]
  API --> DB
~~~

| File | Responsibility |
|---|---|
| static/ | Responsive search, fare and duration sorting, ticket history and operator dashboard |
| app.py | Input validation, account sessions, role checks, search and reporting queries |
| reservations.py | Timetable generator, seat allocation, queue and cancellation transactions |
| schema.sql | Users, trains, tickets, foreign keys, constraints and indexes |
| tests/test_api.py | HTTP integration tests with a temporary file database |
| pages.js and worker.js | Browser-only transport and preset demo identities |
| build_pages.py | Regenerate index.html after editing the server template |

Each ticket references one user and one train. A departure is identified by train number and date in IST. Each account can have one active ticket per departure.

**Concurrency.** BEGIN IMMEDIATE reserves the SQLite writer before availability is read. A set of occupied seats allows a linear scan for the lowest free number. A unique constraint on train, date and seat guards against double allocation. Waiting and cancelled rows hold NULL seats. A partial index rejects duplicate active bookings.

**FIFO promotion.** Cancellation releases the seat and updates the oldest waiting ticket by insertion ID in one transaction. A failure rolls both changes back. Repeated cancellation is safe. The queue index covers train, date, status and insertion ID.

## HTTP API

Use JSON bodies and retain the session cookie. Dates are YYYY-MM-DD. Booking opens 60 days ahead.

| Method and path | Input or result |
|---|---|
| POST /api/auth/register or /api/auth/login | username, password |
| POST /api/auth/logout | Empty JSON object |
| GET /api/me | Signed-in profile, role and IST clock |
| GET /api/trains | Query parameters origin, destination and day |
| POST /api/tickets | Numeric train and day. Returns 201 with ticket and 10-digit PNR |
| GET /api/tickets | Current user's history |
| GET /api/tickets/{pnr} | Owner-only status and waitlist position |
| DELETE /api/tickets/{pnr} | Empty JSON object. Cancels the ticket |
| GET /api/admin | Counts and simulated confirmed fares by train and date |
| GET /health | Database readiness |

## Tests and trade-offs

Tests cover three simultaneous requests for the last seat, FIFO promotion, repeat cancellation, forced rollback, account isolation, role checks, login, validation and availability. GitHub Actions runs these tests and checks JavaScript syntax on pushes and pull requests.

The server targets a single host with durable local storage. SQLite serializes writers across departures. A larger deployment would need shared transactional storage, per-departure locking, abuse controls and monitoring. This simulator supports one traveller per ticket and direct routes only. It does not process money or enforce real railway refund rules.
