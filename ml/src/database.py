import sqlite3
import pandas as pd
from .config import DB, CFG

def connect():
    con = sqlite3.connect(DB, timeout=30)
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('CREATE TABLE IF NOT EXISTS households (house_id TEXT PRIMARY KEY, weather_id TEXT NOT NULL)')
    con.execute('INSERT OR IGNORE INTO households VALUES (?,?)', (CFG['house_id'], CFG['weather_id']))
    con.execute('CREATE TABLE IF NOT EXISTS readings (timestamp TEXT PRIMARY KEY, consumption_kwh REAL, temperature REAL, humidity REAL, cloud REAL, radiation REAL)')
    con.commit()
    return con

def store(df):
    cols = ['timestamp','consumption_kwh','temperature','humidity','cloud','radiation']
    rows = df[cols].copy()
    rows['timestamp'] = rows.timestamp.map(lambda t: pd.Timestamp(t).isoformat())
    rows = rows.astype(object).where(pd.notna(rows), None)
    with connect() as con:
        con.executemany('INSERT INTO readings VALUES (?,?,?,?,?,?) ON CONFLICT(timestamp) DO UPDATE SET consumption_kwh=excluded.consumption_kwh, temperature=excluded.temperature, humidity=excluded.humidity, cloud=excluded.cloud, radiation=excluded.radiation', rows.itertuples(index=False, name=None))

def load():
    with connect() as con:
        df = pd.read_sql_query('SELECT * FROM readings ORDER BY timestamp', con)
    df['timestamp'] = pd.to_datetime(df.timestamp, utc=True).dt.tz_convert(CFG['timezone'])
    return df

if __name__ == '__main__':
    with connect() as con:
        print('Database ready:', DB)
        print('Rows:', con.execute('SELECT COUNT(*) FROM readings').fetchone()[0])
