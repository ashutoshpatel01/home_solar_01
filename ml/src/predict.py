import numpy as np
import pandas as pd
import joblib
from .config import MODEL
from .features import FEATURES, WEATHER, make_features

def recursive(model, history, future):
    history = history.sort_values('timestamp').tail(168).copy()
    future = future.sort_values('timestamp').copy()
    combined = pd.concat([history, future.assign(consumption_kwh=np.nan)], ignore_index=True)
    if len(history) < 168 or combined.timestamp.duplicated().any() or not combined.timestamp.diff().iloc[1:].eq(pd.Timedelta(hours=1)).all():
        raise ValueError('Forecast requires 168 consecutive historical hours immediately before future weather.')
    if history.consumption_kwh.isna().any() or future[WEATHER].isna().any().any():
        raise ValueError('Missing recent consumption or future weather.')
    values = []
    for i in range(len(history),len(combined)):
        row = make_features(combined.iloc[:i+1]).iloc[[-1]]
        value = max(0.0, float(row.lag_24.iloc[0] if model is None else model.predict(row[FEATURES])[0]))
        combined.loc[i,'consumption_kwh'] = value
        values.append(value)
    return future.assign(consumption_kwh=values)

def predict(history, future):
    bundle = joblib.load(MODEL)
    return recursive(bundle['model'],history,future)
