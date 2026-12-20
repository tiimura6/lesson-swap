#!/usr/bin/env python3
"""大学の改称を data/ に反映する（2026-12-20 先生の依頼「名前を更新して」）。

  python3 tools/rename_univ.py "<旧名>" "<新名>" "<新しい読み（ひらがな、〜だいがく）>"

- data/*.json の「キー」と「値がちょうど旧名の文字列」（cards の名前、queue の name、指導のポイントの比較相手 u など）を新名にする。
- 文章の中の旧名は、「旧名は…」（今の大学の説明）だけを新名にする。沿革など「旧名として開学」「旧名から改称」のような書き方は残す。
- 旧名は aliases.json に残す（旧名で検索しても出るように）。readings.json は新しい読みにする。
- 改称の事実は、文部科学省「大学名等の変更届出一覧」や大学公式・Kei-Net の沿革で確かめてから実行する。
"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')

FMTS = [(0, (',', ': ')), (1, (',', ': ')), (2, (',', ': ')), (None, (', ', ': ')), (None, (',', ':'))]

def walk(o, old, new):
    if isinstance(o, dict):
        return {(new if k == old else k): walk(v, old, new) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, old, new) for v in o]
    if isinstance(o, str):
        if o == old: return new
        return re.sub(re.escape(old) + r'(?=は)', new, o)
    return o

def main(old, new, reading):
    changed = []
    for f in sorted(os.listdir(D)):
        if not f.endswith('.json') or f in ('aliases.json', 'readings.json'): continue
        p = os.path.join(D, f); s = open(p, encoding='utf-8').read()
        if old not in s: continue
        o = json.loads(s)
        if f == 'cards.json' and any(c[0] == new for c in o) and any(c[0] == old for c in o): sys.exit('新名がすでに cards.json にある: ' + new)
        n = walk(o, old, new)
        if n != o:
            # 元のファイルの書き方（indent・区切り）に合わせて書き戻す
            fmt = next((c for c in FMTS if json.dumps(o, ensure_ascii=False, indent=c[0], separators=c[1]) == s.rstrip('\n')), (0, (',', ': ')))
            out = json.dumps(n, ensure_ascii=False, indent=fmt[0], separators=fmt[1])
            open(p, 'w', encoding='utf-8').write(out + ('\n' if s.endswith('\n') else ''))
            changed.append(f)
    al = json.load(open(os.path.join(D, 'aliases.json'), encoding='utf-8'))
    a = [x for x in al.pop(old, []) + al.pop(new, []) if x != new]
    if old not in a: a.insert(0, old)
    al[new] = sorted(set(a), key=a.index)
    json.dump(al, open(os.path.join(D, 'aliases.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
    rd = json.load(open(os.path.join(D, 'readings.json'), encoding='utf-8'))
    rd.pop(old, None); rd[new] = reading
    json.dump(rd, open(os.path.join(D, 'readings.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
    print('%s → %s：%s・aliases・readings' % (old, new, '・'.join(changed)))

if __name__ == '__main__':
    if len(sys.argv) != 4: sys.exit(__doc__)
    main(*sys.argv[1:])
