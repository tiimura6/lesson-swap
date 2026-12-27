#!/usr/bin/env python3
"""2周目・3周目の台帳（2026-12-20 先生の依頼「取得に失敗した情報は次の周に回す」）。

1周目（tools/keinet_bulk.py）で Kei-Net に「掲載なし」（none）または「失敗」（err）だった項目を、
2周目では WebSearch で見つけた大学公式・Kei-Net・パスナビのページから探す。2周目で2回取れなければ 3周目＝「公表なし」として確定する。

  python3 tools/round2.py pick 8 [項目]                       # 2周目で今回探す項目（空欄のまま・2周目の試行2回未満）
  python3 tools/round2.py fail "<大学名>" <項目> "<どこを見て何が無かったか>"   # 2周目で取れなかった（2回目で 3周目の候補に）
  python3 tools/round2.py na "<大学名>" <項目> "<公表していないと判断した根拠>" <根拠URL>  # 3周目：公表なしとして確定
  python3 tools/round2.py na-auto [--dry]               # 2周目で2回見つからなかった項目をまとめて「公表を確認できず」に（半年後に見直し）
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
from keinet_bulk import missing, empty

# 2周目で Kei-Net の1周目に無かった項目も探す（2026-12-24 先生の承認「英語外部試験→海外協定校→出題内容の順で」）。並びが優先順
EXTRA = ['eng', 'partners', 'qtrend']
# 2026-12-27 先生の判断（「すすめて」）：進路指導で使う項目を先に埋める。
# 並び＝基本項目（倍率・共テ科目・入試科目・奨学金など）→英語外部試験→主要校の出題内容→主要校の海外協定校。
# 主要校以外の出題内容・海外協定校は探さない（MAJOR_ONLY）。
PRIO = {'eng': 1, 'qtrend': 2, 'partners': 3}
MAJOR_ONLY = {'qtrend', 'partners'}
MAJOR_STUDENTS = 5000  # 主要校＝国公立すべて＋学生数5,000人以上の私立＋一次資料化の優先100校（primary_ledger.json）

def majors():
    info, cards = L('info'), L('cards')
    pl = L('primary_ledger').get('priority') or []
    out = {x.get('name') for x in pl if isinstance(x, dict)}
    for c in cards:
        s = (info.get(c[0]) or {}).get('students')
        n = s.get('count') if isinstance(s, dict) else 0
        try: n = int(n or 0)
        except (TypeError, ValueError): n = 0
        if c[2] in ('国立', '公立') or n >= MAJOR_STUDENTS: out.add(c[0])
    return out
NO_AUTO = {'partners'}  # 2026-12-27 先生の了承：協定校は読み取れなくても「公表を確認できず」にせず空欄のまま
NA_DAYS = 180  # 「公表なし」は半年ごとに見直す（tools/freshness.py が拾う）

def missing2(i):
    na = i.get('_na') or {}
    return [f for f in EXTRA if empty(i.get(f)) and f not in na] + [f for f in missing(i) if f not in na]

def pick(n, field=None):
    info, led, cards = L('info'), L('keinet_ledger'), L('cards')
    out = []; mj = majors()
    for c in cards:  # cards.json の並び（主要校が先）
        name = c[0]; lg = led.get(name, {}); i = info.get(name, {})
        for f in missing2(i):
            if f in MAJOR_ONLY and name not in mj: continue  # 主要校以外の出題内容・協定校は探さない
            v = lg.get(f) if isinstance(lg.get(f), dict) else {}
            if f not in PRIO and v.get('r') not in ('none', 'err'): continue  # 1周目の項目は Kei-Net で無かったものだけ
            if v.get('r2', 0) >= 2: continue
            out.append({'name': name, 'field': f, 'keinet': v.get('r', '-'), 'r2': v.get('r2', 0), 'note': v.get('note', '')})
    if field: out = [x for x in out if x['field'] == field]
    out.sort(key=lambda x: (x['r2'], PRIO.get(x['field'], 0)))  # 2周目が初めての項目を先に、同じなら 基本項目→英語外部試験→出題内容→協定校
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

def na_auto(dry=False):
    """2周目で2回探して見つからなかった項目を「公表を確認できず」として確定する（2026-12-24 先生の方針「見つからない情報は公表無しなどに」）。
    充足率では確認済みとして数え、画面には「公表を確認できず（2回探して見つからず）」と出す。NA_DAYS 日後に freshness.py が見直しに回す。"""
    info, led = L('info'), L('keinet_ledger'); n = 0
    for name, lg in led.items():
        i = info.get(name)
        if not i: continue
        miss = set(missing2(i))
        for f, v in lg.items():
            if f.startswith('_') or not isinstance(v, dict) or f not in miss or v.get('r2', 0) < 2 or f in NO_AUTO: continue
            n += 1
            if dry: print(name, f, v.get('note', '')[-80:]); continue
            i.setdefault('_na', {})[f] = {'why': '2回探して見つからず（公表を確認できず）', 'u': '', 'd': TODAY, 'auto': 1, 'note': v.get('note', '')[-200:]}
            v['r'] = 'na'
    if not dry and n:
        json.dump(info, open(P('info'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
        W('keinet_ledger', led, sort_keys=True)
    print('公表を確認できず：%d項目%s' % (n, '（確認のみ）' if dry else 'を確定'))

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
    e = {}
    for name, i in info.items():
        for f in missing2(i):
            if f in PRIO: e[f] = e.get(f, 0) + 1
    for f in EXTRA: print('2周目の追加対象 %s の空欄：%d' % (f, e.get(f, 0)))
    mj = majors(); m = {}
    for name in mj:
        for f in missing2(info.get(name, {})):
            if f in MAJOR_ONLY: m[f] = m.get(f, 0) + 1
    print('主要校（%d校）の空欄：出題内容 %d・海外協定校 %d（主要校以外は探さない）' % (len(mj), m.get('qtrend', 0), m.get('partners', 0)))

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == 'pick': pick(int(a[1]) if len(a) > 1 else 8, a[2] if len(a) > 2 else None)
    elif a[0] == 'na-auto': na_auto('--dry' in a)
    elif a[0] == 'fail': fail(a[1], a[2], a[3] if len(a) > 3 else '')
    elif a[0] == 'na': na(a[1], a[2], a[3], a[4] if len(a) > 4 else '')
    elif a[0] == 'stat': stat()
    else: sys.exit(__doc__)
