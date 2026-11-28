import argparse
import pandas as pd
from .database import load, store
from .etl import timestamps
from .train import train

COLUMNS = ['timestamp','consumption_kwh','temperature','humidity','cloud','radiation']

def append_readings(path):
    df = pd.read_csv(path)
    if not set(COLUMNS) - {'cloud'} <= set(df.columns):
        raise ValueError(f'New CSV requires hourly, interval-start columns: {COLUMNS}')
    if 'cloud' not in df:
        df['cloud'] = float('nan')
    df = df[COLUMNS].copy()
    df.timestamp = timestamps(df.timestamp)
    for col in COLUMNS[1:]:
        df[col] = pd.to_numeric(df[col],errors='raise')
    if df.empty or df.drop(columns='cloud').isna().any().any() or df.timestamp.duplicated().any() or (df.timestamp != df.timestamp.dt.floor('h')).any():
        raise ValueError('Invalid, missing, duplicate or non-hourly records.')
    if (df[['consumption_kwh','radiation']]<0).any().any() or not df.humidity.between(0,100).all() or not df.cloud.dropna().between(0,100).all():
        raise ValueError('Invalid energy or weather values.')
    existing = load()
    if not existing.empty and df.timestamp.min() <= existing.timestamp.max():
        raise ValueError('New readings must be later than existing data.')
    store(df, append_only=True)
    return len(df)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv')
    args = parser.parse_args()
    if args.csv:
        print('Added:',append_readings(args.csv))
    train(update=True)
