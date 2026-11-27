import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from .predict import recursive

def score(model, df, start, stop):
    actual, predicted = [], []
    for i in range(start, stop-23, 24):
        history = df.iloc[max(0,i-168):i]
        future = df.iloc[i:i+24]
        if future.consumption_kwh.isna().any():
            continue
        try:
            pred = recursive(model, history, future)
        except ValueError:
            continue
        actual.extend(future.consumption_kwh.tolist())
        predicted.extend(pred.consumption_kwh.tolist())
    if not actual:
        raise ValueError('No complete 24-hour evaluation windows. More clean historical data needed.')
    return {'mae':float(mean_absolute_error(actual,predicted)), 'rmse':float(np.sqrt(mean_squared_error(actual,predicted))), 'r2':float(r2_score(actual,predicted)), 'hours':len(actual)}

if __name__ == '__main__':
    from .config import REPORTS
    print((REPORTS/'metrics.json').read_text())
