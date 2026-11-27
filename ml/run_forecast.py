import argparse
import json
import calendar
from pathlib import Path
import pandas as pd
from main import Prediction, prediction
from src.bill import estimate_monthly
from src.config import REPORTS

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run BR02 forecast without starting the API.')
    parser.add_argument('--start', help='Historical interval-start timestamp, in Asia/Kolkata')
    parser.add_argument('--mode', choices=['historical','live'], default='historical')
    parser.add_argument('--hours', type=int, default=24)
    parser.add_argument('--capacity', type=float, default=3)
    parser.add_argument('--performance-ratio', type=float, default=.8)
    parser.add_argument('--scenario-days', type=int, choices=range(28,32), help='Optional monthly scenario assuming forecast pattern repeats')
    args = parser.parse_args()
    result = prediction(Prediction(start=args.start, mode=args.mode, forecast_hours=args.hours, panel_capacity_kw=args.capacity, performance_ratio=args.performance_ratio))
    if args.scenario_days:
        if args.hours % 24:
            raise ValueError('Monthly scenario requires a whole number of forecast days.')
        factor = args.scenario_days*24/args.hours
        t = result['totals']
        result['monthly_scenario'] = estimate_monthly(t['consumption_kwh']*factor,t['grid_kwh']*factor,t['export_kwh']*factor)
        result['monthly_scenario']['assumption'] = f'Forecast average day repeated for {args.scenario_days} days; not a true monthly forecast.'
    pd.DataFrame(result['hourly']).to_csv(REPORTS/'forecast.csv',index=False)
    (REPORTS/'forecast.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='hourly'},indent=2))
