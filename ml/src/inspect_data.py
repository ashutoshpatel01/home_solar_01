import pandas as pd
from .config import ROOT, CFG

def read_table(path):
    path = ROOT / path
    return pd.read_excel(path) if path.suffix.lower() in ('.xlsx', '.xlsm') else pd.read_csv(path)

def main():
    for key in ['electricity_file', 'weather_file']:
        df = read_table(CFG[key])
        print('\n', key, df.shape)
        print(df.head().to_string(index=False))
        print(pd.DataFrame({'dtype': df.dtypes, 'missing': df.isna().sum()}))
        print('Duplicate rows:', df.duplicated().sum())
        print(df.describe(include='all').to_string())

if __name__ == '__main__':
    main()
