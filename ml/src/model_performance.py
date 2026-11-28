import io
import math
import joblib
import pandas as pd
import numpy as np
from .config import MODEL
from .database import load
from .predict import recursive
from .retrain_history import history
from sklearn.metrics import mean_absolute_error, mean_squared_error

def estimator_size(model):
    if model is None:
        return 0
    buf = io.BytesIO()
    joblib.dump(model, buf, compress=0)
    return buf.tell()

def evaluation_rows(bundle, df):
    report = bundle['report']
    cutoff = pd.Timestamp(bundle['data_end'])
    df = df.loc[df.timestamp <= cutoff].set_index('timestamp').asfreq('h').reset_index()
    if report.get('evaluation_start'):
        start = int(df.timestamp.searchsorted(pd.Timestamp(report['evaluation_start'])))
        stop = min(start + 24, len(df))
    else:
        start, stop = int(len(df)*.85), len(df)
    rows = []
    for i in range(start, stop-23, 24):
        future = df.iloc[i:i+24]
        if future.consumption_kwh.isna().any():
            continue
        try:
            pred = recursive(bundle['model'], df.iloc[max(0,i-168):i], future)
        except ValueError:
            continue
        for a,p in zip(future.itertuples(),pred.itertuples()):
            rows.append(dict(timestamp=a.timestamp.isoformat(), actual=float(a.consumption_kwh), predicted=float(p.consumption_kwh), absolute_error=abs(float(a.consumption_kwh-p.consumption_kwh)), radiation=float(a.radiation)))
    saved = report.get('test') or {}
    if not rows or len(rows)!=saved.get('hours'):
        return [], 'Could not reconstruct the saved evaluation window exactly.'
    a=[r['actual'] for r in rows]; p=[r['predicted'] for r in rows]
    if not (math.isclose(mean_absolute_error(a,p),saved['mae'],rel_tol=1e-5,abs_tol=1e-7) and math.isclose(math.sqrt(mean_squared_error(a,p)),saved['rmse'],rel_tol=1e-5,abs_tol=1e-7)):
        return [], 'Recomputed metrics differ from saved metrics; comparison withheld.'
    return rows, None

def performance():
    bundle=joblib.load(MODEL)
    report=bundle['report']
    rows,warning=evaluation_rows(bundle,load())
    h=history()
    return dict(rows=rows, warning=warning, report=report, active_model_bytes=estimator_size(bundle['model']), updates=h['updates'], total_rows=h['total_rows'], complete_rows=h['complete_rows'])
