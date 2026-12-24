import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

temp = tempfile.TemporaryDirectory()
os.environ['RAIL_DB'] = os.path.join(temp.name, 'test.db')
from app import app, db, init
from reservations import now


class RailTest(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
        with app.app_context():
            init()
            db().execute('DELETE FROM tickets')
            db().execute('DELETE FROM users')
        self.trip = dict(train=15003, day=str(now().date()+timedelta(days=1)))
        self.a, self.b, self.c = [self.account(i) for i in range(3)]

    def account(self, i):
        client = app.test_client()
        result = client.post('/api/auth/register', json=dict(username=f'user{i}', password='example123'))
        self.assertEqual(result.status_code, 200)
        return client

    def reserve(self, client):
        response = client.post('/api/tickets', json=self.trip)
        self.assertEqual(response.status_code, 201)
        return response.json

    def test_fifo(self):
        first, second, third = map(self.reserve, [self.a, self.b, self.c])
        self.assertEqual(third['position'], 2)
        for _ in range(2):
            self.a.delete('/api/tickets/'+first['pnr'], json={})
        self.assertEqual(self.b.get('/api/tickets/'+second['pnr']).json['seat'], 1)
        self.assertEqual(self.c.get('/api/tickets').json[0]['position'], 1)

    def test_last_seat(self):
        barrier = Barrier(3)

        def race(client):
            barrier.wait()
            return self.reserve(client)['status']

        with ThreadPoolExecutor(3) as pool:
            self.assertCountEqual(pool.map(race, [self.a,self.b,self.c]), ['Confirmed','Waiting','Waiting'])

    def test_access(self):
        path = '/api/tickets/'+self.reserve(self.a)['pnr']
        self.assertEqual(self.b.get(path).status_code, 404)
        self.assertEqual(self.b.delete(path,json={}).status_code, 404)
        self.assertEqual(self.a.get('/api/admin').status_code, 403)
        with app.app_context():
            db().execute("UPDATE users SET admin=1 WHERE username='user0'")
        self.assertEqual(self.a.get('/api/admin').json[0]['booked'], 1)
        self.a.post('/api/auth/logout',json={})
        self.assertEqual(self.a.get(path).status_code, 401)
        self.a.post('/api/auth/login', json=dict(username='user0',password='example123'))
        self.assertEqual(self.a.get(path).status_code, 200)

    def test_validation(self):
        self.reserve(self.a)
        self.assertEqual(self.a.post('/api/tickets',json=self.trip).status_code,409)
        self.assertEqual(self.b.post('/api/tickets',json=dict(train=15001,day='2000-01-01')).status_code,400)
        query = dict(origin='Patna', destination='New Delhi', day=self.trip['day'])
        self.assertEqual(self.b.get('/api/trains',query_string=query).json[-1]['available'],0)

    def test_rollback(self):
        first = self.reserve(self.a)
        self.reserve(self.b)
        with app.app_context():
            db().execute("""CREATE TEMP TRIGGER fail BEFORE UPDATE ON tickets
            WHEN NEW.status='Confirmed' BEGIN SELECT RAISE(ABORT,'failure'); END""")
            self.assertEqual(self.a.delete('/api/tickets/'+first['pnr'],json={}).status_code,409)
            self.assertEqual(self.a.get('/api/tickets').json[0]['seat'],1)
