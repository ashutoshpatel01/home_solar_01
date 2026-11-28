import pandas as pd
import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from src.config import CFG, MODEL
from src.database import load, connect, database_label
from src.predict import predict
from src.weather import forecast
from src.solar import energy_balance
from src.bill import estimate_monthly
from src.train import train
from src.update_model import COLUMNS
from src.database import store
from src.etl import timestamps
from threading import Lock

app = FastAPI(title='Home-Solar ML API')
update_lock = Lock()

class Prediction(BaseModel):
    house_id: str = 'BR02'
    forecast_hours: int = Field(24,ge=1,le=168)
    panel_capacity_kw: float = Field(3,ge=0,le=100)
    performance_ratio: float = Field(.8,gt=0,le=1)
    mode: str = 'historical'
    start: str | None = None

class Bill(BaseModel):
    consumption_kwh: float = Field(ge=0)
    grid_kwh: float = Field(ge=0)
    export_kwh: float = Field(0,ge=0)

class Reading(BaseModel):
    timestamp: str
    consumption_kwh: float = Field(ge=0)
    temperature: float
    humidity: float = Field(ge=0,le=100)
    cloud: float | None = Field(None,ge=0,le=100)
    radiation: float = Field(ge=0)

@app.get('/health')
def health():
    with connect() as con:
        con.execute('SELECT 1 FROM readings LIMIT 1')
    return {'status':'running','model_ready':MODEL.exists(),'house_id':CFG['house_id'],'database_engine':'PostgreSQL','database_path':database_label()}

from src.model_performance import performance

@app.get('/model/performance')
def model_performance():
    with update_lock:
        if not MODEL.exists():
            raise HTTPException(404,'Train model first.')
        return performance()

@app.get('/model/info')
def info():
    if not MODEL.exists():
        raise HTTPException(404,'Train model first.')
    return joblib.load(MODEL)['report']

@app.post('/predict')
def prediction(req: Prediction):
    try:
        if req.house_id != CFG['house_id']:
            raise ValueError('Only BR02 is supported.')
        df = load()
        if df.empty:
            raise ValueError('Run ETL first.')
        if req.mode == 'historical':
            if not req.start:
                raise ValueError('Specify historical start timestamp.')
            start = timestamps(pd.Series([req.start])).iloc[0]
            future = df[df.timestamp >= start].head(req.forecast_hours).drop(columns='consumption_kwh')
            if len(future)!=req.forecast_hours or future.timestamp.iloc[0]!=start:
                raise ValueError('Historical weather window unavailable.')
        elif req.mode == 'live':
            start = df.timestamp.max()+pd.Timedelta(hours=1)
            now = pd.Timestamp.now(tz=CFG['timezone']).floor('h')
            if start != now:
                raise ValueError('Live prediction requires readings through the last completed hour. Use historical mode for old datasets.')
            future = forecast(start,req.forecast_hours)
        else:
            raise ValueError('mode must be historical or live.')
        history = df[df.timestamp < start]
        result = energy_balance(predict(history,future),req.panel_capacity_kw,req.performance_ratio)
        cols = ['consumption_kwh','solar_kwh','grid_kwh','export_kwh','self_use_kwh']
        totals = result[cols].sum().round(4).to_dict()
        result.timestamp = result.timestamp.map(lambda t:t.isoformat())
        return {'house_id':req.house_id,'mode':req.mode,'totals':totals,'hourly':result.round(5).astype(object).where(pd.notna(result), None).to_dict('records')}
    except (ValueError,FileNotFoundError) as e:
        raise HTTPException(400,str(e)) from e

@app.post('/bill')
def bill(req: Bill):
    if req.grid_kwh > req.consumption_kwh:
        raise HTTPException(400,'Grid import exceeds consumption.')
    return estimate_monthly(req.consumption_kwh,req.grid_kwh,req.export_kwh)

@app.post('/readings')
def readings(rows: list[Reading]):
    with update_lock:
        try:
            if not rows:
                raise ValueError('No readings provided.')
            df = pd.DataFrame([r.model_dump() for r in rows],columns=COLUMNS)
            df.timestamp = timestamps(df.timestamp)
            old = load()
            if df.timestamp.duplicated().any() or (df.timestamp != df.timestamp.dt.floor('h')).any() or (not old.empty and df.timestamp.min()<=old.timestamp.max()):
                raise ValueError('Readings must be unique hourly timestamps after existing data.')
            store(df, append_only=True)
            return {'added':len(df)}
        except ValueError as e:
            raise HTTPException(400,str(e)) from e

@app.post('/retrain')
def retrain():
    with update_lock:
        try:
            return retrain_logged()
        except ValueError as e:
            raise HTTPException(400,str(e)) from e


# Two-file raw upload; reuse the existing update lock.
from src.raw_upload import process_raw

class RawUploadRequest(BaseModel):
    electricity_csv: str
    weather_csv: str
    commit: bool = False

@app.post('/readings/raw')
def raw_readings(req: RawUploadRequest):
    with update_lock:
        try:
            return process_raw(req.electricity_csv, req.weather_csv, req.commit)
        except (ValueError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from exc

from src.retrain_history import retrain_logged, history as retraining_history

@app.get("/model/history")
def model_history():
    with update_lock:
        return retraining_history()

from src.large_upload import register as register_large_uploads
register_large_uploads(app, update_lock)
