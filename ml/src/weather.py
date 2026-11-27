import pandas as pd
import requests
from .config import CFG

def forecast(start, hours):
    if CFG['latitude'] is None or CFG['longitude'] is None:
        raise ValueError('Set verified BR02/M01 coordinates in config.json.')
    end = start + pd.Timedelta(hours=hours-1)
    r = requests.get('https://api.open-meteo.com/v1/forecast', params={
        'latitude':CFG['latitude'],'longitude':CFG['longitude'],
        'timezone':CFG['timezone'], 'start_date':start.date().isoformat(),
        'end_date':(end+pd.Timedelta(hours=1)).date().isoformat(),
        'hourly':'temperature_2m,relative_humidity_2m,cloud_cover,shortwave_radiation'},timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json()['hourly']).rename(columns={'time':'timestamp','temperature_2m':'temperature','relative_humidity_2m':'humidity','cloud_cover':'cloud','shortwave_radiation':'radiation'})
    df.timestamp = pd.to_datetime(df.timestamp).dt.tz_localize(CFG['timezone'])
    # Open-Meteo shortwave radiation is the preceding-hour mean.
    df['radiation'] = df.radiation.shift(-1)
    df = df[df.timestamp.between(start,end)]
    if len(df)!=hours or df.isna().any().any():
        raise ValueError('Weather forecast does not cover requested hours.')
    return df
