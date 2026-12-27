#!/usr/bin/env python3
"""収集した学校データ（batches/*.json）を data/*.json に取り込む。
使い方: python3 tools/merge_batch.py batches/2026-11-06T07.json
batch の形式は PIPELINE.md を参照。既存校は info/exam の空欄だけを埋める（上書きしない）。"""
import datetime
TODAY = datetime.date.today().isoformat()
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geocode import geocode
from check_sources import table, wrong_code
from provenance import kind_of, classify, PRIMARY_FIELDS, LABEL
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
L = lambda n: json.load(open(P(n), encoding='utf-8'))
def W(n, o): json.dump(o, open(P(n), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, separators=(',', ': '))
CATS = {'national','public','private','daigakkou','senmon','teidai','kanto','chiho','souke','march','kankan','chuken','rikou','iryo','joshi','kokusai','ibaraki'}
def empty(v): return v is None or v == '' or v == [] or v == {} or (isinstance(v, dict) and not any(v.values()))
def main(path):
    batch = json.load(open(path, encoding='utf-8'))
    cards, info, exam, hp, read, alias, coords = L('cards'), L('info'), L('exam'), L('hp'), L('readings'), L('aliases'), L('coords')
    guide = L('guide') if os.path.exists(P('guide')) else {}
    names = {c[0] for c in cards}; added = filled = 0; problems = []
    kn = table()
    for r in batch:
        n = r.get('name', '').strip()
        if not n: continue
        if n not in names:
            feats = [f for f in r.get('features', []) if f][:3]
            if r.get('cat') not in CATS or len(feats) < 2 or not r.get('memo'):
                problems.append(n + ': cat/features/memo 不足'); continue
            cards.append([n, r['cat'], r.get('type', ''), r.get('pref', ''), feats, r['memo']])
            names.add(n); added += 1
        if r.get('hp') and not hp.get(n): hp[n] = r['hp']
        if r.get('reading') and n not in read: read[n] = r['reading']
        if r.get('aliases'):
            alias[n] = sorted(set(alias.get(n, []) + [a for a in r['aliases'] if a]))
        if n not in coords:
            c = r.get('latlng') or (geocode(r.get('pref_name', ''), r.get('city', '')) if r.get('city') else None)
            if c: coords[n] = c
            else:
                caps = json.load(open(P('pref_capitals'), encoding='utf-8')) if os.path.exists(P('pref_capitals')) else {}
                pn = r.get('pref_name') or next((k for k in caps if (r.get('pref') or '').startswith(k)), '')
                if caps.get(pn):
                    coords[n] = caps[pn]; problems.append(n + ': 市区町村が不明のため県庁所在地に仮置き（要修正）')
                else:
                    problems.append(n + ': 座標なし')
        cur = info.setdefault(n, {})
        rinfo = r.get('info') or {}
        # 項目ごとの出典（一次資料優先・2026-11-25）：info._src = {"schedule": ["url", ...], ...}
        bsrc = {f: [u for u in (us if isinstance(us, list) else [us]) if isinstance(u, str) and u.startswith('http')]
                for f, us in (rinfo.get('_src') or {}).items()}
        hpn = hp.get(n, r.get('hp', ''))
        # 別の大学の Kei-Net のページを出典にした項目は取り込まない（2026-12-27。取り違えの再発防止）
        wrong = {f: w for f, us in bsrc.items() for w in [next((x for x in (wrong_code(u, n, kn) for u in us) if x), None)] if w}
        for f, w in wrong.items():
            problems.append('%s: %s の出典が %s のページのため取り込みを見送り' % (n, LABEL.get(f, f), w)); bsrc.pop(f)
        for u in [u for u in rinfo.get('sources') or [] if isinstance(u, str) and wrong_code(u, n, kn)]:
            problems.append('%s: 出典一覧の %s は %s のページのため除外（この回の値も確かめる）' % (n, u, wrong_code(u, n, kn)))
        if rinfo.get('sources'): rinfo['sources'] = [u for u in rinfo['sources'] if not (isinstance(u, str) and wrong_code(u, n, kn))]
        for k, v in rinfo.items():
            if k == '_src': continue
            if re.sub(r'_(replace|full|add)$', '', k) in wrong: continue
            if k.endswith('_replace') and not empty(v) and k[:-len('_replace')] in PRIMARY_FIELDS:
                # 大学公式で照合済みの項目を、公式の出典が無いデータで置き換えない
                base = k[:-len('_replace')]
                old_k = kind_of(cur, base, hpn)
                new_k = kind_of({base: v, '_src': {base: {'u': bsrc.get(base, [])}}}, base, hpn)
                if old_k == 'p' and new_k != 'p':
                    problems.append('%s: %s は大学公式で照合済みのため、公式の出典が無い値での置き換えを見送り' % (n, LABEL.get(base, base)))
                    bsrc.pop(base, None)
                    continue
            if k.endswith('_replace') and not empty(v):
                # 既存の値を新しい値で置き換える（例：schedule_replace で入試日程を最新版に）
                base = k[:-len('_replace')]; cur[base] = v; filled += 1; cur.setdefault('_checked', {})[base] = TODAY
                (cur.get('_src') or {}).pop(base, None)  # 置き換えた項目の出典は、この batch の _src だけにする
                continue
            if k == 'departments_full' and isinstance(v, list) and v:
                # 専攻・コースまで含めた学部・学科一覧で置き換える
                cur['departments'] = v; filled += 1; cur.setdefault('_checked', {})['departments'] = TODAY
                continue
            if k == 'methods_add' and isinstance(v, dict):
                # 既存の入試方式に足りない行を足す（同じ区分・方式名の行は新しい内容で置き換える）
                m = cur.setdefault('methods', {'list': []}); ML = m.setdefault('list', [])
                # 大学公式の url が付いた行は、公式の出典が無い行で置き換えない（決まり17）
                src_official = any(classify(u, hpn) == 'p' for u in bsrc.get('methods', []))
                for row in v.get('list') or []:
                    key = (row.get('kubun'), row.get('name'))
                    idx = next((i for i, x in enumerate(ML) if (x.get('kubun'), x.get('name')) == key), None)
                    if idx is None: ML.append(row)
                    else:
                        old = ML[idx]
                        old_p = isinstance(old.get('url'), str) and classify(old['url'], hpn) == 'p'
                        new_p = (isinstance(row.get('url'), str) and classify(row['url'], hpn) == 'p') or src_official
                        if old_p and not new_p:
                            problems.append('%s: 入試方式「%s・%s」は大学公式で照合済みのため、公式の出典が無い行での置き換えを見送り' % (n, key[0] or '', key[1] or ''))
                            continue
                        ML[idx] = row
                    filled += 1
                order = {'一般': 0, '共テ利用': 1, '推薦': 2, '総合型': 3, 'その他': 4}
                ML.sort(key=lambda x: order.get(x.get('kubun'), 9))
                for kk in ('summary', 'note', 'year'):
                    if v.get(kk): m[kk] = v[kk]
                cur.setdefault('_checked', {})['methods'] = TODAY  # 確認日も更新（無いと最新情報の再確認で同じ学校が毎回選ばれる）
                continue
            if k == 'sources':
                cur['sources'] = list(dict.fromkeys((cur.get('sources') or []) + [u for u in v if isinstance(u, str)]))
            elif empty(cur.get(k)) and not empty(v):
                cur[k] = v; filled += 1
                cur.setdefault('_checked', {})[k] = TODAY
        for f, us in bsrc.items():
            if not us: continue
            e = cur.setdefault('_src', {}).setdefault(f, {})
            e['u'] = list(dict.fromkeys(us + [u for u in e.get('u', []) if u not in us]))[:8]
            e['d'] = TODAY
            cur['sources'] = list(dict.fromkeys((cur.get('sources') or []) + us))
        if r.get('guide'):
            # 指導のポイント：空いている欄（fit・ask・caution）だけ足す（story だけ先にある学校にも入るように。2026-12-20）
            g = guide.setdefault(n, {})
            for k in ('fit', 'ask', 'caution'):
                if r['guide'].get(k) and not g.get(k): g[k] = r['guide'][k]
        if isinstance(r.get('story'), dict):
            # この大学を選ぶ理由（ストーリー）：出典つきの項目だけ残し、既存の story を置き換える（tools/STORY_SPEC.md）
            st = r['story']; isurl = lambda u: isinstance(u, str) and u.startswith('http')
            only = [o for o in st.get('only') or [] if isinstance(o, dict) and o.get('t') and isurl(o.get('src'))]
            vs = [o for o in st.get('vs') or [] if isinstance(o, dict) and o.get('u') and o.get('t') and isurl(o.get('src'))]
            for o in vs:
                if o['u'] not in names: problems.append(n + ': story.vs の相手校「' + o['u'] + '」が一覧に無い（表示はするがリンクなし）')
            dropped = len(st.get('only') or []) - len(only) + len(st.get('vs') or []) - len(vs)
            if dropped: problems.append(n + ': story の出典（src）が無い項目 %d 件を除外' % dropped)
            if st.get('summary') or only or vs:
                g = guide.setdefault(n, {})
                g['story'] = {k: v for k, v in (('summary', st.get('summary', '')), ('only', only), ('vs', vs), ('checked', TODAY)) if v}
                filled += 1
        if r.get('exam'):
            e = exam.setdefault(n, {})
            for k, v in r['exam'].items():
                if empty(e.get(k)) and not empty(v): e[k] = v
    for n, o in [('cards', cards), ('info', info), ('exam', exam), ('hp', hp), ('readings', read), ('aliases', alias), ('coords', coords), ('guide', guide)]:
        W(n, o)
    # 取り込んだ学校は「新規追加」の待ち行列から外す（他のAIで集めた学校を自動収集が二重に集めないように）
    try:
        q = L('queue'); before = len(q.get('add', []))
        q['add'] = [e for e in q.get('add', []) if e.get('name') not in names]
        if len(q['add']) != before: W('queue', q)
    except Exception: pass
    print('追加 %d校 / 既存校の空欄を %d 項目補完 / 合計 %d校' % (added, filled, len(cards)))
    for p in problems: print('  要確認:', p)
if __name__ == '__main__':
    main(sys.argv[1])
