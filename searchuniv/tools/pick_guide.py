#!/usr/bin/env python3
"""指導のポイント（guide の fit・ask・caution）がまだ無い学校を選び、書くための材料を表示する。
2026-12-20 先生の依頼「収集率が上がっていくように」：WebFetch を使わずに埋められる項目。
取得の許可が得られずページを開けない回でも進められる。

使い方（searchuniv/ で実行）:
  python3 tools/pick_guide.py [N]   cards.json の並び（主要校が先）で N 校（既定 10）の材料を JSON で出す
  python3 tools/pick_guide.py --count  まだ無い学校の数

書き方（PIPELINE.md 2e）：材料（data/ に集めたデータ）だけを根拠に、batch の guide に
{"fit": 向いている生徒像1〜2文, "ask": [面談で確認したいこと 40字以内 ×2〜3], "caution": 注意点1文（無ければ空）} を書く。
材料に無いこと（評判・就職の強さ・雰囲気など）は書かない。断定的な評価語（「おすすめ」「有利」など）は使わない。
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda n: json.load(open(os.path.join(ROOT, 'data', n + '.json'), encoding='utf-8'))


def short(v, n=160):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + '…'


def material(name, card, i):
    m = (i.get('methods') or {}).get('list') or []
    fac = [(d.get('f') or '') + ('（' + '・'.join(x if isinstance(x, str) else (x.get('n') or '') for x in d.get('d') or [])[:60] + '）' if d.get('d') else '')
           if isinstance(d, dict) else d for d in (i.get('departments') or i.get('faculties') or [])]
    return {
        'name': name, 'type': card[2] if len(card) > 2 else '', 'pref': card[3] if len(card) > 3 else '',
        'faculties': fac[:12],
        'features': card[4] if len(card) > 4 and isinstance(card[4], list) else [],
        'memo': short(i.get('memo') or '', 200),
        'difficulty': (i.get('difficulty') or {}).get('hensachi') or '',
        'kyotei': (i.get('difficulty') or {}).get('kyotei') or '',
        'methods': [short((x.get('kubun') or '') + '：' + (x.get('name') or '') + ' ' + (x.get('content') or x.get('niji') or ''), 80) for x in m[:8]],
        'methods_note': short((i.get('methods') or {}).get('summary') or (i.get('methods') or {}).get('note') or '', 200),
        'tuition': i.get('tuition') or {k: (i.get('money') or {}).get(k) for k in ('first', 'total', 'note') if (i.get('money') or {}).get(k)},
        'licenses': (i.get('licenses') or [])[:10],
        'careers': short(i.get('careers') or '', 200),
        'research': [short(x, 60) for x in (i.get('research') or [])[:5]],
        'scholar': short((i.get('scholar') or {}).get('summary') or '', 150) if isinstance(i.get('scholar'), dict) else '',
        'kyotsu': short((i.get('kyotsu') or {}).get('kamoku') or '', 60),
    }


def todo():
    g, info, cards = D('guide'), D('info'), D('cards')
    return [(c[0], c, info.get(c[0]) or {}) for c in cards if not ((g.get(c[0]) or {}).get('fit') or (g.get(c[0]) or {}).get('ask'))]


if __name__ == '__main__':
    a = sys.argv[1:]
    L = todo()
    if a[:1] == ['--count']:
        print(len(L))
    else:
        for name, c, i in L[:int(a[0]) if a else 10]:
            print(json.dumps(material(name, c, i), ensure_ascii=False))
