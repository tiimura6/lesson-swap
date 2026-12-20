#!/usr/bin/env python3
"""空欄を優先して enrich を選ぶ（2026-11-20 先生の方針「収集率を早く上げる」）。

使い方（searchuniv/ で実行）:
  python3 tools/pick_enrich.py --gaps      Kei-Net でまとめて埋まる空欄がある学校を enrich の先頭に積む（need: gap_keinet）。
                                           あわせて、収集率の低い項目（学部別難易度・入試倍率・英語外部試験・OC）が空の学校を、
                                           項目ごとに有効な件数が FILL_TOPUP 件になるまで積み足す（2026-12-20 先生の依頼「収集率が上がっていくように」）
  python3 tools/pick_enrich.py [N]         今回処理する enrich を最大 N 件（既定 8）選んで表示する（キューは変えない）
  python3 tools/pick_enrich.py --stats     段（tier）ごとの件数を表示

選ぶ順番（deferred は使わない。各段の中は cards.json の並び＝主要校が先）:
  段0  gap_keinet（Kei-Net の大学トップ・学部・資格・進路・共テ科目・ボーダーの各ページで、
       研究分野・学生数・設立・取得できる資格・主な進路・共テの科目・偏差値のうち空いている欄をまとめて埋める）
  段1  need の対象の欄が data/info.json でまだ空の項目（奨学金・OC・協定校・学部別難易度・英語外部試験・倍率・入試方式・入試科目など）
  段2  それ以外（すでにある欄の手直し：方式ごとの公式リンク、倍率を5年分に延ばす、methods_gap、外部AIの確認、学費内訳など）
  ※ 入試科目（subjects）は行数が多いため1回2校まで。段2は段0・段1が無くなったときだけ。
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
D = lambda n: json.load(open(P(n), encoding='utf-8'))

# gap_keinet で埋める欄（build.py の FILL_ITEMS と同じ判定）
GAP_FIELDS = {
    'research': lambda i: i.get('research'),
    'students': lambda i: i.get('students'),
    'founded': lambda i: i.get('founded'),
    'licenses': lambda i: i.get('licenses'),
    'careers': lambda i: i.get('careers'),
    'kyotsu': lambda i: (i.get('kyotsu') or {}).get('kamoku') or (i.get('kyotsu') or {}).get('kyoka'),
    'difficulty': lambda i: (i.get('difficulty') or {}).get('hensachi') or (i.get('difficulty') or {}).get('kyotei'),
}
# need → その need が埋める欄（空なら段1）
NEED_FIELD = {
    'scholar': lambda i: i.get('scholar'), 'oc': lambda i: i.get('oc'), 'partners': lambda i: i.get('partners'),
    'extra': lambda i: i.get('fdiff'), 'fdiff': lambda i: i.get('fdiff'), 'eng': lambda i: i.get('eng'), 'ratios': lambda i: i.get('ratios'),
    'methods': lambda i: (i.get('methods') or {}).get('list'), 'subjects': lambda i: (i.get('subjects') or {}).get('rows'),
    'qtrend': lambda i: i.get('qtrend'), 'licenses': lambda i: i.get('licenses'), 'research': lambda i: i.get('research'),
    'careers': lambda i: i.get('careers'), 'kyotsu': GAP_FIELDS['kyotsu'], 'departments': lambda i: i.get('departments') or i.get('faculties'),
    'fees': lambda i: i.get('money') or i.get('tuition'), 'schedule_dates': lambda i: (i.get('schedule') or {}).get('rows'),
    'schedule_general': lambda i: (i.get('schedule') or {}).get('rows'),
}


def keinet_code(i):
    for s in i.get('sources') or []:
        m = re.search(r'search\.keinet\.ne\.jp/(?:outline/department/)?(\d{4})', s)
        if m:
            return m.group(1)
    return ''


def order():
    return {c[0]: k for k, c in enumerate(D('cards'))}


def tier(e, info):
    need = e.get('need', [])
    if 'gap_keinet' in need:
        return 0
    i = info.get(e['name']) or {}
    if any(n in NEED_FIELD and not NEED_FIELD[n](i) for n in need):
        return 1
    return 2


def add_gaps():
    q = D('queue'); info = D('info'); od = order()
    have = {e['name'] for e in q['enrich'] if 'gap_keinet' in e.get('need', [])}
    have |= {d['name'] for d in q['done'] if isinstance(d, dict) and 'gap_keinet' in d.get('need', [])}
    new = []
    for name in sorted(info, key=lambda n: od.get(n, 9999)):
        if name in have:
            continue
        i = info[name] or {}
        miss = [k for k, f in GAP_FIELDS.items() if not f(i)]
        if miss:
            e = {'name': name, 'need': ['gap_keinet'], 'fields': miss}
            k = keinet_code(i)
            if k:
                e['keinet'] = k
            new.append(e)
    q['enrich'] = new + q['enrich']
    added = add_fill(q, info, od)
    json.dump(q, open(P('queue'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('gap_keinet を %d校 積みました（既存 %d校）' % (len(new), len(have)))
    print('収集率の低い項目を積み足し：' + '・'.join('%s %d校' % (k, v) for k, v in added.items()))


# 収集率の低い項目のうち、1校1〜2回の WebFetch で埋まるもの（PIPELINE.md「集め方」）。左ほど優先（1回で取れる順）
FILL_NEEDS = ['fdiff', 'ratios', 'eng', 'oc']
FILL_TOPUP = 15
NO_FILL = {'fdiff': {'daigakkou'}, 'eng': {'daigakkou'}}  # 大学校は Kei-Net のボーダー・英語外部試験の対象外


def cats():
    return {c[0]: c[1] for c in D('cards')}


def add_fill(q, info, od):
    """項目ごとに、まだ空で有効な（deferred でない）enrich が FILL_TOPUP 件になるまで足す。
    その項目をすでに積んだ学校（enrich・done とも、deferred を含む）は積み直さない。"""
    added = {}; cat = cats()
    for need in FILL_NEEDS:
        f = NEED_FIELD[need]
        tried = {e['name'] for e in q['enrich'] if need in e.get('need', [])}
        tried |= {d['name'] for d in q['done'] if isinstance(d, dict) and need in d.get('need', [])}
        active = sum(1 for e in q['enrich'] if need in e.get('need', []) and not e.get('deferred') and not f(info.get(e['name']) or {}))
        new = []
        for name in sorted(info, key=lambda n: (cat.get(n) in ('daigakkou', 'senmon'), od.get(n, 9999))):  # 大学校・専門職大学は後
            if active + len(new) >= FILL_TOPUP: break
            if name in tried or name not in od or f(info[name] or {}) or cat.get(name) in NO_FILL.get(need, ()): continue
            e = {'name': name, 'need': [need]}
            k = keinet_code(info[name] or {})
            if k: e['keinet'] = k
            new.append(e)
        q['enrich'] = q['enrich'] + new
        added[need] = len(new)
    return added


def ranked():
    q = D('queue'); info = D('info'); od = order()
    L = [e for e in q['enrich'] if not e.get('deferred')]
    return sorted(L, key=lambda e: (tier(e, info), od.get(e['name'], 9999))), info


def fill_rate():
    import build
    cards, guide = D('cards'), (D('guide') if os.path.exists(os.path.join(ROOT, 'data', 'guide.json')) else {})
    names = [c[0] for c in cards]; f = build.fill(D('info'), guide, names)
    return 100 * sum(v.count('1') for v in f['by'].values()) / max(1, len(names) * len(f['items']))


def pick(n):
    L, info = ranked()
    out, subj = [], 0
    t01 = any(tier(e, info) < 2 for e in L)
    for e in L:
        t = tier(e, info)
        if t == 2 and (t01 or fill_rate() < 85):
            break  # 2026-12-20〜 充足率85%までは段2（埋まっている欄の手直し）を選ばない
        if 'subjects' in e.get('need', []):
            if subj >= 2:
                continue
            subj += 1
        out.append((t, e))
        if len(out) >= n:
            break
    for t, e in out:
        print('段%d' % t, json.dumps(e, ensure_ascii=False))


def stats():
    from collections import Counter
    L, info = ranked()
    print(Counter('段%d' % tier(e, info) for e in L))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--gaps']:
        add_gaps()
    elif a[:1] == ['--stats']:
        stats()
    else:
        pick(int(a[0]) if a else 8)
