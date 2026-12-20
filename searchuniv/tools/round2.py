#!/usr/bin/env python3
"""2周目・3周目の台帳（2026-12-20 先生の依頼「取得に失敗した情報は次の周に回す」）。

1周目（tools/keinet_bulk.py）で Kei-Net に「掲載なし」（none）または「失敗」（err）だった項目を、
2周目では WebSearch で見つけた大学公式・Kei-Net・パスナビのページから探す。2周目で2回取れなければ 3周目＝「公表なし」として確定する。

  python3 tools/round2.py pick 8                       # 2周目で今回探す項目（空欄のまま・2周目の試行2回未満）
  python3 tools/round2.py fail "<大学名>" <項目> "<どこを見て何が無かったか>"   # 2周目で取れなかった（2回目で 3周目の候補に）
  python3 tools/round2.py na "<大学名>" <項目> "<公表していないと判断した根拠>" <根拠URL>  # 3周目：公表なしとして確定
  python3 tools/round2.py stat                         # 周ごとの残り件数

「公表なし」は info._na に入り、充足率では「確認済み」として数え、大学の画面には「公表されていない項目」として出る。
確定してよいのは、大学公式サイトで探しても載っていないと確かめたときだけ（例：共テを使わない大学の共テ科目、協定校を持たない大学）。
"""
import datetime, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
L = lambda n: json.load(open(P(n), encoding='utf-8')) if os.path.exists(P(n)) else {}
def W(n, o, **kw): json.dump(o, open(P(n), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, **kw)
TODAY = datetime.date.today().isoformat()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from keinet_bulk import missing

def pick(n):
    info, led, cards = L('info'), L('keinet_ledger'), L('cards')
    out = []
    for c in cards:  # cards.json の並び（主要校が先）
        name = c[0]; lg = led.get(name, {}); miss = set(missing(info.get(name, {})))
        na = (info.get(name) or {}).get('_na') or {}
        for f, v in lg.items():
            if f.startswith('_') or not isinstance(v, dict): continue
            if v.get('r') in ('none', 'err') and f in miss and f not in na and v.get('r2', 0) < 2:
                out.append({'name': name, 'field': f, 'keinet': v.get('r'), 'r2': v.get('r2', 0), 'note': v.get('note', '')})
    out.sort(key=lambda x: x['r2'])  # 2周目が初めての項目を先に
    for x in out[:n]: print(json.dumps(x, ensure_ascii=False))
    if not out: print('2周目の対象なし')

def fail(name, field, note):
    led = L('keinet_ledger'); v = led.setdefault(name, {}).setdefault(field, {'r': 'none', 'd': TODAY})
    v['r2'] = v.get('r2', 0) + 1; v['note'] = (v.get('note', '') + ' / %s %s' % (TODAY, note)).strip(' /')
    W('keinet_ledger', led, sort_keys=True)
    print('%s %s：2周目 %d回目の失敗%s' % (name, field, v['r2'], '→ 3周目（公表なしの確定）の候補' if v['r2'] >= 2 else ''))

def na(name, field, why, url):
    info = L('info')
    if name not in info: sys.exit('大学名が見つからない: ' + name)
    if not url.startswith('http'): sys.exit('根拠URLが必要')
    info[name].setdefault('_na', {})[field] = {'why': why, 'u': url, 'd': TODAY}
    json.dump(info, open(P('info'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
    led = L('keinet_ledger'); led.setdefault(name, {}).setdefault(field, {})['r'] = 'na'; W('keinet_ledger', led, sort_keys=True)
    print('%s %s：公表なしとして確定' % (name, field))

def stat():
    info, led = L('info'), L('keinet_ledger'); c = {}
    for name, lg in led.items():
        miss = set(missing(info.get(name, {})))
        for f, v in lg.items():
            if f.startswith('_') or not isinstance(v, dict): continue
            if v.get('r') == 'ok': k = '1周目で取得'
            elif v.get('r') == 'na': k = '公表なしで確定'
            elif f not in miss: k = '2周目で取得'
            elif v.get('r2', 0) >= 2: k = '3周目待ち（公表なしの確認）'
            else: k = '2周目待ち'
            c[k] = c.get(k, 0) + 1
    for k, v in sorted(c.items()): print('%s：%d' % (k, v))

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == 'pick': pick(int(a[1]) if len(a) > 1 else 8)
    elif a[0] == 'fail': fail(a[1], a[2], a[3] if len(a) > 3 else '')
    elif a[0] == 'na': na(a[1], a[2], a[3], a[4] if len(a) > 4 else '')
    elif a[0] == 'stat': stat()
    else: sys.exit(__doc__)
