#!/usr/bin/env python3
"""最新情報の定期点検（2026-12-24 先生の依頼「定期的に、すべての情報が最新のものになっているかの点検」「AIのトークンを使いすぎない」）。

AI が毎回すべてを読み直すのではなく、このスクリプト（AI を使わない）が「新しい情報が出ているはずの項目」だけを選ぶ。
  ・項目ごとの公表時期（CAL：募集要項は7月、入試結果・偏差値・OC は5月 など）を過ぎてから、まだ一度も確かめていない項目
  ・入試年度（4月で切り替え）より古い年度のままの入試情報は、30日ごとに確かめ直す（新しい年度が出るまで）
  ・「公表なし」（info._na）は 180日ごとに見直す
AI は選ばれた項目の出典を1回だけ開き、変わっていなければ `ok`（確認日だけ更新・batch 不要）、変わっていれば batch の *_replace で置き換える。

  python3 tools/freshness.py pick 4          # 今回確かめる学校と項目（主要校が先。学校ごとにまとめて出す）
  python3 tools/freshness.py ok "<大学名>" <項目,項目>   # 出典を見て変わっていなかった（確認日だけ更新）
  python3 tools/freshness.py report           # 点検待ちの件数と、この先12か月の月ごとの点検量
"""
import datetime, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
L = lambda n: json.load(open(P(n), encoding='utf-8')) if os.path.exists(P(n)) else {}
_t = os.environ.get('SU_TODAY')
TODAY = datetime.date.fromisoformat(_t) if _t else datetime.date.today()

# 項目 → (点検を始める月, 年度の見方)。点検は 4・5・7・9月の4回にまとめる（月ごとの手間を分散）。exam＝入試年度、oc＝前の年に行う OC、None＝年度は見ない
CAL = {'schedule': (7, 'exam'), 'methods': (7, 'exam'), 'subjects': (7, 'exam'), 'eng': (7, 'exam'), 'kyotsu': (7, 'exam'),
       'fdiff': (5, 'exam'), 'difficulty': (5, 'exam'), 'oc': (5, 'oc'), 'ratios': (5, None), 'money': (9, None),
       'scholar': (4, None), 'partners': (4, None), 'qtrend': (5, None), 'students': (9, None),
       'research': (4, None), 'licenses': (4, None), 'careers': (4, None), 'departments': (4, None)}
RECHECK_STALE = 30   # 古い年度のままの項目を確かめ直す間隔（日）
NA_DAYS = 180        # 「公表なし」を見直す間隔（日）
BASE = '2026-12-20'  # 確認日が記録されていない項目は、3周方式を始めたこの日に確かめたものとみなす

def cur_fy(d=None):
    d = d or TODAY
    return d.year + 1 if d.month >= 4 else d.year

def last_pub(m, d=None):
    d = d or TODAY; p = datetime.date(d.year, m, 1)
    return p if d >= p else datetime.date(d.year - 1, m, 1)

def year_of(v):
    y = re.findall(r'20\d\d', str((v or {}).get('year', ''))) if isinstance(v, dict) else []
    return int(y[0]) if y else None

def checked(i, led, f):
    src = (i.get('_src') or {}).get(f)
    s = (i.get('_checked') or {}).get(f) or (src.get('d') if isinstance(src, dict) else None) or (led.get(f) or {}).get('d') or BASE
    try: return datetime.date.fromisoformat(str(s)[:10])
    except ValueError: return datetime.date.fromisoformat(BASE)

def due(i, led, d=None):
    d = d or TODAY; out = []
    for f, (m, kind) in CAL.items():
        v = i.get(f)
        if not v: continue
        c = checked(i, led, f); y = year_of(v)
        old = y is not None and ((kind == 'exam' and y < cur_fy(d)) or (kind == 'oc' and y < cur_fy(d) - 1))
        if old and (d - c).days >= RECHECK_STALE: out.append((f, '%d年度のまま（新しい年度が出ていないか）' % y, c))
        elif c < last_pub(m, d): out.append((f, '%d月に新しい情報が出る項目（最終確認 %s）' % (m, c), c))
    for f, v in (i.get('_na') or {}).items():
        try: c = datetime.date.fromisoformat(v.get('d', BASE))
        except ValueError: c = datetime.date.fromisoformat(BASE)
        if (d - c).days >= NA_DAYS: out.append((f, '「公表なし」の見直し（%s 確定）' % c, c))
    return out

LOW = {'research', 'licenses', 'careers', 'departments', 'students', 'partners'}  # 変わりにくい項目は、ほかが無いときだけ

def pick(n):
    """学校ごとにまとめて選ぶ（募集要項1つで日程・方式・科目・英語・共テがまとめて確かめられるため）"""
    info, led, cards = L('info'), L('keinet_ledger'), L('cards'); hi, lo = [], []
    for c in cards:
        i = info.get(c[0])
        if not i: continue
        d = due(i, led.get(c[0], {}))
        if not d: continue
        src = []
        for f, _, _ in d:
            s = (i.get('_src') or {}).get(f); u = s.get('u') if isinstance(s, dict) else s
            for x in (u if isinstance(u, list) else [u] if u else []):
                if x not in src: src.append(x)
        x = {'name': c[0], 'fields': [f for f, _, _ in d], 'why': sorted({w for _, w, _ in d}), 'src': src[:3]}
        (lo if all(f in LOW for f in x['fields']) else hi).append(x)
    out = hi + lo
    for x in out[:n]: print(json.dumps(x, ensure_ascii=False))
    if not out: print('点検の対象なし')

def ok(name, fields):
    info = L('info')
    if name not in info: sys.exit('大学名が見つからない: ' + name)
    for field in fields.split(','):
        if field in (info[name].get('_na') or {}): info[name]['_na'][field]['d'] = TODAY.isoformat()
        else: info[name].setdefault('_checked', {})[field] = TODAY.isoformat()
    json.dump(info, open(P('info'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
    print('%s %s：確認日を %s に更新' % (name, fields, TODAY))

def report():
    info, led = L('info'), L('keinet_ledger'); now = {}
    for n, i in info.items():
        for f, _, _ in due(i, led.get(n, {})): now[f] = now.get(f, 0) + 1
    print('いま点検待ち：%d項目 %s' % (sum(now.values()), json.dumps(now, ensure_ascii=False)))
    # この先12か月：その月に新しく点検待ちになる学校数（学校ごとにまとめて確かめる。1回4校の目安）
    for k in range(1, 13):
        y, m = TODAY.year + (TODAY.month - 1 + k) // 12, (TODAY.month - 1 + k) % 12 + 1
        fs = [f for f, (mm, _) in CAL.items() if mm == m]
        if not fs: continue
        c = sum(1 for i in info.values() if any(i.get(f) for f in fs))
        print('%d年%d月：%s → %d校（1回4校なら約%d回＝%.1f日）' % (y, m, '・'.join(fs), c, -(-c // 4), c / 4 / 24))

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == 'pick': pick(int(a[1]) if len(a) > 1 else 8)
    elif a[0] == 'ok': ok(a[1], a[2])
    elif a[0] == 'report': report()
    else: sys.exit(__doc__)
