import pandas as pd
import numpy as np
from .config import CFG, PROCESSED
from .inspect_data import read_table
from .database import store

def timestamps(s):
    t = pd.to_datetime(s, errors='raise')
    if t.dt.tz is None:
        t = t.dt.tz_localize(CFG['timezone'], ambiguous='raise', nonexistent='raise')
    return t.dt.tz_convert(CFG['timezone'])

def clean(raw, stamp, mapping):
    required = [stamp, *mapping.values()]
    if any(c is None or c not in raw.columns for c in required):
        raise ValueError(f'Configure columns in config.json. Required: {required}; available: {list(raw.columns)}')
    df = pd.DataFrame({'timestamp': timestamps(raw[stamp])})
    for target, source in mapping.items():
        df[target] = pd.to_numeric(raw[source], errors='coerce')
    df = df.drop_duplicates().sort_values('timestamp')
    if df.timestamp.duplicated().any():
        raise ValueError('Conflicting duplicate timestamps: resolve in source data.')
    return df.set_index('timestamp')

def electricity_hourly(raw):
    df = clean(raw, CFG['electricity_timestamp'], {'consumption_kwh': CFG['electricity_value']})
    minutes = CFG['electricity_interval_minutes']
    if minutes == 'auto':
        gaps = df.index.to_series().diff().dropna().dt.total_seconds() / 60
        if gaps.empty or gaps.mode().iloc[0] % 1:
            raise ValueError('Cannot infer whole-minute electricity interval.')
        minutes = int(gaps.mode().iloc[0])
        print('Inferred electricity interval (minutes):', minutes)
        print('Electricity timestamp gaps:', gaps.value_counts().head().to_dict())
    if not isinstance(minutes, int) or minutes <= 0 or 60 % minutes:
        raise ValueError('Set electricity_interval_minutes to a positive divisor of 60.')
    if CFG['electricity_unit'] not in ['Wh','kWh']:
        raise ValueError('Only Wh and kWh supported.')
    s = df.consumption_kwh / (1000 if CFG['electricity_unit']=='Wh' else 1)
    mode = CFG['electricity_mode']
    if mode == 'cumulative':
        s = s.diff().where(s.index.to_series().diff() == pd.Timedelta(minutes=minutes))
        label = 'end'
    elif mode == 'interval':
        label = CFG['electricity_timestamp_label']
    else:
        raise ValueError('Set electricity_mode to cumulative or interval after confirming meter semantics.')
    s = s.where(s >= 0)
    if label not in ['start','end']:
        raise ValueError('Timestamp label must be start or end.')
    if label == 'end':
        s.index = s.index - pd.Timedelta(minutes=minutes)
    if any((s.index.minute % minutes != 0) | (s.index.second != 0)):
        raise ValueError('Electricity timestamps must align to configured intervals.')
    # Require a complete hour, rather than treating missing intervals as zero.
    return s.resample('h').sum(min_count=60//minutes).rename('consumption_kwh')

def weather_hourly(raw):
    mapping = {k: CFG[k+'_column'] for k in ['temperature','humidity','radiation']}
    if CFG.get('cloud_column'):
        mapping['cloud'] = CFG['cloud_column']
    df = clean(raw, CFG['weather_timestamp'], mapping)
    minutes = CFG['weather_interval_minutes']
    if not isinstance(minutes,int) or minutes <= 0 or 60 % minutes:
        raise ValueError('Set weather_interval_minutes to a positive divisor of 60.')
    label = CFG['weather_timestamp_label']
    if label not in ['start','end']:
        raise ValueError('Weather timestamp label must be start or end.')
    if label == 'end':
        df['radiation'] = df['radiation'].reindex(df.index + pd.Timedelta(minutes=minutes)).to_numpy()
    if any((df.index.minute % minutes != 0) | (df.index.second != 0)):
        raise ValueError('Weather timestamps must align to configured intervals.')
    df['humidity'] = df.humidity.where(df.humidity.between(0,100))
    if 'cloud' in df:
        df['cloud'] = df.cloud.where(df.cloud.between(0,100))
    else:
        df['cloud'] = np.nan
    df['radiation'] = df.radiation.where(df.radiation >= 0)
    grouped = df.resample('h')
    return grouped.mean().where(grouped.count() >= 60//minutes)

def run():
    e = electricity_hourly(read_table(CFG['electricity_file']))
    w = weather_hourly(read_table(CFG['weather_file']))
    df = e.to_frame().join(w, how='left').reset_index()
    if df.empty or df[['consumption_kwh','temperature','humidity','radiation']].dropna().empty:
        raise ValueError('No complete overlapping records. Check timestamps, timezone and units.')
    store(df)
    df.to_csv(PROCESSED/'merged_data.csv', index=False)
    print(df.head(), '\nMissing:', df.isna().sum(), '\nRows:', len(df))
    return df

if __name__ == '__main__':
    run()
