import json
import joblib
from sklearn.base import clone
from sklearn.ensemble import RandomForestRegressor
from .config import MODEL, REPORTS
from .database import load
from .features import FEATURES, make_features
from .evaluate import score


def replay(start):
    df = load().set_index('timestamp').asfreq('h').reset_index()
    old = joblib.load(MODEL)
    x = make_features(df.iloc[:start]).dropna(subset=FEATURES+['consumption_kwh'])
    fresh = int((x.timestamp > old['data_end']).sum())
    if not fresh:
        raise ValueError('No usable new training rows.')
    candidate = clone(old['model']) if old['model'] is not None else RandomForestRegressor(n_estimators=100,min_samples_leaf=3,random_state=42,n_jobs=-1)
    candidate.fit(x[FEATURES],x.consumption_kwh)
    previous = score(old['model'],df,start,start+24)
    updated = score(candidate,df,start,start+24)
    accepted = updated['mae'] <= previous['mae']
    result = {'new_training_rows':fresh,'training_rows':len(x),'evaluation_start':df.timestamp.iloc[start].isoformat(),'old':previous,'candidate':updated,'accepted':accepted}
    if accepted:
        old.update(model=candidate,name=type(candidate).__name__,data_end=df.timestamp.iloc[-1],report=result)
        joblib.dump(old,MODEL)
    (REPORTS/'adaptive_replay.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
