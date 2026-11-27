"""Persist actual adaptive training comparisons in the same SQLite database."""
import json
from datetime import datetime, timezone
from .database import connect
from .config import DB, CFG, REPORTS
from .train import train

def init(con):
    con.execute('CREATE TABLE IF NOT EXISTS retraining_history (id INTEGER PRIMARY KEY, trained_at TEXT NOT NULL UNIQUE, report TEXT NOT NULL)')

def save(con, report):
    if isinstance(report.get('old'), dict) and isinstance(report.get('candidate'), dict) and report.get('trained_at'):
        con.execute('INSERT OR IGNORE INTO retraining_history(trained_at,report) VALUES (?,?)', (report['trained_at'],json.dumps(report,allow_nan=False)))

def import_saved(con):
    for name in ('metrics.json','last_training.json'):
        p=REPORTS/name
        if p.exists():
            try: save(con,json.loads(p.read_text(encoding='utf-8-sig')))
            except (ValueError,TypeError): pass

def retrain_logged():
    con=connect()
    try:
        with con:
            init(con); import_saved(con)
        report=train(update=True)
        with con: save(con,report)
        return report
    finally: con.close()

def history():
    con=connect()
    try:
        with con:
            init(con); import_saved(con)
            rows=con.execute('SELECT id,report FROM retraining_history ORDER BY trained_at,id').fetchall()
            count,latest=con.execute('SELECT COUNT(*),MAX(timestamp) FROM readings').fetchone()
            complete=con.execute('SELECT COUNT(*) FROM readings WHERE consumption_kwh IS NOT NULL AND temperature IS NOT NULL AND humidity IS NOT NULL AND radiation IS NOT NULL').fetchone()[0]
        return {'house_id':CFG['house_id'],'database_path':str(DB.resolve()),'total_rows':count,'complete_rows':complete,'latest_timestamp':latest,'updates':[{'id':i,**json.loads(r)} for i,r in rows]}
    finally: con.close()
