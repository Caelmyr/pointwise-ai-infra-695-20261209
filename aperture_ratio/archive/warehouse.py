"""A revision-safe SQLite bench log with real fixture availability."""

from contextlib import contextmanager
import json
import sqlite3

from ..meter import Band, Capture, Order, Rejected
from .schema import start


def encoded(body):
    return json.dumps(body,sort_keys=True,separators=(',',':'))


class Warehouse:
    def __init__(self,path):
        self.db=sqlite3.connect(path,isolation_level=None,timeout=6)
        start(self.db)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def capture(self,capture):
        raw=encoded(capture.document())
        cursor=self.db.execute('SELECT raw FROM samples WHERE disc=? AND revision=?',(capture.disc,capture.revision)).fetchone()
        if cursor is not None and cursor[0]!=raw:
            raise Rejected('capture_conflict','revision')
        if cursor is None:
            self.db.execute('INSERT INTO samples VALUES (?,?,?)',(capture.disc,capture.revision,raw))
        return {'disc':capture.disc,'revision':capture.revision,'pairs':len(capture.pairs)}

    def sample(self,disc,revision=None):
        if revision is None:
            found=self.db.execute('SELECT raw FROM samples WHERE disc=? ORDER BY revision DESC LIMIT 1',(disc,)).fetchone()
        else:
            found=self.db.execute('SELECT raw FROM samples WHERE disc=? AND revision=?',(disc,revision)).fetchone()
        if found is None:
            raise Rejected('unknown_capture','disc')
        return Capture.read(json.loads(found[0]))

    def revisions(self,disc):
        versions=self.db.execute('SELECT revision, length(raw) FROM samples WHERE disc=? ORDER BY revision DESC',(disc,))
        return [{'revision':number,'record_bytes':size} for number,size in versions]

    def activity(self,fixture=None):
        records=self.db.execute('SELECT body FROM records ORDER BY name')
        reports=[]
        for text, in records:
            current=json.loads(text)
            if fixture is None or current['fixture']==fixture:
                reports.append({name:current[name] for name in ('order','disc','revision','fixture','state')})
        return reports

    def fixture(self,name):
        row=self.db.execute('SELECT disc,bounds,holder FROM fixtures WHERE name=?',(name,)).fetchone()
        if row is None:
            raise Rejected('unknown_fixture','fixture')
        return {'fixture':name,'disc':row[0],'reference':json.loads(row[1]),'holder':row[2]}

    def register(self,fixture,disc,domain):
        self.sample(disc)
        spec=encoded(domain.document())
        existing=self.db.execute('SELECT disc,bounds FROM fixtures WHERE name=?',(fixture,)).fetchone()
        if existing is not None and existing!=(disc,spec):
            raise Rejected('fixture_conflict','fixture')
        if existing is None:
            self.db.execute('INSERT INTO fixtures VALUES (?,?,?,NULL)',(fixture,disc,spec))
        return self.fixture(fixture)

    def claim(self,fixture,holder):
        current=self.fixture(fixture)
        if current['holder'] is not None:
            raise Rejected('fixture_taken','fixture')
        updated=self.db.execute('UPDATE fixtures SET holder=? WHERE name=? AND holder IS NULL',(holder,fixture)).rowcount
        if updated!=1:
            raise Rejected('fixture_taken','fixture')
        return {**current,'holder':holder}

    def inventory(self,disc):
        if disc is None:
            rows=self.db.execute('SELECT name FROM fixtures ORDER BY name')
        else:
            rows=self.db.execute('SELECT name FROM fixtures WHERE disc=? ORDER BY name',(disc,))
        return [self.fixture(name) for name, in rows]

    def order(self,name):
        row=self.db.execute('SELECT body FROM orders WHERE name=?',(name,)).fetchone()
        if row is None:
            raise Rejected('unknown_order','order')
        return Order.read(json.loads(row[0]))

    def request(self,order):
        spec=encoded(order.document())
        prior=self.db.execute('SELECT body FROM orders WHERE name=?',(order.name,)).fetchone()
        if prior is None:
            for key in order.fixtures:
                self.fixture(key)
        if prior is not None and prior[0]!=spec:
            raise Rejected('order_conflict','order')
        if prior is None:
            self.db.execute('INSERT INTO orders VALUES (?,?)',(order.name,spec))
        return {'order':order.name,'fixtures':list(order.fixtures),'checks':len(order.checks)}

    def preview(self,key):
        prior=self.db.execute('SELECT body FROM previews WHERE name=?',(key,)).fetchone()
        return json.loads(prior[0]) if prior is not None and prior[0] is not None else None

    def store_preview(self,key,paper):
        self.db.execute('INSERT INTO previews VALUES (?,?) ON CONFLICT(name) DO UPDATE SET body=excluded.body',
                        (key,encoded(paper) if paper is not None else None))

    def read(self,key):
        row=self.db.execute('SELECT body,joint FROM records WHERE name=?',(key,)).fetchone()
        if row is None:
            return None,None
        return json.loads(row[0]),json.loads(row[1]) if row[1] is not None else None

    def seal(self,key,paper,source=None):
        self.db.execute('INSERT INTO records VALUES (?,?,?)',(key,encoded(paper),encoded(source) if source is not None else None))
