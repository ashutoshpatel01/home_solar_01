"""Run from ml/ to configure FY 2026-27 base domestic tariff. No new dependencies."""
import argparse
import json
from pathlib import Path
from datetime import datetime

SOURCE = 'https://www.uprvunl.org/sites/default/files/Public%20Notice/Letter_No.%20276-with-all-attachment-06.07.2026.pdf'

def tariff_for(category, load):
    if load <= 0:
        raise ValueError('Contracted load must be positive.')
    if category == 'urban':
        code, fixed, rates = 'LMV-1(c)(2)', 110, [5.5, 5.5, 6, 6.5]
    else:
        code, fixed, rates = 'LMV-1(a)(2)', 90, [3.35, 3.85, 5, 5.5]
    return {'name': f'UPPCL FY 2026-27 {code} {category} non-lifeline; {load:g} kW; base charges only',
            'slabs': [{'up_to': limit, 'rate': rate} for limit, rate in zip([100,150,300,None], rates)],
            'fixed_monthly': fixed * load, 'export_rate': 0,
            'contracted_load_kw': load, 'fixed_rate_per_kw': fixed,
            'category': code, 'source': SOURCE,
            'note': 'No export credit assumed. Excludes duties, FPPAS, rebates and other adjustments.'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--category', choices=['urban','rural'], default='urban')
    p.add_argument('--load-kw', type=int, default=2, help='Contracted load in whole kW; non-lifeline only')
    args = p.parse_args()
    if args.load_kw < 2:
        p.error('This patch supports non-lifeline scenarios with contracted load >= 2 kW only.')
    path = Path(__file__).resolve().parent / 'config.json'
    cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    if cfg.get('house_id') != 'BR02' or 'tariff' not in cfg:
        p.error('Expected BR02 config.json beside this script.')
    backup = path.with_name('config.backup-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
    backup.write_bytes(path.read_bytes())
    cfg['tariff'] = tariff_for(args.category,args.load_kw)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    tmp.replace(path)
    print('Backup:', backup)
    print(json.dumps(cfg['tariff'], indent=2))
    print('Restart FastAPI to reload the configuration.')

if __name__ == '__main__':
    main()
