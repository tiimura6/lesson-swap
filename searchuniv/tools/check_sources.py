#!/usr/bin/env python3
"""出典の取り違えの点検（2026-12-27 先生の依頼「点検」）。通信も AI も使わず、登録データだけで調べる。

きっかけ：新潟国際情報大学に湘南医療大学、新潟医療福祉大学に開志専門職大学の Kei-Net のページが出典として入り、
別の大学の偏差値・倍率・入試科目が載っていた。Kei-Net のコードを推測して隣の番号を使ったのが原因。

調べること：
  1. Kei-Net の出典 URL・queue のコードが、その大学のコードか（data/keinet_codes.json と照合）
  2. パスナビ・マナビジョンの同じ番号が、2つ以上の大学に登録されていないか
story.vs（他校との比較）は相手校のページを出典にするので対象外。

  python3 tools/check_sources.py      問題があれば一覧を出し、終了コード 1
"""
import collections, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
L = lambda n: json.load(open(P(n), encoding='utf-8'))
KEINET = re.compile(r'search\.keinet\.ne\.jp/(?:outline/[a-z_]+/)?(\d{4})(?!\d)')
OTHERS = {'パスナビ': re.compile(r'passnavi\.[a-z.]+/univ/(\d{4})(?!\d)'),
          'マナビジョン': re.compile(r'manabi\.benesse\.ne\.jp/daigaku/school/(\d{4})(?!\d)')}
# 1つの番号に3キャンパスがまとまっている学校（国際工科専門職大学）
SHARED_OK = {'東京国際工科専門職大学', '名古屋国際工科専門職大学', '大阪国際工科専門職大学'}

def table():
    """Kei-Net のコード → この一覧での登録名（複数のことがある）"""
    return {c: v['u'] for c, v in L('keinet_codes')['codes'].items()}

def code_of():
    """登録名 → Kei-Net のコード"""
    return {u: c for c, us in table().items() for u in us}

def wrong_code(url, name, tbl):
    """url が、ほかの大学の Kei-Net のページなら相手の登録名を返す（表に無いコードは判定しない）"""
    m = KEINET.search(url or '')
    if not m or m.group(1) not in tbl or name in tbl[m.group(1)]: return None
    return '・'.join(tbl[m.group(1)])

def strings(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            if (path, k) == ('story', 'vs'): continue
            yield from strings(v, k)
    elif isinstance(o, list):
        for v in o: yield from strings(v, path)
    elif isinstance(o, str): yield o

def run():
    tbl = table(); bad = []; use = {k: collections.defaultdict(set) for k in OTHERS}
    unknown = set(); guide = L('guide')
    for n, rec in L('info').items():
        for s in list(strings(rec)) + list(strings(guide.get(n, {}))):
            for u in re.findall(r'https?://[^\s"\'）]+', s):
                w = wrong_code(u, n, tbl)
                if w: bad.append('%s: Kei-Net の出典が %s のページ（%s）' % (n, w, u))
                m = KEINET.search(u)
                if m and m.group(1) not in tbl: unknown.add('%s（%s）' % (n, m.group(1)))
                for k, rx in OTHERS.items():
                    m = rx.search(u)
                    if m: use[k][m.group(1)].add(n)
    for sec, rows in L('queue').items():
        for e in rows if isinstance(rows, list) else []:
            c = str(e.get('keinet') or '') if isinstance(e, dict) else ''
            if c in tbl and e.get('name') not in tbl[c]:
                bad.append('%s: queue の %s の Kei-Net コード %s は %s' % (e.get('name'), sec, c, '・'.join(tbl[c])))
    for k, d in use.items():
        for c, ns in sorted(d.items()):
            if len(ns) > 1 and not ns <= SHARED_OK: bad.append('%s %s が複数の大学に登録：%s' % (k, c, '・'.join(sorted(ns))))
    return sorted(set(bad)), sorted(unknown)

if __name__ == '__main__':
    bad, unknown = run()
    for b in bad: print('NG  ' + b)
    if unknown: print('参考：Kei-Net の一覧で確認できていないコード ' + '、'.join(unknown))
    print('出典の取り違え %d件' % len(bad))
    sys.exit(1 if bad else 0)
