#!/usr/bin/env python3
"""学部一覧の古さ・欠けを見つける（通信なし。2026-12-27 先生の依頼「古い学部一覧を直す」）。
学部別難易度（fdiff。Kei-Net の最新年度）にある学部が、学部・学科の一覧（departments）に無い学校を出す。
出た学校は大学公式の募集要項で 2027年度などの最新の学部・学科を確かめ、batch の departments_full と faculties_replace で直す。
使い方: python3 tools/check_faculties.py"""
import json, os, re, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 学部ではない募集単位（大学全体・文理の一括募集など）
NOT_FAC = re.compile('総合入試|一括入試|総合選抜|科類|アクティブラーナーズ')

def key(t):
    """「工（広島）学部」「工学部」を同じ学部とみなす（template.html の sameFac と同じ考え方。夜間・第二部は別）"""
    t = re.sub(r'（(?![^）]*(?:部|夜間|フレックス))[^）]*）', '', t or '')
    return re.sub(r'[()\s]|学部', '', unicodedata.normalize('NFKC', t))

def main():
    info = json.load(open(os.path.join(ROOT, 'data', 'info.json'), encoding='utf-8'))
    bad = 0
    for n, v in info.items():
        rows = (v.get('fdiff') or {}).get('rows') or []
        have = {key(d.get('f')) for d in v.get('departments') or []}
        miss = sorted({r['f'] for r in rows if r.get('f') and not NOT_FAC.search(r['f'])
                       and not any(key(r['f']).startswith(h) for h in have if h)})
        if miss: bad += 1; print('%s: 一覧に無い学部 %s' % (n, '・'.join(miss)))
    print('学部一覧の欠けの疑い %d校' % bad)
if __name__ == '__main__': main()
