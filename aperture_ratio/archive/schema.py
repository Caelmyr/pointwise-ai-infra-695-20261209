"""Actual registered instruments and irrevocable issue records."""

SQL='''
CREATE TABLE IF NOT EXISTS samples(disc TEXT, revision INTEGER, raw TEXT NOT NULL, PRIMARY KEY(disc,revision));
CREATE TABLE IF NOT EXISTS fixtures(name TEXT PRIMARY KEY, disc TEXT NOT NULL, bounds TEXT NOT NULL, holder TEXT);
CREATE TABLE IF NOT EXISTS orders(name TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS previews(name TEXT PRIMARY KEY REFERENCES orders(name), body TEXT);
CREATE TABLE IF NOT EXISTS records(name TEXT PRIMARY KEY REFERENCES orders(name), body TEXT NOT NULL, joint TEXT);
'''


def start(db):
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript(SQL)
