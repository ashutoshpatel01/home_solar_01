"""Convert two raw CSVs into append-only hourly BR02 readings."""
import io
import numpy as np
import pandas as pd
from .config import CFG
from .etl import electricity_hourly, weather_hourly
from .database import connect, load


def select_meter(text, meter):
    df = pd.read_csv(io.StringIO(text), encoding='utf-8-sig')
    df.columns = df.columns.str.strip().str.lstrip('\ufeff')
    total = len(df)
    if 'meter' not in df:
        raise ValueError('Raw CSV must contain meter column to verify household identity.')
    df = df[df.meter.astype(str).str.strip().str.upper() == meter.upper()].copy()
    if df.empty:
        raise ValueError(f'No records for {meter} in uploaded CSV.')
    return df, total


def process_raw(electricity_csv, weather_csv, commit=False):
    e_raw, e_total = select_meter(electricity_csv, CFG['house_id'])
    w_raw, w_total = select_meter(weather_csv, CFG['weather_id'])
    e = electricity_hourly(e_raw)
    w = weather_hourly(w_raw)
    df = e.to_frame().join(w, how='left').reset_index()
    required = ['consumption_kwh', 'temperature', 'humidity', 'radiation']
    df[required] = df[required].replace([np.inf, -np.inf], np.nan)
    if 'cloud' not in df:
        df['cloud'] = np.nan
    df['cloud'] = df.cloud.where(df.cloud.between(0, 100))
    valid = df.dropna(subset=required).copy()
    if valid.timestamp.duplicated().any() or (valid.timestamp != valid.timestamp.dt.floor('h')).any():
        raise ValueError('ETL produced invalid hourly timestamps.')
    # Serialize concurrent writes and recheck cutoff inside the transaction.
    con = connect()
    try:
        con.execute('BEGIN IMMEDIATE')
        latest = con.execute('SELECT MAX(timestamp) FROM readings').fetchone()[0]
        cutoff = pd.Timestamp(latest).tz_convert(CFG['timezone']) if latest else None
        fresh = valid if cutoff is None else valid[valid.timestamp > cutoff]
        fresh = fresh.sort_values('timestamp')
        cols = ['timestamp', 'consumption_kwh', 'temperature', 'humidity', 'cloud', 'radiation']
        rows = fresh[cols].copy()
        rows.timestamp = rows.timestamp.map(lambda t: t.isoformat())
        rows = rows.astype(object).where(pd.notna(rows), None)
        result = {'house_id': CFG['house_id'], 'weather_id': CFG['weather_id'],
                  'electricity_rows': e_total, 'electricity_selected': len(e_raw),
                  'weather_rows': w_total, 'weather_selected': len(w_raw),
                  'hourly_slots': len(df), 'incomplete_hours': len(df)-len(valid),
                  'old_hours_skipped': len(valid)-len(fresh), 'ready': len(fresh),
                  'latest_stored': latest, 'first_new': rows.timestamp.iloc[0] if len(rows) else None,
                  'last_new': rows.timestamp.iloc[-1] if len(rows) else None,
                  'preview': rows.head(10).to_dict('records'), 'added': 0}
        # Existing training uses a seven-day rolling history; report usable new features.
        from .features import make_features, FEATURES
        old = pd.read_sql_query('SELECT * FROM readings ORDER BY timestamp', con)
        old.timestamp = pd.to_datetime(old.timestamp, utc=True).dt.tz_convert(CFG['timezone'])
        combined = pd.concat([old, fresh], ignore_index=True)
        if len(combined) and len(fresh):
            features = make_features(combined).dropna(subset=FEATURES+['consumption_kwh'])
            result['usable_new_features'] = int(features.timestamp.isin(fresh.timestamp).sum())
        else:
            result['usable_new_features'] = 0
        if commit:
            if rows.empty:
                raise ValueError('No complete new hours after latest stored record. Use later BR02/M01 data or an isolated replay database.')
            con.executemany('INSERT INTO readings (timestamp,consumption_kwh,temperature,humidity,cloud,radiation) VALUES (?,?,?,?,?,?)', rows.itertuples(index=False,name=None))
            result['added'] = len(rows)
        con.commit()
        return result
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
