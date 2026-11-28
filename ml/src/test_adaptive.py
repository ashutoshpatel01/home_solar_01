"""Replay actual historical readings in an isolated copy of Home-Solar."""
import shutil
import subprocess
import sys
from pathlib import Path
import pandas as pd
from src.config import ROOT
from src.database import load
from src.features import FEATURES, WEATHER, make_features


def main():
    raise SystemExit("Legacy SQLite replay disabled after PostgreSQL migration. Use an independently configured test database.")
    df = load().set_index('timestamp').asfreq('h').reset_index()
    n = len(df)
    good = df[['consumption_kwh', *WEATHER]].notna().all(axis=1)
    history = df.consumption_kwh.notna().shift(1).rolling(168).sum().eq(168)
    def windows(a, b):
        return [i for i in range(a, b-23, 24) if history.iloc[i] and good.iloc[i:i+24].all()]
    cutoff = None
    for k in range(n-48, 336, -1):
        a, b = int(k*.70), int(k*.85)
        if not windows(a,b) or not windows(b,k):
            continue
        # Hold out a complete fresh day, with some earlier fresh data to train on.
        choices = [i for i in range(k+24,n-23) if history.iloc[i] and good.iloc[i:i+24].all() and good.iloc[k:i].any()]
        if not choices:
            continue
        if len(make_features(df.iloc[:a]).dropna(subset=FEATURES+['consumption_kwh'])) < 24:
            continue
        cutoff, evaluation_start = k, choices[-1]
        break
    if cutoff is None:
        raise SystemExit('No suitable replay split found. Original project unchanged.')
    target = ROOT.parent.with_name(ROOT.parent.name + '_adaptive_test')
    if target.exists():
        raise SystemExit(f'{target} already exists. Rename it before retrying.')
    ml = target/'ml'
    ml.mkdir(parents=True)
    shutil.copytree(ROOT/'src',ml/'src',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy2(ROOT/'config.json',ml/'config.json')
    df.iloc[:cutoff].to_csv(ml/'initial.csv',index=False)
    df.iloc[cutoff:evaluation_start+24].loc[good.iloc[cutoff:evaluation_start+24]].to_csv(ml/'new_readings.csv',index=False)
    def run(*args):
        subprocess.run([sys.executable,*args],cwd=ml,check=True)
    run('-c', "import pandas as pd; from src.database import store; from src.etl import timestamps; d=pd.read_csv('initial.csv'); d.timestamp=timestamps(d.timestamp); store(d)")
    run('-m','src.train')
    run('-c', "from src.update_model import append_readings; print('Added:',append_readings('new_readings.csv'))")
    # Fit on all available data preceding the independent fresh evaluation day.
    run('-c', f"from src.replay_update import replay; replay({evaluation_start})")
    print('Replay results:',ml/'reports'/'adaptive_replay.json')
    print('Original project unchanged.')

if __name__ == '__main__':
    main()
