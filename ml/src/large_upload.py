"""Local-development streaming CSV upload endpoints."""
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel
from .config import ROOT
from .database import database_label
from .raw_upload import process_raw

router = APIRouter()
STAGING = ROOT / 'data' / 'upload_staging'
MAX_BYTES = 1024 * 1024 * 1024  # per file

def folder(token):
    if not re.fullmatch(r'[0-9a-f]{32}', token):
        raise HTTPException(400, 'Invalid upload ID')
    p = STAGING / token
    if not p.is_dir():
        raise HTTPException(404, 'Upload expired; select files again')
    return p

@router.post('/readings/large/session')
def session():
    STAGING.mkdir(parents=True, exist_ok=True)
    for p in STAGING.iterdir():
        if p.is_dir() and re.fullmatch(r'[0-9a-f]{32}', p.name) and time.time()-p.stat().st_mtime > 86400:
            shutil.rmtree(p, ignore_errors=True)
    token = uuid.uuid4().hex
    (STAGING / token).mkdir()
    return {'token': token}

@router.put('/readings/large/{token}/{kind}')
async def upload(token: str, kind: str, request: Request):
    if kind not in ('electricity', 'weather'):
        raise HTTPException(400, 'Invalid file type')
    p = folder(token)
    target = p / (kind + '.csv')
    temp = p / (kind + '.' + uuid.uuid4().hex + '.part')
    count = 0
    try:
        with temp.open('wb') as f:
            async for chunk in request.stream():
                count += len(chunk)
                if count > MAX_BYTES:
                    raise HTTPException(413, 'Each CSV must be at most 1 GiB')
                f.write(chunk)
        if not count:
            raise HTTPException(400, 'Empty CSV')
        os.replace(temp, target)
        os.utime(p, None)
    finally:
        temp.unlink(missing_ok=True)
    return {'bytes': count, 'kind': kind}

class ProcessRequest(BaseModel):
    token: str
    commit: bool = False

def register(app, update_lock):
    @router.post('/readings/large/process')
    def process(req: ProcessRequest):
        with update_lock:
            p = folder(req.token)
            e, w = p/'electricity.csv', p/'weather.csv'
            if not e.is_file() or not w.is_file():
                raise HTTPException(400, 'Upload both CSV files first')
            try:
                result = process_raw(e, w, req.commit)
            except (ValueError, KeyError, UnicodeError) as exc:
                raise HTTPException(400, str(exc)) from exc
            result['database_path'] = database_label()
            os.utime(p, None)
            if req.commit:
                shutil.rmtree(p, ignore_errors=True)
            return result
    app.include_router(router)
