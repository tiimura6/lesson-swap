#!/usr/bin/env python3
"""Kei-Net 一括取得（1周目）。2026-12-20 先生の依頼「充足率をもっと効率よく上げる」。

WebFetch を使わず、シェルから Kei-Net（search.keinet.ne.jp）を直接読み、空欄の項目だけを埋める batch を作る。
- 読むのは「その学校でまだ空の項目」に必要なページだけ。1.5秒に1回まで（robots.txt は全ページ許可）。
- 取れた値は batch の info に入れ、出典 URL を _src に入れる（画面では「大学公式で未確認」と出る。一次資料化は 2d で行う）。
- 試した結果は data/keinet_ledger.json に残す（ok＝取れた／none＝Kei-Net に掲載なし／err＝通信・読み取りの失敗）。
  none と err は 2周目（WebSearch・大学公式）の対象になる。同じ学校・項目は ledger にあれば読み直さない（--retry-err で err だけ読み直す）。
- 研究分野（research）は Kei-Net の「概要・特色」を data/keinet_material.json に保存するだけ（文章は 2f で自分の言葉にまとめる）。

使い方:
  python3 tools/keinet_bulk.py --limit 120 --out batches/<UTC日時>_keinet.json   # 1回分（目安 120校・約15分）
  python3 tools/keinet_bulk.py --dry                                              # 対象の件数だけ表示
"""
import argparse, datetime, gzip, json, os, re, sys, time, unicodedata, urllib.request
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
P = lambda n: os.path.join(ROOT, 'data', n + '.json')
L = lambda n: json.load(open(P(n), encoding='utf-8'))
BASE = 'https://search.keinet.ne.jp'
CACHE = '/tmp/keinet_cache'
UA = 'Mozilla/5.0 (compatible; Searchuniv-school-guidance/1.0; +https://github.com/tiimura6/lesson-swap)'
TODAY = datetime.date.today().isoformat()
WAIT = 1.5

# 項目 → 読むページ
PAGES = {
    'fdiff': 'general/border_rate', 'difficulty': 'general/border_rate',
    'ratios': 'general/exam_result',
    'founded': '',
    'students': 'outline/department', 'research': 'outline/department',
    'licenses': 'outline/licential',
    'careers': 'outline/admission_employment',
    'oc': 'outline/opencampus',
    'scholar': 'outline/scholarship',
    'subjects': 'general/exam_subject', 'kyotsu': 'general/exam_subject',
}

def empty(v):
    return v is None or v == '' or v == [] or v == {} or (isinstance(v, dict) and not any(v.values()))

def missing(i):
    """その学校でまだ空の項目（build.py の FILL_ITEMS と同じ判定）"""
    out = []
    d = i.get('difficulty') or {}
    if not (d.get('hensachi') or d.get('kyotei')): out.append('difficulty')
    for k in ('fdiff', 'ratios', 'founded', 'students', 'research', 'licenses', 'careers', 'oc', 'scholar'):
        if empty(i.get(k)): out.append(k)
    if empty((i.get('subjects') or {}).get('rows')): out.append('subjects')
    ky = i.get('kyotsu') or {}
    if not (ky.get('kamoku') or ky.get('kyoka')): out.append('kyotsu')
    return out

def codes():
    """大学名 → Kei-Net の4桁コード。一覧で大学名を確かめた data/keinet_codes.json を最優先にし、
    無い学校だけ queue の keinet・info の出典 URL から拾う（別の大学と分かっているコードは使わない。2026-12-27）"""
    from check_sources import code_of, table
    m = code_of(); known = table()
    q = L('queue')
    for sec in ('enrich', 'done', 'add'):
        for e in q.get(sec, []):
            if isinstance(e, dict) and e.get('keinet') and e.get('name') and str(e['keinet']) not in known:
                m.setdefault(e['name'], str(e['keinet']))
    for n, i in L('info').items():
        if n in m: continue
        c = re.findall(r'search\.keinet\.ne\.jp/(?:outline/department/)?(\d{4})(?:[/"\'\s]|$)', json.dumps(i, ensure_ascii=False))
        c = [x for x in c if x not in known]
        if c: m[n] = max(set(c), key=c.count)
    return m

def same_univ(code, name, title):
    """ページのタイトルの大学名が、登録名（または一覧で確かめた Kei-Net の表記・別名）と同じか"""
    z = lambda t: re.sub(r'\s|（.*?）|\(.*?\)', '', unicodedata.normalize('NFKC', t or '')).replace('大學', '大学').replace('藝', '芸').replace('鷗', '鴎')
    e = L('keinet_codes')['codes'].get(code) or {}
    ok = {name} | set(L('aliases').get(name, [])) | ({e['kn']} if name in e.get('u', []) else set())
    t = z(title)
    return any(t == z(x) or t.startswith(z(x) + '/') or t.startswith(z(x) + '-') for x in ok if z(x))

_last = [0.0]
def get(code, page):
    path = '/%s/%s' % (code, page) if page else '/%s' % code
    url = BASE + path
    fn = os.path.join(CACHE, re.sub(r'\W', '_', path) + '.html.gz')
    if os.path.exists(fn) and time.time() - os.path.getmtime(fn) < 7 * 86400:
        return url, gzip.open(fn, 'rt', encoding='utf-8').read()
    wait = WAIT - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status != 200: raise IOError('HTTP %s' % r.status)
        html = r.read().decode('utf-8', 'ignore')
    os.makedirs(CACHE, exist_ok=True)
    with gzip.open(fn, 'wt', encoding='utf-8') as f: f.write(html)
    return url, html

def T(el): return re.sub(r'\s+', ' ', el.get_text(' ', strip=True)).strip() if el else ''
def Z(s): return (s or '').replace('％', '%').replace('～', '〜').strip()
def main_of(html):
    s = BeautifulSoup(html, 'lxml')
    return s.find('main') or s.body or s

def fac_of(tbl):
    """表の前にある学部名（アコーディオンの見出し）"""
    dt = tbl.find_previous('dt', class_=re.compile('trigger'))
    if dt:
        p = dt.find('p', class_='kn-txt')
        return T(p or dt)
    h = tbl.find_previous(['h3', 'h4'])
    return T(h)

# ---------- 各ページの読み取り ----------
def p_border(html):
    m = main_of(html); txt = T(m)
    y = re.search(r'※\s*(20\d\d)年度入試', txt)
    year = (y.group(1) + '年度入試用') if y else ''
    rows = []
    for tb in m.find_all('table'):
        hs = [T(th) for th in tb.find_all('th')]
        if not any('ボーダー' in h for h in hs): continue
        f = fac_of(tb)
        for tr in tb.select('tbody tr'):
            td = [T(x) for x in tr.find_all('td')]
            if len(td) < 4: continue
            g = lambda v: '' if v in ('-', '－', '') else Z(v)
            rows.append({'f': f, 'd': td[0], 'm': td[1], 'hen': g(td[3]), 'kt': g(td[2])})
    fd = {'year': year, 'rows': rows} if rows else None
    dif = None
    h = re.search(r'偏差値\s*([0-9.]+|BF)(?:\s*[～〜]\s*([0-9.]+))?', txt)
    k = re.search(r'得点率は\s*(\d+)[％%](?:\s*[～〜]\s*(\d+)[％%])?', txt)
    if h or k:
        dif = {'hensachi': (h.group(1) + ('〜' + h.group(2) if h.group(2) else '')) if h else None,
               'kyotei': (k.group(1) + '%' + ('〜' + k.group(2) + '%' if k.group(2) else '')) if k else None,
               'year': year}
    return {'fdiff': fd, 'difficulty': dif}

def p_result(html):
    m = main_of(html); rows = []
    for tb in m.find_all('table'):
        hs = [T(th) for th in tb.select('thead th')]
        if '倍率' not in ''.join(hs) or '年度' not in ''.join(hs): continue
        cap = T(tb.find('caption'))
        if not cap:
            prev = tb.find_previous(['h4', 'h5', 'p', 'dt'])
            cap = T(prev)[:40]
        f = fac_of(tb)
        ci = next((i for i, h in enumerate(hs) if '倍率' in h), None)
        y = {}
        for tr in tb.select('tbody tr'):
            td = [T(x) for x in tr.find_all('td')]
            if ci is None or len(td) <= ci or not re.match(r'20\d\d', td[0]): continue
            try: y[td[0][:4]] = float(td[ci])
            except ValueError: pass
        if not y: continue
        kubun = '共テ利用' if '共テ' in cap else '一般'
        cap = cap.replace('／', ' ')
        unit = (f + ' ' + cap).strip() if f and not cap.startswith(f) else cap
        rows.append({'kubun': kubun, 'unit': unit, 'y': dict(sorted(y.items()))})
    if not rows: return {'ratios': None}
    return {'ratios': {'kind': '倍率（Kei-Net掲載値）', 'rows': rows[:120],
                       'note': '河合塾Kei-Netの一般選抜入試結果より。倍率は受験者÷合格者（受験者の掲載がない方式は志願者÷合格者）'}}

def p_top(html):
    m = main_of(html)
    a = m.find(id='link03') or m.find(string=re.compile('沿革'))
    dl = a.find_next('dl') if a else None
    if not dl: return {'founded': None}
    dt, dd = dl.find('dt'), dl.find('dd')
    if not dt or not re.search(r'\d{4}年', T(dt)): return {'founded': None}
    s = T(dt) + ' ' + T(dd)
    return {'founded': s[:80] + ('…' if len(s) > 80 else '')}

def p_dept(html):
    m = main_of(html); txt = T(m); out = {'students': None, 'research_material': None}
    y = re.search(r'学生数\s*※\s*(20\d\d)年度', txt)
    for tb in m.find_all('table'):
        if '学生数' not in T(tb.find('thead')): continue
        tot = 0
        for tr in tb.select('tbody tr'):
            td = tr.find_all('td')
            if len(td) < 2: continue
            n = re.match(r'([\d,]+)', T(td[1]))
            if n: tot += int(n.group(1).replace(',', ''))
        if tot: out['students'] = {'count': tot, 'year': int(y.group(1)) if y else None}
    h = next((x for x in m.find_all(['h2', 'h3']) if '概要・特色' in T(x)), None)
    if h:
        sec = h.find_parent('section')
        mat = T(sec).split('概要・特色', 1)[-1] if sec else ''
        if not mat:
            parts = []
            for sib in h.find_next_siblings():
                if sib.name in ('h2',): break
                parts.append(T(sib))
            mat = ' '.join(parts)
        if len(mat) > 80: out['research_material'] = mat.strip()[:5000]
    return out

def p_lic(html):
    m = main_of(html); by = {}; depts = []
    for tb in m.find_all('table'):
        if '取得可能資格' not in T(tb.find('thead')): continue
        for tr in tb.select('tbody tr'):
            td = tr.find_all('td')
            if len(td) < 2: continue
            d = T(td[0]); depts.append(d)
            for l in re.split(r'\s*、\s*', T(td[1])):
                l = l.strip()
                if l: by.setdefault(l, []).append(d)
    if not by: return {'licenses': None}
    out = []
    for l, ds in by.items():
        if len(ds) >= len(depts): out.append(l)
        elif len(ds) <= 3: out.append('%s（%s）' % (l, '・'.join(ds)))
        else: out.append('%s（%sなど%d学科）' % (l, '・'.join(ds[:2]), len(ds)))
    return {'licenses': out}

def p_career(html):
    m = main_of(html); txt = T(m)
    y = re.search(r'※\s*(20\d\d)年度卒業者', txt)
    rows = []
    for tb in m.find_all('table'):
        hs = T(tb.find('thead'))
        if '卒業者' not in hs or '就職者' not in hs: continue
        f = fac_of(tb)
        for tr in tb.select('tbody tr'):
            td = [T(x) for x in tr.find_all('td')]
            pct = re.search(r'進学者：([\d.]+)％\s*就職者：([\d.]+)％', ' '.join(td))
            g = re.match(r'([\d,]+)', td[1] if len(td) > 1 else '')
            if not pct or not g: continue
            name = td[0] if not re.match(r'^[\d,]+$', td[0]) else f
            if re.match(r'^[\d,]+$', td[0]):  # 学科名の無い学部（例 芸術専門学群）
                g = re.match(r'([\d,]+)', td[0])
            rows.append((name or f, int(g.group(1).replace(',', '')), float(pct.group(1)), float(pct.group(2))))
    if not rows: return {'careers': None}
    tot = sum(r[1] for r in rows)
    if tot == 0: return {'careers': None}
    sh = sum(r[1] * r[2] for r in rows) / tot; jo = sum(r[1] * r[3] for r in rows) / tot
    big = [r for r in rows if r[1] >= 10] or rows
    s = '%s卒業者（%d人）の進路は、就職%.0f%%・進学%.0f%%。' % (y.group(1) + '年度' if y else '', tot, jo, sh)
    if len(big) >= 2:
        hj = max(big, key=lambda r: r[3]); hs = max(big, key=lambda r: r[2])
        s += '就職の割合が高いのは%s（%.0f%%）' % (hj[0], hj[3])
        if hs[2] >= 20 and hs[0] != hj[0]: s += '、進学の割合が高いのは%s（%.0f%%）' % (hs[0], hs[2])
        s += '。'
    return {'careers': s + '（河合塾Kei-Net掲載の大学ポートレート等の集計より）'}

def p_oc(html):
    m = main_of(html); txt = T(m)
    y = re.search(r'※\s*(20\d\d)年実施分', txt); yr = y.group(1) if y else ''
    evs = []; cur = None
    for tb in m.find_all('table'):
        d = {}
        for tr in tb.find_all('tr'):
            th, td = tr.find('th'), tr.find('td')
            if th and td:
                for br in td.find_all('br'): br.replace_with('\n')
                d[T(th)] = td.get_text().strip()
        if '学部' in d and '実施日' in d:
            cur = d; evs.append(d)
        elif cur is not None and ('備考' in d or '事前申込' in d):
            cur.update(d)
    out = []
    for e in evs:
        venue = re.sub(r'\s+', ' ', e.get('会場', '')).replace('MAP', '').strip()
        note = '対象：%s' % re.sub(r'\s+', ' ', e['学部'])
        if venue: note += '。会場：' + venue
        if e.get('事前申込'): note += '。事前申込：' + re.sub(r'\s+', ' ', e['事前申込'])
        if e.get('備考'): note += '。' + re.sub(r'\s+', ' ', e['備考'])
        typ = 'オンライン' if 'オンライン' in venue and 'キャンパス' not in venue else '来場型'
        for line in [x.strip() for x in e['実施日'].split('\n') if x.strip()]:
            ds = re.sub(r'\([^)]*\)', '', line).replace('～', '〜').replace(' ', '')
            date = ('%s/%s' % (yr, ds)) if yr and re.match(r'\d', ds) else ds
            out.append({'date': date, 'type': typ, 'title': 'オープンキャンパス', 'note': note[:300]})
    if not out: return {'oc': None}
    return {'oc': {'year': (yr + '年度') if yr else '', 'events': out[:40],
                   'note': '河合塾Kei-Net掲載（%s年実施分）。次年度の日程は大学公式サイトで確認' % yr if yr else '河合塾Kei-Net掲載'}}

def p_sch(html, url):
    m = main_of(html); txt = T(m)
    y = re.search(r'※\s*(20\d\d)年度実施情報', txt)
    rows = []; cur = None
    for tb in m.find_all('table'):
        d = {}
        for tr in tb.find_all('tr'):
            th, td = tr.find('th'), tr.find('td')
            if th and td: d[T(th)] = td
        if '奨学金名' in d:
            td = d['奨学金名']; lab = T(td.find('i'))
            cur = {'name': T(td.find('span')) or T(td).replace(lab, '').strip(), 'kind': lab or '', 'target': '全学部',
                   'amount': '', 'timing': '', 'cond': '', 'url': url}
            rows.append(cur)
        if cur is None: continue
        for k, td in d.items():
            v = T(td)
            if k.startswith(('給付額', '貸与額', '減免額', '支給額')): cur['amount'] = v[:200]
            elif k.startswith(('給付期間', '貸与期間', '支給期間')): cur['timing'] = v[:100]
            elif k.startswith('採用条件'): cur['cond'] = (v[:240] + ' ' + cur['cond']).strip()
            elif k.startswith('採用人員'): cur['cond'] = (cur['cond'] + ' 採用人員：' + v[:60]).strip()
            elif k.startswith('対象学年'): cur['timing'] = (cur['timing'] + ' 対象：' + v[:60]).strip()
    rows = [r for r in rows if r['name']]
    if not rows: return {'scholar': None}
    return {'scholar': {'year': (y.group(1) + '年度') if y else '', 'rows': rows[:30],
                        'note': '河合塾Kei-Net掲載（旺文社作成データ）。最新は大学公式サイトで確認'}}


# ---------- 入試科目（2026-12-20 追加）----------
KY = {'外国語': '英語', '英語': '英語', '数学': '数学', '国語': '国語', '理科': '理科', '地歴・公民': '地歴公民',
      '情報Ⅰ': '情報', '情報': '情報', '小論文': '小論文', '総合問題': '総合問題', '面接': '面接', '実技': '実技',
      '調査書': '調査書', '本人記載書類': '書類', 'その他': 'その他'}
KT6 = ('英語', '数学', '国語', '理科', '地歴公民', '情報')
def _subj_table(tb):
    """入試科目の表1つ → ([(教科, 配点文字列)], 満点, R, L)"""
    full = ''; groups = {}; order = []; cur = None; R = L = None; left = 0
    for tr in tb.find_all('tr'):
        ths = tr.find_all('th'); tds = tr.find_all('td')
        if ths and T(ths[0]) == '満点':
            full = T(tds[0]) if tds else ''; continue
        if ths and T(ths[0]).startswith('英語資格'): continue
        first = T(ths[0]) if ths else ''
        if first in KY and (left <= 0 or ths[0].get('rowspan')):
            cur = KY[first]; left = int(ths[0].get('rowspan') or 1)
            if cur not in groups: groups[cur] = {'used': False, 'pt': ''}; order.append(cur)
        if cur is None: continue
        left -= 1
        g = groups[cur]
        mark = ''.join(T(x) for x in tr.select('span.ff-msp-gothic'))
        if re.search(r'[●○◇]', mark): g['used'] = True
        if cur in ('面接', '小論文', '総合問題', '実技', '調査書', '書類', 'その他', '情報') and not mark:
            # 印の欄が無い行は、文字の入った td（配点や「○」以外の記載）で判断
            txt = ' '.join(T(x) for x in tds).strip()
            if txt and txt not in ('-',): g['used'] = True
        sub = T(ths[-1]) if ths else ''
        if sub == '科目数' or sub.endswith('範囲'): continue
        for td in tds:
            mm = re.match(r'[（(]?\d+[）)]?', T(td))
            v = mm.group(0) if mm else ''
            if v:
                if td.get('rowspan') or len(tds) == 1 or td is tds[-1]:
                    if not g['pt']: g['pt'] = v
                if cur == '英語' and sub == 'R' and R is None and not td.get('rowspan'): R = int(v)
                if cur == '英語' and sub == 'L' and L is None and not td.get('rowspan'): L = int(re.sub(r'\D', '', v))
    used = [(k, groups[k]['pt']) for k in order if groups[k]['used'] or (groups[k]['pt'] and groups[k]['pt'] not in ('0',))]
    used = [(k, p) for k, p in used if k != 'その他' or p]
    return used, full, R, L

def _fmt(used):
    out, sel = [], []
    for k, p in used:
        if p.startswith(('（', '(')): sel.append((k, re.sub(r'\D', '', p)))
        else: out.append(k + p)
    if sel: out.append('/'.join(k for k, _ in sel) + 'から選択' + sel[0][1])
    return '・'.join(out)

def _count(used, full):
    """必須の教科（英数国理地公情）と、選択で受ける教科の数"""
    req = [(k, int(re.sub(r'\D', '', p) or 0)) for k, p in used if k in KT6 and not p.startswith(('（', '('))]
    sel = [(k, int(re.sub(r'\D', '', p) or 0)) for k, p in used if k in KT6 and p.startswith(('（', '('))]
    ns = 0
    if sel:
        sp = sel[0][1]; f = int(re.sub(r'\D', '', full) or 0)
        ns = max(1, min(len(sel), round((f - sum(x for _, x in req)) / sp))) if sp and f else 1
    return {k for k, _ in req}, (ns, {k for k, _ in sel})

def p_subject(html):
    m = main_of(html); txt = T(m)
    y = re.search(r'※\s*(20\d\d)年度入試', txt); year = (y.group(1) + '年度入試') if y else ''
    rows = {}; rl = []
    for tb in m.find_all('table'):
        if not any(T(th) == '満点' for th in tb.find_all('th')): continue
        title = tb.find_previous('dt', class_='title'); sub = tb.find_previous('dt', class_='sub_area'); dep = tb.find_previous('dt', class_='dep_area')
        sec = tb.find_previous('p', class_=re.compile('-h5'))
        key = (T(dep), T(sub) if sub and dep and sub.find_previous('dt', class_='dep_area') is dep else '', T(title))
        r = rows.setdefault(key, {'kt': None, 'ind': None})
        used, full, R, L = _subj_table(tb)
        if sec and '共通テスト' in T(sec):
            r['kt'] = (used, full)
            if R and L:
                import math
                g = math.gcd(R, L); rl.append('%d:%d' % (R // g, L // g))
        else:
            r['ind'] = (used, full)
    out = []; kyo = []
    for (f, d, t), r in rows.items():
        name = re.sub(r'（募集人員[^）]*）', '', t).strip()
        kubun = '共テ利用' if ('共テ' in name or '共通テスト' in name or (r['kt'] and not (r['ind'] and r['ind'][0]))) else '一般'
        kt = ''; ind = ''; req = set(); sels = []
        if r['kt'] and r['kt'][0]:
            rq, (ns, sc) = _count(*r['kt']); req |= rq; sels.append((ns, sc)); kyo.append(len(rq) + ns)
            kt = '%d教科 %s（%s）' % (len(rq) + ns, r['kt'][1], _fmt(r['kt'][0]))
        if r['ind'] and r['ind'][0]:
            rq, (ns, sc) = _count(*r['ind']); req |= rq; sels.append((ns, sc))
            ind = '個別 %s：%s' % (r['ind'][1], _fmt(r['ind'][0]))
        nsel = max([ns for ns, sc in sels if sc - req] or [0])
        n = list(req) + [None] * nsel
        if not (kt or ind): continue
        out.append({'f': (f + (' ' + d if d else '')).strip(), 'kubun': kubun, 'name': name, 'n': len(n),
                    'subj': ind or '共通テストのみ', 'kt': kt, 'eng': '', 'note': ''})
    res = {'subjects': None, 'kyotsu': None}
    if out:
        res['subjects'] = {'year': year, 'rows': out[:60],
                           'note': '河合塾Kei-Netの入試科目の表から作成（大学公式で未確認）。n は共テと個別試験を合わせて受ける教科数の目安（英語・数学・国語・理科・地歴公民・情報。選択は選ぶ数で数える）。「から選択」は教科の中から選ぶもの。'}
    if kyo:
        lo, hi = min(kyo), max(kyo)
        rls = sorted(set(rl), key=rl.count, reverse=True)
        res['kyotsu'] = {'kamoku': ('%d教科' % lo) if lo == hi else '%d〜%d教科（方式・学部による）' % (lo, hi), 'kyoka': [lo, hi],
                         'rl': rls[:2], 'rl_text': ('英語R:L=' + '・'.join(rls[:2])) if rls else '', 'note': '河合塾Kei-Netの入試科目の表から作成', 'year': year}
    return res

PARSE = {'general/border_rate': p_border, 'general/exam_result': p_result, '': p_top,
         'outline/department': p_dept, 'outline/licential': p_lic, 'outline/admission_employment': p_career,
         'outline/opencampus': p_oc, 'general/exam_subject': p_subject}

def run(limit, out, dry, retry_err, only):
    info, cards = L('info'), L('cards')
    led = L('keinet_ledger') if os.path.exists(P('keinet_ledger')) else {}
    mat = L('keinet_material') if os.path.exists(P('keinet_material')) else {}
    cm = codes(); names = [c[0] for c in cards]
    todo = []
    for n in names:
        if n not in cm: continue
        lg = led.get(n, {})
        need = [f for f in missing(info.get(n, {})) if (not only or f in only) and
                (f not in lg or (retry_err and lg[f].get('r') == 'err'))]
        if need: todo.append((n, need))
    nocode = sum(1 for n in names if n not in cm)
    print('対象 %d校（項目 %d）・Kei-Netコード不明 %d校' % (len(todo), sum(len(x[1]) for x in todo), nocode))
    if dry: return
    batch = []; stat = {}; t0 = time.time()
    for n, need in todo[:limit]:
        code = cm[n]; rinfo = {'_src': {}}; got = {}
        pages = sorted({PAGES[f] for f in need}, key=lambda p: list(PAGES.values()).index(p))
        for pg in pages:
            fs = [f for f in need if PAGES[f] == pg]
            try:
                url, html = get(code, pg)
                # ページの大学名はタイトルで照合する。本文に名前や先頭2文字があるだけでは、同じ県の別の大学でも通ってしまう（2026-12-27）
                tt = re.search(r'<title>\s*([^|｜<]+)', html); tt = tt.group(1).strip() if tt else ''
                if not same_univ(code, n, tt):
                    raise ValueError('ページの大学名が一致しない（コード %s・%s）' % (code, tt or '大学名なし'))
                res = p_sch(html, url) if pg == 'outline/scholarship' else PARSE[pg](html)
                if res.get('research_material'): mat[n] = {'d': TODAY, 'u': url, 'research': res['research_material']}
                for f in fs:
                    if f == 'research':
                        r = 'ok' if res.get('research_material') else 'none'
                    else:
                        v = res.get(f); r = 'ok' if not empty(v) else 'none'
                        if r == 'ok': rinfo[f] = v; rinfo['_src'][f] = [url]
                    got[f] = r
            except Exception as e:
                for f in fs: got[f] = 'err'
                led.setdefault(n, {})['_err'] = '%s %s: %s' % (TODAY, pg, str(e)[:120])
        for f, r in got.items():
            led.setdefault(n, {})[f] = {'r': r, 'd': TODAY}
            stat[(f, r)] = stat.get((f, r), 0) + 1
        if len(rinfo) > 1: batch.append({'name': n, 'info': rinfo})
    if out:
        json.dump(batch, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(led, open(P('keinet_ledger'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    json.dump(mat, open(P('keinet_material'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    print('処理 %d校・batch %d校・%.0f秒' % (min(limit, len(todo)), len(batch), time.time() - t0))
    for f in sorted({k[0] for k in stat}):
        print('  %-10s 取得 %d / 掲載なし %d / 失敗 %d' % (f, stat.get((f, 'ok'), 0), stat.get((f, 'none'), 0), stat.get((f, 'err'), 0)))

if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--limit', type=int, default=120)
    a.add_argument('--out', default='')
    a.add_argument('--dry', action='store_true')
    a.add_argument('--retry-err', action='store_true')
    a.add_argument('--only', default='', help='項目をカンマ区切りで（例 fdiff,ratios）')
    x = a.parse_args()
    run(x.limit, x.out, x.dry, x.retry_err, set(filter(None, x.only.split(','))))
