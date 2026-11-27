import pandas as pd
import numpy as np
from .database import load
from .config import PROCESSED
WEATHER = ['temperature','humidity','radiation']
LAGS = [1,24,48,168]
FEATURES = WEATHER + ['hour_sin','hour_cos','weekday','month','weekend'] + [f'lag_{i}' for i in LAGS] + ['rolling_24','rolling_168']

def make_features(df):
    df = df.set_index('timestamp').sort_index().asfreq('h').copy()
    h = df.index.hour
    df['hour_sin'] = np.sin(2*np.pi*h/24)
    df['hour_cos'] = np.cos(2*np.pi*h/24)
    df['weekday'] = df.index.dayofweek
    df['month'] = df.index.month
    df['weekend'] = (df.weekday >= 5).astype(int)
    s = df.consumption_kwh
    for lag in LAGS:
        df[f'lag_{lag}'] = s.shift(lag)
    df['rolling_24'] = s.shift(1).rolling(24).mean()
    df['rolling_168'] = s.shift(1).rolling(168).mean()
    return df.reset_index()

if __name__ == '__main__':
    df = make_features(load()).dropna(subset=FEATURES+['consumption_kwh'])
    df.to_csv(PROCESSED/'features.csv',index=False)
    print('Usable feature rows:', len(df))
