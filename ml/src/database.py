import os
import pandas as pd
import psycopg
from .config import ROOT, CFG


def settings():
    values = {}
    for line in (ROOT.parent / '.env').read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            k,v = line.split('=',1)
            v = v.strip()
            if len(v)>=2 and v[0]==v[-1] and v[0] in ('"', "'"):
                v=v[1:-1]
            values[k.strip()]=v
    keys = ('DB_HOST','DB_PORT','DB_NAME','DB_USER','DB_PASSWORD')
    if not all(values.get(k) for k in keys):
        raise RuntimeError('Missing PostgreSQL settings in project root .env')
    return dict(host=values['DB_HOST'],port=int(values['DB_PORT']),dbname=values['DB_NAME'],user=values['DB_USER'],password=values['DB_PASSWORD'],connect_timeout=10)


def database_label():
    s=settings()
    return f"{s['host']}:{s['port']}/{s['dbname']}"


def connect():
    # Migrated schema must already exist; no SQLite fallback.
    return psycopg.connect(**settings(), options='-c timezone=Asia/Kolkata -c search_path=public')


def load_from(con):
    cur=con.execute('SELECT timestamp,consumption_kwh,temperature,humidity,cloud,radiation FROM readings ORDER BY timestamp')
    df=pd.DataFrame(cur.fetchall(),columns=[c.name for c in cur.description])
    df['timestamp']=pd.to_datetime(df.timestamp,utc=True).dt.tz_convert(CFG['timezone'])
    for c in df.columns[1:]:
        df[c]=pd.to_numeric(df[c],errors='raise').astype(float)
    return df


def load():
    with connect() as con:
        return load_from(con)


def store(df, append_only=False):
    cols=['timestamp','consumption_kwh','temperature','humidity','cloud','radiation']
    rows=df[cols].copy()
    rows['timestamp']=rows.timestamp.map(lambda t:pd.Timestamp(t).to_pydatetime())
    rows=rows.astype(object).where(pd.notna(rows),None)
    with connect() as con:
        con.execute('LOCK TABLE readings IN SHARE ROW EXCLUSIVE MODE')
        if append_only:
            latest=con.execute('SELECT MAX(timestamp) FROM readings').fetchone()[0]
            if latest is not None and pd.to_datetime(rows.timestamp,utc=True).min() <= pd.Timestamp(latest):
                raise ValueError('New readings must be later than existing data.')
        query='INSERT INTO readings (timestamp,consumption_kwh,temperature,humidity,cloud,radiation) VALUES (%s,%s,%s,%s,%s,%s)'
        if not append_only:
            query+=' ON CONFLICT(timestamp) DO UPDATE SET consumption_kwh=excluded.consumption_kwh,temperature=excluded.temperature,humidity=excluded.humidity,cloud=excluded.cloud,radiation=excluded.radiation'
        with con.cursor() as cur:
            cur.executemany(query,rows.itertuples(index=False,name=None))


if __name__=='__main__':
    with connect() as con:
        print('PostgreSQL:',database_label())
        print('Rows:',con.execute('SELECT COUNT(*) FROM readings').fetchone()[0])
