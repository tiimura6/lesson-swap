#!/usr/bin/env python3
"""data/*.json と tools/template.html から index.html を組み立てる。
使い方: python3 tools/build.py   （リポジトリのルートで実行）"""
import json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda n: json.load(open(os.path.join(ROOT, 'data', n + '.json'), encoding='utf-8'))

# d3.geoAzimuthalEqualArea().center([138.5,35.7]).rotate([-138.5,-35.7]).scale(1700).translate([2500,-1930]) と同じ投影
LAM0, PHI0 = math.radians(138.5), math.radians(36 - 18/60)
def project(lat, lon):
    lam, phi = math.radians(lon) - LAM0, math.radians(lat)
    # 緯度方向の回転（rotate の第2成分）
    cosphi = math.cos(phi)
    x0, y0, z0 = cosphi*math.cos(lam), cosphi*math.sin(lam), math.sin(phi)
    # rotate around y-axis by -PHI0
    c, s = math.cos(PHI0), math.sin(PHI0)
    x1 = x0*c + z0*s; z1 = -x0*s + z0*c; y1 = y0
    lam1, phi1 = math.atan2(y1, x1), math.asin(max(-1, min(1, z1)))
    k = math.sqrt(2/(1+math.cos(phi1)*math.cos(lam1)))
    x = k*math.cos(phi1)*math.sin(lam1); y = k*math.sin(phi1)
    return [round(2500 + 1700*(x - CX), 1), round(-1930 - 1700*(y - CY), 1)]

def _raw(lam, phi):
    k = math.sqrt(2/(1+math.cos(phi)*math.cos(lam)))
    return k*math.cos(phi)*math.sin(lam), k*math.sin(phi)
# d3 の center は回転前の座標で生投影した点を translate に合わせる
CX, CY = _raw(math.radians(138.5), math.radians(36 - 18/60))

# ページを軽くするため、大学の詳細で開いたときに要る重いデータは別ファイルにして後から読み込む
LAZY = ('_src', 'fdiff', 'schedule', 'money', 'partners', 'sources', '_checked', 'notable', 'news', 'access', 'founded', 'students', 'methods', 'eng', 'ratios', 'qtrend', 'oc', 'subjects', 'scholar')

def licn(info, names):
    """「取得できる資格」の候補（各大学の公式・Kei-Net から集めた licenses の資格名をそろえたもの）と、大学ごとの資格名"""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from lic_names import parts, license_names
    by = {}
    for n in names:
        s = []
        for l in (info.get(n) or {}).get('licenses') or []:
            for p in parts(l):
                if p not in s: s.append(p)
        if s: by[n] = s
    return {'list': license_names({n: info[n] for n in names if n in info}), 'by': by}

# 情報充足率（2026-11-11 先生の依頼「大学検索に、すべての大学とその情報の収集率を表示」）
# 項目を足すときはここだけ直す。by は学校ごとに項目の順で '1'（集めた）/'0'（未収集）。ext は外部AI由来で公式未確認の学校。
FILL_ITEMS = [
    ('dep', '学部・学科', lambda i, g: i.get('departments') or i.get('faculties')),
    ('acc', '所在地・アクセス', lambda i, g: i.get('access')),
    ('fnd', '設立', lambda i, g: i.get('founded')),
    ('stu', '学生数', lambda i, g: i.get('students')),
    ('dif', '偏差値・共テ得点率', lambda i, g: (i.get('difficulty') or {}).get('hensachi') or (i.get('difficulty') or {}).get('kyotei')),
    ('fdf', '学部別の難易度', lambda i, g: i.get('fdiff')),
    ('kyo', '共テの科目', lambda i, g: (i.get('kyotsu') or {}).get('kamoku') or (i.get('kyotsu') or {}).get('kyoka')),
    ('met', '入試方式', lambda i, g: (i.get('methods') or {}).get('list')),
    ('sub', '学部・方式ごとの入試科目', lambda i, g: (i.get('subjects') or {}).get('rows')),
    ('sch', '入試日程', lambda i, g: (i.get('schedule') or {}).get('rows')),
    ('rat', '入試倍率', lambda i, g: i.get('ratios')),
    ('eng', '英語外部試験', lambda i, g: i.get('eng')),
    ('qtr', '出題内容', lambda i, g: i.get('qtrend')),
    ('fee', '学費', lambda i, g: i.get('money') or i.get('tuition')),
    ('scl', '奨学金', lambda i, g: i.get('scholar')),
    ('res', '研究分野・特色', lambda i, g: i.get('research')),
    ('lic', '取得できる資格', lambda i, g: i.get('licenses')),
    ('car', '主な進路', lambda i, g: i.get('careers')),
    ('oc', 'オープンキャンパス', lambda i, g: i.get('oc')),
    ('par', '海外協定校', lambda i, g: i.get('partners')),
    ('gui', '指導のポイント', lambda i, g: g.get('fit') or g.get('ask')),
    ('sto', 'ここを選ぶ理由（ストーリー）', lambda i, g: g.get('story')),
]

# 自動収集で何度か取得できなかった項目（queue.json の enrich で deferred のもの。tools/queue_fail.py）。大学の画面に「取得できなかった」と出す
NEED_LABEL = {'fees': '学部別の学費の内訳', 'schedule_dates': '入試日程（出願・試験・発表・手続・検定料）', 'schedule_general': '一般選抜の入試日程',
              'scholar': '大学独自の奨学金', 'methods': '入試方式', 'methods_gap': '入試方式（推薦・総合型など）', 'subjects': '学部・方式ごとの入試科目',
              'ratios': '入試倍率の推移', 'oc': 'オープンキャンパス', 'eng': '英語外部試験', 'partners': '海外協定校', 'licenses': '取得できる資格',
              'research': '研究分野', 'careers': '主な進路', 'departments': '学部・学科', 'kyotsu': '共通テストの科目', 'extra': '学部別難易度・入試日程・費用', 'fdiff': '学部別の難易度',
              'method_urls': '方式ごとの公式リンク', 'qtrend': '出題内容', 'verify': '外部AIデータの公式確認', 'gap_keinet': '基本情報（研究分野・資格・進路・学生数・設立・共テ科目・偏差値）', 'difficulty': '偏差値・共テ得点率', 'founded': '設立', 'students': '学生数', 'access': '所在地・アクセス'}
def noget(names):
    if not os.path.exists(os.path.join(ROOT, 'data', 'queue.json')): return {}
    q = D('queue'); out = {}
    for e in q.get('enrich', []):
        if not e.get('deferred') or e.get('name') not in names: continue
        for k in e.get('need', []):
            out.setdefault(e['name'], []).append({'k': k, 'l': NEED_LABEL.get(k, k), 'n': e.get('fails', 0), 'd': e.get('last_fail', '')})
    # 3周目で「公表なし」と確定した項目（info._na）
    info = D('info')
    for n in names:
        for k, v in ((info.get(n) or {}).get('_na') or {}).items():
            out.setdefault(n, []).append({'k': k, 'l': NEED_LABEL.get(k, k), 'na': 1, 'why': v.get('why', ''), 'd': v.get('d', ''), 'u': v.get('u', '')})
    return out

# 充足率の項目 → info のキー（3周目で「公表なし」と確定した項目＝info._na は、確認済みとして数える。tools/round2.py）
FILL_FIELD = {'dep': 'departments', 'acc': 'access', 'fnd': 'founded', 'stu': 'students', 'dif': 'difficulty', 'fdf': 'fdiff',
              'kyo': 'kyotsu', 'met': 'methods', 'sub': 'subjects', 'sch': 'schedule', 'rat': 'ratios', 'eng': 'eng', 'qtr': 'qtrend',
              'fee': 'money', 'scl': 'scholar', 'res': 'research', 'lic': 'licenses', 'car': 'careers', 'oc': 'oc', 'par': 'partners'}
def fill(info, guide, names):
    by, ext = {}, []
    for n in names:
        i, g = info.get(n) or {}, guide.get(n) or {}
        na = i.get('_na') or {}
        by[n] = ''.join('1' if (f(i, g) or FILL_FIELD.get(k) in na) else '0' for k, _, f in FILL_ITEMS)
        if i.get('_via') == 'external-ai': ext.append(n)
    return {'items': [[k, l] for k, l, _ in FILL_ITEMS], 'by': by, 'ext': ext}

def main():
    cards = D('cards'); exam = D('exam'); info = D('info'); hp = D('hp')
    read = D('readings'); alias = D('aliases'); coords = D('coords'); prefs = D('map_prefs')
    guide = D('guide') if os.path.exists(os.path.join(ROOT, 'data', 'guide.json')) else {}
    names = [c[0] for c in cards]
    # 出典の区分（一次資料優先・2026-11-25）。項目ごとに p/m/d/s/u/e を _pv に入れ、画面の各欄にバッジを出す（tools/provenance.py）
    from provenance import kinds as pv_kinds
    for n in names:
        if n in info: info[n]['_pv'] = pv_kinds(info[n], hp.get(n, ''))
    if len(set(names)) != len(names):
        dup = sorted({n for n in names if names.count(n) > 1}); sys.exit('重複: %s' % dup)
    dots = {n: project(*coords[n]) for n in names if n in coords}
    t = open(os.path.join(ROOT, 'tools', 'template.html'), encoding='utf-8').read()
    J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    rep = {
        'CARDS': ('/*CARDS*/', '/*END_CARDS*/', '[\n' + ',\n'.join(json.dumps(c, ensure_ascii=False).replace('</', '<\\/') for c in cards) + '\n]'),
        'EXAM': ('/*EXAM_DATA*/', '/*END_EXAM*/', J({n: exam[n] for n in names if n in exam})),
        'INFO': ('/*INFO_DATA*/', '/*END_INFO*/', J({n: {k: v for k, v in info[n].items() if k not in LAZY} for n in names if n in info})),
        'MAP': ('/*MAP_DATA*/', '/*END_MAP*/', J({'prefs': prefs, 'dots': dots, **{k: D('map_' + k) for k in ('rail', 'road') if os.path.exists(os.path.join(ROOT, 'data', 'map_' + k + '.json'))}})),
        'HP': ('/*HP*/', '/*END_HP*/', J({n: hp[n] for n in names if hp.get(n)})),
        'READ': ('/*READ*/', '/*END_READ*/', J({n: read[n] for n in names if n in read})),
        'ALIAS': ('/*ALIAS*/', '/*END_ALIAS*/', J(alias)),
        'LL': ('/*LL*/', '/*END_LL*/', J({n: [round(coords[n][0], 3), round(coords[n][1], 3)] for n in names if n in coords})),
        'GUIDE': ('/*GUIDE*/', '/*END_GUIDE*/', J({n: guide[n] for n in names if n in guide})),
        'TOPICS': ('/*TOPICS*/', '/*END_TOPICS*/', J([{k: v for k, v in tp.items()} for tp in D('topics')['topics']] if os.path.exists(os.path.join(ROOT, 'data', 'topics.json')) else [])),
        'LICN': ('/*LICN*/', '/*END_LICN*/', J(licn(info, names))),
        'FILL': ('/*FILL*/', '/*END_FILL*/', J(fill(info, guide, names))),
        'NOGET': ('/*NOGET*/', '/*END_NOGET*/', J(noget(set(names)))),
        'KTEST': ('/*KTEST*/', '/*END_KTEST*/', J(D('kyotsu_test') if os.path.exists(os.path.join(ROOT, 'data', 'kyotsu_test.json')) else {})),
        'BUILD': ('/*BUILD*/', '/*END_BUILD*/', J({'built': __import__('datetime').datetime.now(__import__('datetime').timezone(__import__('datetime').timedelta(hours=9))).strftime('%Y-%m-%d %H:%M'),
                  'schedule': max([v.get('_checked', {}).get('schedule', '') for v in info.values()] + ['']),
                  'diffyear': next((v['difficulty'].get('year') for v in info.values() if (v.get('difficulty') or {}).get('year')), '')})),
    }
    for k, (a, b, v) in rep.items():
        pat = re.escape(a) + r'.*?' + re.escape(b)
        if not re.search(pat, t, re.S): sys.exit('テンプレートに %s がない' % k)
        t = re.sub(pat, lambda _m: a + v + b, t, count=1, flags=re.S)
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(t)
    detail = {n: {k: info[n][k] for k in LAZY if k in info[n]} for n in names if n in info}
    detail = {n: v for n, v in detail.items() if v}
    open(os.path.join(ROOT, 'detail.json'), 'w', encoding='utf-8').write(json.dumps(detail, ensure_ascii=False, separators=(',', ':')))
    for src, dst in (('world', 'world.json'), ('map_muni', 'muni.json')):
        if os.path.exists(os.path.join(ROOT, 'data', src + '.json')):
            open(os.path.join(ROOT, dst), 'w', encoding='utf-8').write(json.dumps(D(src), ensure_ascii=False, separators=(',', ':')))
    build_module(t)
    miss = [n for n in names if n not in coords]
    print('built index.html (%dKB) + detail.json (%dKB): %d校 / 座標なし %d校 %s' % (len(t.encode())//1024, os.path.getsize(os.path.join(ROOT,'detail.json'))//1024, len(names), len(miss), miss[:10]))

# ===== 飯村システムに組み込むためのモジュール（su-module.js）=====
# index.html と同じ中身を Shadow DOM の中で動かす。CSS・ID は親ページと完全に分かれる。
THEME_IIMURA = """
:host{color-scheme:light;--bg:#f5f5f7;--panel:#fff;--ink:#1d1d1f;--muted:#6e6e73;--line:#e5e5ea;--accent:#0071e3;--accent-soft:#e8f1fc}
.su-body{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP","Meiryo",sans-serif;-webkit-font-smoothing:antialiased;background:transparent}
.su-body>header{display:none}   /* 見出しと最新ニュースは飯村システム側の帯に出す */
.su-body main,.su-body.wide main{max-width:none;margin:0;padding:0 0 24px}
.sright{top:8px}
@media (min-width:861px){ .sleft{max-height:calc(100vh - 170px)} }
.mresults:empty{display:none}
button.btn,select,input[type=search]{border-radius:10px}
.uov,#wmodal{z-index:9500}   /* 親ページの固定ヘッダーより手前に */
"""

def strip_dark(css):
    out, i = [], 0
    key = '@media (prefers-color-scheme: dark)'
    while True:
        j = css.find(key, i)
        if j < 0: out.append(css[i:]); break
        out.append(css[i:j]); k = css.index('{', j); d = 0
        while True:
            c = css[k]
            if c == '{': d += 1
            elif c == '}':
                d -= 1
                if d == 0: break
            k += 1
        i = k + 1
    return ''.join(out)

def build_module(t):
    css = t[t.index('<style>') + 7:t.index('</style>')]
    css = re.sub(r'(^|\n|\{)\s*:root\s*\{', lambda m: m.group(1) + ':host{', css)
    css = re.sub(r'(^|\n)body\{', r'\1.su-body{', css)
    css = css.replace('body.wide', '.su-body.wide').replace('body.noscroll', '.su-body.noscroll')
    html = t[t.index('<body>') + 6:t.index('<script>')]
    js = t[t.index('/*SU_APP_START*/'):t.index('/*SU_APP_END*/')]
    J = lambda o: json.dumps(o, ensure_ascii=False).replace('</', '<\\/')
    build = re.search(r'/\*BUILD\*/(.*?)/\*END_BUILD\*/', t, re.S).group(1)
    mod = """/* Searchuniv モジュール（自動生成・直接編集しない。元は tools/template.html） */
(function(){
if(window.SearchunivModule) return;
const SU_BASE_DEFAULT=(document.currentScript&&document.currentScript.src)?document.currentScript.src.replace(/[^/]*$/,""):"";
const SU_CSS=""" + J(css) + """, SU_CSS_LIGHT=""" + J(strip_dark(css)) + """, SU_HTML=""" + J(html) + """;   // 名前は SU_ で始める（window.CSS などを隠さないため）
const SU_THEMES={iimura:""" + J(THEME_IIMURA) + """};
""" + js + """
window.SearchunivModule=Object.freeze({
  apiVersion:1, build:""" + build + """,
  // host 要素の Shadow DOM に Searchuniv を作る。opts: {base, theme, view, onView(v), onError(e)}
  mount(host,opts){
    opts=opts||{}; if(host.__su) return host.__su;
    const sr=host.shadowRoot||host.attachShadow({mode:"open"});
    const th=SU_THEMES[opts.theme]||"";
    sr.innerHTML='<style>'+(th?SU_CSS_LIGHT:SU_CSS)+'</style>'+(th?'<style>'+th+'</style>':'')+'<div class="su-body">'+SU_HTML+'</div>';
    let cur=opts.view||"map"; const ls=[];
    const NAV={get:()=>cur, set:v=>{ if(v===cur) return; cur=v; ls.forEach(f=>{ try{ f(); }catch(e){ if(opts.onError) opts.onError(e); } }); if(opts.onView) try{ opts.onView(v); }catch(e){} }, listen:f=>ls.push(f)};
    const api=SU_APP(sr, sr.querySelector(".su-body"), NAV, opts.base||SU_BASE_DEFAULT);
    host.__su=api; return api;
  }
});
})();
"""
    open(os.path.join(ROOT, 'su-module.js'), 'w', encoding='utf-8').write(mod)

if __name__ == '__main__':
    main()
