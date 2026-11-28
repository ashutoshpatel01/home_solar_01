import json
from datetime import datetime, timezone
import joblib
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from .config import MODEL, REPORTS
from .database import load
from .features import FEATURES, make_features
from .evaluate import score

def train(update=False):
    df = load().set_index('timestamp').asfreq('h').reset_index()
    n = len(df)
    if n < 336:
        raise ValueError('Need more hourly data (at least 336 hours, preferably several months).')
    if update and MODEL.exists():
        return update_existing(df)
    a,b = int(n*.70),int(n*.85)
    x = make_features(df.iloc[:a]).dropna(subset=FEATURES+['consumption_kwh'])
    if len(x)<24:
        raise ValueError('Too few complete training feature rows.')
    models = {'previous_day':None,'linear':LinearRegression(), 'random_forest':RandomForestRegressor(n_estimators=100,min_samples_leaf=3,random_state=42,n_jobs=-1), 'gradient_boosting':HistGradientBoostingRegressor(max_iter=100,random_state=42)}
    metrics = {}
    for name, model in models.items():
        if model is not None:
            model.fit(x[FEATURES],x.consumption_kwh)
        metrics[name] = score(model,df,a,b)
        print(name,metrics[name])
    name = min(metrics,key=lambda k:metrics[k]['mae'])
    selected = models[name]
    accepted = True
    if update and MODEL.exists():
        old = joblib.load(MODEL)
        cutoff = old['data_end']
        fresh = df.index[df.timestamp > cutoff]
        if len(fresh)<24:
            raise ValueError('Need at least 24 new hours for an independent update comparison.')
        start = max(b,int(fresh[0]))
        new_score = score(selected,df,start,n)
        old_score = score(old['model'],df,start,n)
        accepted = new_score['mae'] <= old_score['mae']
        print('Update comparison:',new_score,old_score,'accepted:',accepted)
    test = score(selected,df,b,n)
    report = {'selected':name,'validation':metrics,'test':test,'accepted':accepted,'trained_at':datetime.now(timezone.utc).isoformat(),'training_rows':len(x),'data_end':df.timestamp.iloc[-1].isoformat()}
    from .model_performance import estimator_size
    report['model_bytes'] = estimator_size(selected)
    if accepted:
        bundle = {'model':selected,'name':name,'features':FEATURES,'data_end':df.timestamp.iloc[-1],'report':report}
        temp = MODEL.with_suffix('.tmp')
        joblib.dump(bundle,temp)
        temp.replace(MODEL)
        (REPORTS/'metrics.json').write_text(json.dumps(report,indent=2))
    (REPORTS/'last_training.json').write_text(json.dumps(report,indent=2))
    print(report)
    return report

def update_existing(df):
    old = joblib.load(MODEL)
    fresh = df.index[df.timestamp > old['data_end']]
    if len(fresh) < 48:
        raise ValueError('Need at least 48 new hourly slots: training plus independent evaluation.')
    first = int(fresh[0])
    # Reserve the last complete forecast day for a common comparison.
    for end in range(len(df), first + 24, -1):
        start = end - 24
        if start <= first:
            continue
        x = make_features(df.iloc[:start]).dropna(subset=FEATURES+['consumption_kwh'])
        new_rows = int((x.timestamp > old['data_end']).sum())
        if not new_rows or len(x)<24:
            continue
        try:
            old_score = score(old['model'],df,start,end)
        except ValueError:
            continue
        candidate = RandomForestRegressor(n_estimators=100,min_samples_leaf=3,random_state=42,n_jobs=-1)
        candidate.fit(x[FEATURES],x.consumption_kwh)
        new_score = score(candidate,df,start,end)
        accepted = new_score['mae'] <= old_score['mae']
        report = {'selected':'random_forest','accepted':accepted,'old':old_score,'candidate':new_score,'test':new_score,'training_rows':len(x),'new_training_rows':new_rows,'evaluation_start':df.timestamp.iloc[start].isoformat(),'trained_at':datetime.now(timezone.utc).isoformat(),'data_end':df.timestamp.iloc[-1].isoformat()}
        from .model_performance import estimator_size
        report['model_bytes'] = estimator_size(candidate)
        if accepted:
            bundle = {'model':candidate,'name':'random_forest','features':FEATURES,'data_end':df.timestamp.iloc[-1],'report':report}
            temp = MODEL.with_suffix('.tmp')
            joblib.dump(bundle,temp)
            temp.replace(MODEL)
            (REPORTS/'metrics.json').write_text(json.dumps(report,indent=2))
        (REPORTS/'last_training.json').write_text(json.dumps(report,indent=2))
        return report
    raise ValueError('No usable new training rows and independent complete 24-hour evaluation window.')

if __name__ == '__main__':
    train()
