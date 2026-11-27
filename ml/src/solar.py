import numpy as np

def energy_balance(df, capacity_kwp, performance_ratio=0.8):
    if not 0 <= capacity_kwp <= 100 or not 0 < performance_ratio <= 1:
        raise ValueError('Invalid solar capacity or performance ratio.')
    df = df.copy()
    if df.radiation.isna().any():
        raise ValueError('Missing solar irradiance.')
    df['solar_kwh'] = capacity_kwp * df.radiation.clip(lower=0)/1000 * performance_ratio
    df['grid_kwh'] = (df.consumption_kwh-df.solar_kwh).clip(lower=0)
    df['export_kwh'] = (df.solar_kwh-df.consumption_kwh).clip(lower=0)
    df['self_use_kwh'] = np.minimum(df.consumption_kwh,df.solar_kwh)
    return df
