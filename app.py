import os
import re
import secrets
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, abort, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from reservations import Reservations, now, schedule

ROOT = Path(__file__).parent
app = Flask(__name__)
app.config.update(DATABASE=os.getenv('RAIL_DB', str(ROOT/'rail.db')),
                  SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
                  SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=bool(os.getenv('RENDER')),
                  MAX_CONTENT_LENGTH=4096)


def db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], timeout=10, isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db


@app.teardown_appcontext
def close(error):
    if 'db' in g:
        g.db.close()


def init():
    db().executescript((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))
    db().executemany('INSERT OR IGNORE INTO trains VALUES (?,?,?,?,?,?,?,?)', schedule())


with app.app_context():
    init()


@app.before_request
def protect():
    if request.method != 'GET' and request.method != 'HEAD' and not request.is_json:
        abort(415)


@app.after_request
def headers(response):
    response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(LookupError)
def missing(error):
    return jsonify(error='Ticket not found in this account'), 404


@app.errorhandler(sqlite3.IntegrityError)
def conflict(error):
    return jsonify(error='Username taken or journey already booked'), 409


def data():
    body = request.get_json()
    if not isinstance(body, dict):
        raise ValueError('Expected a JSON object')
    return body


def day(value):
    try:
        result = date.fromisoformat(str(value))
    except ValueError:
        raise ValueError('Choose a valid date') from None
    if not now().date() <= result <= now().date()+timedelta(days=60):
        raise ValueError('Select a date within 60 days')
    return result.isoformat()


def user():
    row = db().execute('SELECT * FROM users WHERE id=?', (session.get('uid'),)).fetchone()
    if not row:
        abort(401)
    return row


def service():
    return Reservations(db(), user()['id'])


@app.get('/')
def home():
    return app.send_static_file('index.html')


@app.get('/health')
def health():
    db().execute('SELECT 1 FROM trains').fetchone()
    return dict(ok=True)


@app.get('/api/me')
def me():
    row = db().execute('SELECT * FROM users WHERE id=?', (session.get('uid'),)).fetchone()
    return dict(username=row and row['username'], admin=bool(row and row['admin']),
                today=now().date().isoformat(), current=now().strftime('%H:%M'))


@app.post('/api/auth/<action>')
def auth(action):
    if action == 'logout':
        session.clear()
        return me()
    body = data()
    name, password = body.get('username'), body.get('password')
    if not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z0-9_]{3,24}', name):
        raise ValueError('Use 3–24 letters, digits or underscores')
    if not isinstance(password, str) or not 8 <= len(password) <= 100:
        raise ValueError('Use an 8–100 character password')
    if action == 'register':
        uid = db().execute('INSERT INTO users(username,password_hash) VALUES (?,?)',
                           (name.lower(), generate_password_hash(password))).lastrowid
    elif action == 'login':
        row = db().execute('SELECT * FROM users WHERE username=?', (name.lower(),)).fetchone()
        if not row or not check_password_hash(row['password_hash'], password):
            return dict(error='Invalid username or password'), 401
        uid = row['id']
    else:
        abort(404)
    session.clear()
    session['uid'] = uid
    return me()


@app.get('/api/trains')
def trains():
    args = request.args
    rows = db().execute("""SELECT r.*, capacity-COUNT(t.seat) AS available,
        COUNT(CASE WHEN t.status='Waiting' THEN 1 END) AS waiting
        FROM trains r LEFT JOIN tickets t ON t.train=r.id AND t.day=?
        WHERE origin=? AND destination=? GROUP BY r.id ORDER BY departure""",
        (day(args.get('day')), args.get('origin'), args.get('destination')))
    return jsonify(list(map(dict, rows)))


@app.post('/api/tickets')
def book():
    body = data()
    train = body.get('train')
    if type(train) is not int or not 0 < train < 100000:
        raise ValueError('Invalid train')
    desk = service()
    pnr = desk.book(train, day(body.get('day')))
    return desk.history(pnr)[0], 201


@app.get('/api/tickets')
def history():
    return jsonify(service().history())


@app.route('/api/tickets/<pnr>', methods=['GET', 'DELETE'])
def ticket(pnr):
    desk = service()
    if request.method == 'DELETE':
        desk.cancel(pnr)
    rows = desk.history(pnr)
    if not rows:
        raise LookupError
    return rows[0]


@app.get('/api/admin')
def admin():
    if not user()['admin']:
        abort(403)
    return jsonify(list(map(dict, db().execute("""SELECT train,day,COUNT(seat) AS booked,
        SUM(status='Waiting') AS waiting,SUM(status='Cancelled') AS cancelled,
        SUM(CASE WHEN status='Confirmed' THEN fare ELSE 0 END) AS value
        FROM tickets JOIN trains ON trains.id=tickets.train
        GROUP BY day,train ORDER BY day,train"""))))
