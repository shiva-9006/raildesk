"""Ticket state transitions. Every writer holds a SQLite reservation before reading inventory."""
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now():
    return datetime.now(IST)


def schedule():
    routes = [('Patna', 'New Delhi', 750, 680), ('Patna', 'Kolkata', 470, 440),
              ('New Delhi', 'Kolkata', 990, 950)]
    for n, (a, b, mins, price) in enumerate(routes):
        for direction, (src, dst) in enumerate([(a, b), (b, a)]):
            for i, (name, dep, cap) in enumerate([
                ('Ganga Express', '06:15', 6), ('Horizon Rapid', '14:30', 3),
                ('Moonlight Mail', '21:10', 1)
            ]):
                yield (15001 + 100*n + 10*direction + i, name, src, dst, dep,
                       mins + [0, -50, 35][i], price + [0, 240, -110][i], cap)


@contextmanager
def transaction(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


class Reservations:
    def __init__(self, db, owner):
        self.db = db
        self.owner = owner

    def book(self, train, day):
        with transaction(self.db):
            row = self.db.execute('SELECT * FROM trains WHERE id=?', (train,)).fetchone()
            if not row:
                raise ValueError('Unknown train')
            if day + ' ' + row['departure'] <= now().strftime('%Y-%m-%d %H:%M'):
                raise ValueError('This service has departed')
            used = {r[0] for r in self.db.execute(
                'SELECT seat FROM tickets WHERE train=? AND day=? AND seat IS NOT NULL',
                (train, day))}
            seat = next((s for s in range(1, row['capacity']+1) if s not in used), None)
            pnr = str(secrets.randbelow(9_000_000_000) + 1_000_000_000)
            self.db.execute('''INSERT INTO tickets(pnr,owner,train,day,seat,status)
                VALUES (?,?,?,?,?,?)''', (pnr, self.owner, train, day, seat,
                                          'Confirmed' if seat else 'Waiting'))
            return pnr

    def cancel(self, pnr):
        with transaction(self.db):
            row = self.db.execute('SELECT * FROM tickets WHERE pnr=? AND owner=?',
                                  (pnr, self.owner)).fetchone()
            if not row:
                raise LookupError
            if row['status'] == 'Cancelled':
                return
            self.db.execute("UPDATE tickets SET status='Cancelled', seat=NULL WHERE id=?", (row['id'],))
            if row['seat']:
                self.db.execute("""UPDATE tickets SET status='Confirmed', seat=? WHERE id=(
                    SELECT id FROM tickets WHERE train=? AND day=? AND status='Waiting'
                    ORDER BY id LIMIT 1)""", (row['seat'], row['train'], row['day']))

    def history(self, pnr=None):
        rows = self.db.execute("""SELECT t.pnr,t.day,t.seat,t.status,r.*,
            CASE WHEN t.status='Waiting' THEN (SELECT COUNT(*) FROM tickets q
             WHERE q.train=t.train AND q.day=t.day AND q.status='Waiting' AND q.id<=t.id)
            END AS position FROM tickets t JOIN trains r ON r.id=t.train
            WHERE owner=? AND (? IS NULL OR pnr=?) ORDER BY t.id DESC""", (self.owner, pnr, pnr))
        return list(map(dict, rows))
