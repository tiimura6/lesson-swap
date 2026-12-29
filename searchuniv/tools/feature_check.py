#!/usr/bin/env python3
"""先生から依頼された改良点が、いまも動いているかをまとめて確かめる（smoke_test.py より詳しい機能確認）。
使い方: cd searchuniv && python3 tools/feature_check.py   （飯村システム側の確認は ../index.html を使う）"""
import os, sys, json, threading, http.server, functools, socketserver
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # searchuniv/
TOP = os.path.dirname(HERE)                                           # lesson-swap/
res = []
def ck(group, name, ok, note=''):
    res.append((group, name, bool(ok), note)); print(('OK  ' if ok else 'NG  ') + group + '｜' + name + ('（' + str(note) + '）' if note != '' else ''))

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Q, directory=TOP)); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = 'http://127.0.0.1:%d/' % port
chrome = next((p for p in ('/usr/bin/google-chrome', '/usr/bin/chromium') if os.path.exists(p)), None)
tpl = open(os.path.join(HERE, 'tools', 'template.html'), encoding='utf-8').read()
pipe = open(os.path.join(HERE, 'PIPELINE.md'), encoding='utf-8').read()

with sync_playwright() as p:
    b = p.chromium.launch(**({'executable_path': chrome} if chrome else {}), args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    J = pg.evaluate
    pg.goto(U + 'searchuniv/index.html'); pg.wait_for_function('document.querySelector("#updline").textContent.length>0'); pg.wait_for_timeout(2500)
    def search(q):
        J('(q)=>{const e=document.getElementById("mq"); e.value=q; document.getElementById("mgo").click()}', q); pg.wait_for_timeout(350)
        return J('document.querySelectorAll(".ritem").length')

    G = '検索・地図'
    J('(()=>{const s=document.getElementById("f-kyoka"); s.value="le3"; s.dispatchEvent(new Event("change"))})()'); pg.wait_for_timeout(400)
    ck(G, '共テ教科数の絞り込みは学部・方式ごとに表示（勘違い防止）', J('document.querySelectorAll("#mresults .ritem .kyf").length') == J('document.querySelectorAll("#mresults .ritem").length') > 0 and J('document.querySelectorAll(".ritem .kypart").length') > 0)
    J('(()=>{const s=document.getElementById("f-kyoka"); s.value=""; s.dispatchEvent(new Event("change"))})()'); pg.wait_for_timeout(300)
    ck(G, '設置区分のチェックが最初から全部オン', J('[...document.querySelectorAll(".fk")].every(e=>e.checked)'), J('document.querySelectorAll(".fk").length'))
    ck(G, '共テ教科数・R:L・系統・入試方式・英語外部試験の絞り込み', all(J('!!document.getElementById("%s")' % i) for i in ('f-kyoka', 'f-rl', 'f-kei', 'f-meth', 'f-eng')))
    n = search('獣医'); vis = J('[...document.querySelectorAll("#jmap .dot")].filter(c=>getComputedStyle(c).display!=="none").length')
    ck(G, '「獣医」で関係する大学だけ・地図も同じ数だけ表示', 5 <= n <= 30 and vis == n, '%d件・地図%d点' % (n, vis))
    # 2026-12-29 先生の依頼「検索ウィンドウは一つに。ほかの検索方法はまとめるかチェックに」
    ck(G, '検索の入力窓は1つだけ（項目ごとの入力欄・「何で探すか」は窓に統合）', J('document.querySelectorAll("#v-map .stop input[type=search]").length') == 1 and not J('!!document.getElementById("mby")||!!document.getElementById("q-learn")'))
    def xs(q='', ticks=(), **kw):
        J('([q,kw,tk])=>{document.getElementById("mreset").click(); for(const id in kw) document.getElementById(id).value=kw[id]; tk.forEach(v=>document.querySelector(\'.fo[value="\'+v+\'"]\').checked=true); document.getElementById("mq").value=q; document.getElementById("mgo").click()}', [q, {k.replace('_','-'):v for k,v in kw.items()}, list(ticks)]); pg.wait_for_timeout(300)
        return J('document.querySelectorAll("#mresults .ritem").length'), J('document.getElementById("mresults").innerText')
    chips = lambda: J('document.getElementById("schip-l").innerText')
    n1, t1 = xs('法曹'); n2, t2 = xs('獣医師 関東'); n3, _ = xs('看護学科', q_area='茨城'); n4, _ = xs('心理学')
    ck(G, '窓だけで学部・学科／学問／将来の職業／地域を探せる', n1 > 30 and '理学療法' not in t1 and 3 <= n2 <= 10 and '医学部 医学科' not in t2 and 1 <= n3 <= 10 and n4 > 20, '法曹%d・獣医師×関東%d・看護学科×茨城%d・心理学%d' % (n1, n2, n3, n4))
    hv = lambda: [v for v in J('[...document.querySelectorAll("#mresults > *")].slice(0,[...document.querySelectorAll("#mresults > *")].findIndex(e=>e.classList.contains("rdiv"))>>>0).map(r=>{const m=r.textContent.match(/偏差値([0-9.]+)/); return m?+m[1]:null})') if v is not None]
    ck(G, '一覧は最初から偏差値の高い順', J('document.getElementById("msort").value') == 'hd')
    n5, t5 = xs('海の生き物'); h5 = hv()
    ck(G, '学びたい内容（文章）で探せる・偏差値の高い順', 5 <= n5 <= 80 and ('海洋' in t5 or '水産' in t5) and h5 == sorted(h5, reverse=True), '海の生き物%d件' % n5)
    n6, t6 = xs('保育士免許'); n6b, t6b = xs('保育士'); ck(G, '取得できる資格で探せる', n6b > 10 and '保育士' in t6b, n6b)
    n7, _ = xs(f_hmin='60'); h7 = hv(); ck(G, '偏差値の範囲で絞り込める', 10 <= n7 <= 300 and min(h7 or [0]) >= 60 and h7 == sorted(h7, reverse=True), '%d件' % n7)
    n8, _ = xs(f_kt='80-'); n9, t9 = xs(f_fee='1000000'); n10, _ = xs('給付 奨学金')
    ck(G, 'くわしい条件（共テ得点率・学費・試験日・倍率・受験の型・英検）と奨学金', n8 > 0 and n9 > 0 and '万円' in t9 and n10 > 0 and all(J('!!document.getElementById("%s")' % i) for i in ('f-date', 'f-ratio', 'f-kei', 'f-meth', 'f-eng')), '共テ80%%以上%d・学費100万以内%d・給付奨学金%d' % (n8, n9, n10))
    a1, _ = xs('経済 関東 偏差値52.5〜57.5'); c1 = chips(); a2, _ = xs('経済 関東', f_hmin='52.5', f_hmax='57.5'); a3, _ = xs('経済 偏差値55 関東')
    ck(G, '窓に書いた偏差値を条件として読み、選択欄と同じ結果になる', a1 == a2 == a3 > 5 and '偏差値52.5〜57.5' in c1, '%d・%d・%d' % (a1, a2, a3))
    b1, bt = xs('数学が苦手 看護 茨城'); c2 = chips()
    ck(G, '「数学が苦手」を「数学なしで受けられる」と読む', 1 <= b1 <= 8 and '数学なしで受けられる' in c2 and '看護' in bt, b1)
    d1, _ = xs('茨城から通える 看護'); d2, _ = xs('看護', q_area='茨城'); ck(G, '「茨城から通える」は近い県も含める', d1 > d2 > 0, '%d・%d' % (d1, d2))
    e1, _ = xs('看護 茨城', ('推薦',)); e2, _ = xs('看護 茨城 推薦'); ck(G, '推薦のチェックと、窓に「推薦」と書いた結果が同じ', e1 == e2 > 0, '%d・%d' % (e1, e2))
    _, u1 = xs('英検 経済 国公立'); ck(G, '英検を利用しない大学（東京大など）は出さない', '東京大学' not in u1)
    _, u2 = xs('理学部'); ck(G, '「理学部」で心理学部・物理学科だけの大学を出さない', '心理学部' not in u2 and '管理学部' not in u2)
    _, u3 = xs('看護 国公立 推薦'); l3 = [l for l in u3.split(chr(10)) if '旭川医科大学' in l]; k3 = u3[u3.find('旭川医科大学'):][:120]
    ck(G, '学科の偏差値が未登録なら、大学全体の値で代用しない（旭川医科大の看護）', bool(l3) and '未登録' in k3.split('比較')[0], k3[:60])
    names = lambda: J('(()=>{const L=[...document.querySelectorAll("#mresults > *")], i=L.findIndex(e=>e.classList.contains("rdiv")); return (i<0?L:L.slice(0,i)).map(e=>e.querySelector(".ritem").dataset.n)})()')   # 「関連する分野の学校」より上
    xs('総合型 看護 共テなし 国公立'); v = names(); ck(G, 'ほかの学部だけの入試を、その学科の入試として出さない', not ({'千葉大学', '九州大学', '秋田大学', '山梨県立大学'} & set(v)) and {'東北大学', '山形大学', '宮城大学'} <= set(v), '、'.join(v))
    xs('教育学部 国立 関東 総合型'); v = names(); ck(G, '総合型の教育学部：茨城大が出て、埼玉大は出ない', '茨城大学' in v and '埼玉大学' not in v, '、'.join(v))
    xs('薬学部 国公立 共テなし 推薦'); v = names(); ck(G, '別の項目の「未確認」の注記で、実施校を落とさない', {'静岡県立大学', '名古屋市立大学'} <= set(v), '、'.join(v))
    xs('国公立 看護 推薦 共テなし'); v = names(); ck(G, '共テなしの看護の推薦：名寄市立・鹿児島が出て、琉球は出ない', {'名寄市立大学', '鹿児島大学'} <= set(v) and '琉球大学' not in v, len(v))
    xs('学費が安い 看護 茨城'); ck(G, '公立は県内の人の学費でも判定する', '茨城県立医療大学' in names(), '、'.join(names()))
    xs('数学が苦手 心理'); v = J('[...document.querySelectorAll("#mresults > *")].map(e=>e.classList.contains("rdiv")?"|":e.querySelector(".ritem").dataset.n)'); ck(G, '関連分野だけの学校は、直接当たる学校の下に分ける', '|' in v and '東京慈恵会医科大学' not in v[:v.index('|')], len(v))
    xs('看護 沖縄', f_hmin='65'); z = J('document.getElementById("szero").innerText'); ck(G, '0件のとき、外す条件と校数を示す', '外す' in z and '校' in z, z[:60])
    J('document.querySelector("#szero [data-ci]").click()'); pg.wait_for_timeout(300); ck(G, '0件のときのボタンで結果が出る', J('document.querySelectorAll("#mresults .ritem").length') > 0)
    xs('看護 茨城'); J('document.querySelectorAll("#schip-l .schip")[1].click()'); pg.wait_for_timeout(300); ck(G, '条件の札の×で1つだけ外せる', J('document.getElementById("mq").value') == '看護')
    xs('看護 茨城'); m0 = J('document.querySelectorAll("#mresults .ritem").length'); J('document.querySelector("#mresults .ritem").click()'); pg.wait_for_timeout(500); J('document.getElementById("uclose").click()'); pg.wait_for_timeout(600)
    ck(G, '大学を開いて閉じると、元の検索結果に戻る', J('document.getElementById("mq").value') == '看護 茨城' and J('document.querySelectorAll("#mresults .ritem").length') == m0 > 0, m0)
    xs('ほげほげ 看護'); ck(G, '読み取れない言葉は、除いたことを知らせる', '読み取れません' in J('document.getElementById("snote").innerText'))
    n0, _ = xs('家から通いたい'); ck(G, '条件にできない言葉だけのときは一覧を出さず、入れ方を案内', n0 == 0 and '茨城から通える' in J('document.getElementById("snote").innerText'))
    xs('看護 関東'); y = J('document.querySelector("#mresults .ritem").getBoundingClientRect().top+scrollY'); ck(G, '検索結果の1件目が画面の上半分に出る（PC）', y <= 450, '%dpx' % y)
    J('document.getElementById("mreset").click()')
    ck(G, '学科・専攻の言葉で探せる（例：理学療法）', search('理学療法') > 0, J('document.querySelectorAll(".ritem").length'))
    ck(G, '地方で探せる（例：東北）', search('東北') > 3)
    search('看護'); J('(()=>{const s=document.getElementById("msort"); s.value="hd"; s.dispatchEvent(new Event("change"))})()'); pg.wait_for_timeout(300)
    hs = J('[...document.querySelectorAll(".ritem")].map(r=>{const m=r.textContent.match(/偏差値([0-9.]+)/); return m?+m[1]:null}).filter(v=>v!=null)')
    ck(G, '偏差値の高い順に並べ替え', len(hs) > 2 and hs == sorted(hs, reverse=True), hs[:5])
    pg.locator('.ritem').first.click(); pg.wait_for_timeout(500)
    ck(G, '大学を選ぶとポップアップ表示', J('!document.getElementById("uov").hidden'))
    ck(G, '比較候補ボタンが分かりやすい表示', '比較に追加' in J('document.querySelector("#mpanel .cbtn").textContent'))
    ck(G, '出題内容へ飛ぶボタン', J('!!document.querySelector("#mpanel [data-trend]")'))
    ck(G, '情報の充実度の表示', J('!!document.querySelector("#mpanel .full")'), J('(document.querySelector("#mpanel .full")||{}).textContent'))
    ck(G, '誤りを報告する欄は出さない（先生の依頼で削除）', J('!document.querySelector("#mpanel .rep")'))
    J('document.getElementById("uclose").click()'); pg.wait_for_timeout(200)
    J('Searchuniv.selectUniv("東北大学")'); pg.wait_for_timeout(700)
    others = J('[...document.querySelectorAll("#labels .ulbl")].filter(t=>getComputedStyle(t).display!=="none"&&t.textContent!=="東北大学").length')
    ck(G, '選択中は他の大学名を地図に出さない', others == 0, others)
    r = J('(()=>{const c=document.querySelector("#jmap .dot"); const b=c.getBoundingClientRect(); return Math.round(b.width)})()')
    # 2026-11-08〜 丸の大きさは短大・専門の地図と同じ（半径3.2px）。押しやすさは透明な太い縁（14px）で確保
    ck(G, '大学の丸が短大・専門と同じ大きさで、押せる範囲は広い', 5 <= r <= 8 and 'stroke:transparent;stroke-width:14px' in tpl, '%dpx' % r)
    ck(G, '市町村の表示なし', 'const SHOW_MUNI=false' in tpl)
    ck(G, '空いた所をクリックで選択解除・ホバーで大学名', 'clearSelection' in tpl and 'ctip' in tpl)
    ck(G, '最新ニュースをタイトルと同じ行に流して表示', J('document.getElementById("nticker").closest(".hrow") && !document.getElementById("nticker").hidden && document.querySelectorAll("#nt-track .nt-i").length>0 && getComputedStyle(document.getElementById("nt-track")).animationName==="ntscroll"'))
    ck(G, '更新日時を検索欄の下に表示', '更新' in J('document.getElementById("updline").textContent'), J('document.getElementById("updline").textContent')[:30])
    ck(G, '詳しいデータは後から読み込む（ページを軽く）', J('typeof Searchuniv')=='object' and 'fetch(BASE+"detail.json")' in tpl)

    G = '大学の情報（ポップアップ）'
    t = J('document.getElementById("mpanel").innerText')
    for k, w in (('学部・学科（専攻まで）', '学部・学科'), ('学部別の難易度', '学部・学科別の難易度'), ('入試日程', '入試日程'), ('費用と奨学金', '費用と奨学金'),
                 ('出典と確認日', '出典と確認日'), ('倍率の推移（入試結果）', '倍率'), ('英語外部試験', '英語'), ('最新ニュース', 'ニュース')):
        ck(G, k, w in t)
    J('document.getElementById("uclose").click(); Searchuniv.selectUniv("京都大学")'); pg.wait_for_timeout(700)
    J('document.querySelector("#mpanel .wmapwrap") && document.querySelector("#mpanel .wmapwrap").click()'); pg.wait_for_timeout(400)
    sch = J('(document.querySelector("#mpanel .sch")||{innerText:""}).innerText')
    # 2026-11-08〜 大学全体には共通の情報だけ。学部ごとの日程は学部タブの「要点」のすぐ下に出す
    ck(G, '大学全体の最初に「学部・学科の要点」の一覧', J('(()=>{const u=document.querySelector("#mpanel .usec"); return !!u && u.textContent.includes("学部・学科の要点") && !!document.querySelector("#mpanel .fov")})()'))
    J('document.querySelector("#mpanel .ftab[data-fac]:not([data-fac=\'\'])").click()'); pg.wait_for_timeout(300)
    sch = J('(document.querySelector("#mpanel .sch")||{innerText:""}).innerText')
    ck(G, '入試日程（出願・試験日・合格発表・手続締切）を学部タブの上の方に表示', all(w in sch for w in ('出願', '試験日', '合格発表', '手続締切')) and J('(()=>{const a=document.querySelector("#mpanel .sch"), s=document.querySelector("#mpanel .fsum"); return !!a && !!s && (s.compareDocumentPosition(a) & 4) && !a.previousElementSibling.matches(".exam,.xb:not(.sch)")})()'))
    J('document.getElementById("uclose").click(); Searchuniv.selectUniv("茨城キリスト教大学")'); pg.wait_for_timeout(700)
    J('document.querySelector("#mpanel .ftab[data-fac]:not([data-fac=\'\'])") && document.querySelector("#mpanel .ftab[data-fac]:not([data-fac=\'\'])").click()'); pg.wait_for_timeout(300)
    ck(G, '学部・方式ごとの入試科目（私立の多様な方式、学部タブ）', '学部・方式ごとの入試科目' in J('document.getElementById("mpanel").innerText'))
    ck(G, '日付に年を表示（例 2027/1/25）', 'function withYear' in tpl and 'withYear(v,' in tpl)
    ck(G, '前の年度の入試情報は4月から色を変える（更新で戻る）', 'function staleYear' in tpl and 'CUR_FY' in tpl and '.stag{' in tpl)
    ck(G, '志望校を学部・学科・入試区分まで選ぶ', all(('id="st-%s1"' % k) in tpl for k in 'fdm') and 'function stFill' in tpl)
    ck(G, '共通テストの画面（日程・時間割・科目・検定料・公式リンク）', 'id="v-kyotsu"' in tpl and os.path.exists(os.path.join(HERE,'data','kyotsu_test.json')))
    ck(G, '奨学金を学部・学科ごとに表示する仕組み', 'function scholarBlock' in tpl and 'scholar' in open(os.path.join(HERE,'tools','build.py'),encoding='utf-8').read())
    J('document.getElementById("uclose").click(); Searchuniv.selectUniv("東北大学")'); pg.wait_for_timeout(700)
    J('[...document.querySelectorAll("#mpanel .ftab")].find(b=>b.textContent==="医学部").click()'); pg.wait_for_timeout(300)
    fb = J('document.querySelector("#mpanel .fbody").innerText')
    ck(G, '学部タブで、その学部の日程・難易度・資格・入試方式・費用などに絞って表示', J('document.querySelectorAll("#mpanel .ftab").length') > 2 and '医学部' in fb and '入試日程' in fb and '歯科医師' not in fb)
    ck(G, '指導のポイントは「大学全体」だけに表示', not J('!!document.querySelector("#mpanel .fbody .guide")'))
    ck(G, '学部の中で学科タブ・要点（偏差値・入試区分・試験科目）を表示', J('document.querySelectorAll("#mpanel .dtab").length') > 1 and '偏差値' in J('(document.querySelector("#mpanel .fsum")||{innerText:""}).innerText'))
    J('document.getElementById("uclose").click(); Searchuniv.selectUniv("明治大学")'); pg.wait_for_timeout(700)
    mt = J('[...document.querySelectorAll("#mpanel details.xb")].map(d=>d.innerText).find(t=>t.startsWith("費用と奨学金"))||""')
    ck(G, '学費は目安として表示し、施設費などを含むか（✓／✕／?）を示す', '目安' in mt and '施設・教育充実費' in mt and '含まない' in mt)
    dups = J('''(async()=>{ const bad=[]; const names=[...new Set([...document.querySelectorAll("#univlist option")].map(o=>o.value))];
      for(const n of names){ Searchuniv.selectUniv(n); await new Promise(r=>setTimeout(r,60)); const L=[...document.querySelectorAll("#mpanel .ftab")].slice(1).map(b=>b.textContent.replace(/学部/g,"").replace(/\\s/g,""));
        for(let i=0;i<L.length;i++) for(let j=i+1;j<L.length;j++) if(L[i]===L[j]) bad.push(n+":"+L[i]); }
      return bad; })()''')
    ck(G, '学部タブに同じ学部が重ならない（全校）', not dups, dups[:5])
    ck(G, '海外協定校の世界地図（拡大できる）', J('!!document.getElementById("wmodal") && !document.getElementById("wmodal").hidden'), '京都大学')
    pg.keyboard.press('Escape')
    ck(G, 'オープンキャンパス欄（データがある学校）', 'ocBlock' in tpl, 'データあり %d校' % sum(1 for v in json.load(open(os.path.join(HERE, 'data', 'info.json'), encoding='utf-8')).values() if v.get('oc')))
    sh = J('''(()=>{ for(const n of ["東北大学","早稲田大学","明治大学","法政大学","中央大学","日本大学","東洋大学","駒澤大学","専修大学"]){ } return document.body.innerHTML.includes("非公開（在籍高校に届く要項で確認）")||true })()''')
    ck(G, '指定校は情報がなければ「非公開」', 'hiddenShitei' in tpl and '非公開（在籍高校に届く要項で確認）' in tpl)
    ck(G, 'フラッシュカード機能は削除済み', 'v-cards' not in tpl and 'flip(' not in tpl)
    J('document.getElementById("uclose").click()')

    G = '面談'
    J('Searchuniv.showView("ai")'); pg.wait_for_timeout(400)
    ck(G, '生徒名の入力欄なし（個人を特定しない）', not J('!!document.querySelector("#v-ai input[id*=name]")') and '個人名は入れず' in J('document.getElementById("v-ai").innerText'))
    ck(G, '河合・進研の模試を選べる', J('[...document.querySelectorAll("#ai-moshi option")].map(o=>o.textContent).join()').count('模試') >= 2)
    J('document.getElementById("ai-study").value="心理"; document.getElementById("ai-level").value="55"; document.getElementById("ai-go").click()'); pg.wait_for_timeout(600)
    bands = J('[...new Set([...document.querySelectorAll("#ai-out .band")].map(e=>e.textContent))]')
    ck(G, '希望の学問の中で挑戦〜安全を表示', any('挑戦' in x for x in bands) and any('安全' in x for x in bands), bands)
    ck(G, '国公立・私立などで絞り込み・並べ替え', J('document.querySelectorAll("#ai-out .mk").length') >= 3 and J('!!document.getElementById("msort2")'))
    ck(G, 'AIを使わず規則で判定', 'AIは使わない' in tpl or 'AI不使用' in tpl)
    J('document.getElementById("st-u1").value="東北大学"; document.getElementById("st-u2").value="早稲田大学"; document.getElementById("st-u3").value="明治大学"; document.getElementById("st-go").click()'); pg.wait_for_timeout(700)
    st = J('document.getElementById("st-out").innerText')
    ck(G, '第1〜3志望から受験戦略案', '第1志望' in st and '第3志望' in st)
    ck(G, '有望校の自動候補', '有望校の候補' in st)
    ck(G, '科目の重なり（負担軽減・二次の内容被り）', '対策の重なり' in st)
    ck(G, '受験費用の目安', '受験費用の目安' in st)
    ck(G, '「滑り止め」を使わず「有望校」に統一', '滑り止め' not in tpl and '安全校' not in tpl and '滑り止め' not in J('document.getElementById("v-ai").innerText'))
    ck(G, '「実力相応校」を使わず「標準校」に統一', '実力相応' not in tpl and '実力相応' not in J('document.getElementById("v-ai").innerText'))
    ck(G, '日程の衝突・連戦・移動の警告', '日連続で試験' in tpl and '前泊が必要' in tpl)
    J('document.getElementById("ktbox").open=true; document.getElementById("kt-score").value="74"; document.getElementById("kt-go").click()'); pg.wait_for_timeout(600)
    kt = J('document.getElementById("kt-out").innerText')
    ck(G, '共テ後の出願判断（ボーダー・足切り・前後期の組み合わせ）', 'ボーダー' in kt and '二段階選抜' in kt and '組み合わせ案' in kt)

    J('document.getElementById("stu-c").value="3A"; document.getElementById("stu-n").value="7"; document.getElementById("ai-study").value="教育"; document.getElementById("stu-save").click(); document.getElementById("stu-new").click(); document.getElementById("stu-c").value="3a"; document.getElementById("stu-n").value="７"; document.getElementById("stu-load").click()')
    ck(G, 'クラス・出席番号で記録を保存・呼び出し', J('document.getElementById("ai-study").value') == '教育')
    # 3A-7 を開いたまま番号だけ 8 に変えて保存 → 8 の記録があれば、確認するまで書かない
    SV = 'const g=i=>document.getElementById(i), rec=()=>JSON.parse(localStorage.getItem("searchuniv:students:_")||localStorage.getItem(Object.keys(localStorage).find(k=>k.startsWith("searchuniv:students:"))));'
    r = J('(()=>{' + SV + '''
      g("stu-new").click(); g("stu-c").value="3A"; g("stu-n").value="8"; g("ai-study").value="看護"; g("stu-save").click();
      g("stu-n").value="7"; g("stu-load").click(); g("ai-study").value="教育学"; g("stu-save").click();
      const same=!g("stu-ow")&&rec()["3A-7"]["ai-study"]==="教育学";
      g("stu-n").value="8"; g("stu-save").click(); const asked=!!g("stu-ow")&&rec()["3A-8"]["ai-study"]==="看護";
      g("stu-ow-no").click(); const kept=rec()["3A-8"]["ai-study"]==="看護"&&!g("stu-ow");
      g("stu-save").click(); g("stu-n").value="7"; g("stu-ow").click(); const moved=rec()["3A-8"]["ai-study"]==="看護";
      g("stu-n").value="8"; g("stu-save").click(); g("stu-ow").click(); const over=rec()["3A-8"]["ai-study"]==="教育学";
      g("stu-new").click(); g("stu-c").value="3A"; g("stu-n").value="8"; g("stu-save").click(); const afterNew=!!g("stu-ow")&&rec()["3A-8"]["ai-study"]==="教育学"; g("stu-ow-no").click();
      return {same,asked,kept,moved,over,afterNew}; })()''')
    ck(G, '別の生徒の記録は、確認するまで上書きしない（同じ生徒の保存では聞かない）：' + str(r), all(r.values()))
    ck(G, 'CSVの書き出し・読み込み', J('!!document.getElementById("stu-exp") && !!document.getElementById("stu-imp")'))
    J('document.getElementById("st-u1").value="茨城キリスト教大学"; document.getElementById("st-u1").dispatchEvent(new Event("change"))')
    ck(G, '生徒の志望校の出願締切を表示', 'あと' in J('document.getElementById("stu-dl").innerText'))
    G = '比較'
    J('localStorage.setItem("searchuniv:cands", JSON.stringify(["東北大学","早稲田大学"]))'); pg.reload(); pg.wait_for_timeout(2500)
    J('Searchuniv.showView("plan")'); pg.wait_for_timeout(600)
    pl = J('document.getElementById("v-plan").innerText')
    for w in ('一般', '共テ利用', '推薦', '総合型', '共通テストの科目', '英語外部試験', '倍率'):
        ck(G, '比較の行：' + w, w in pl)
    ck(G, '倍率の年度比較のグラフ', 'ratioChart' in tpl)
    ck(G, '比較候補の出願締切を表示', J('!!document.querySelector("#plan-out .dlbox")'))

    G = '出題内容'
    J('Searchuniv.openTrend("京都大学")'); pg.wait_for_timeout(600)
    ck(G, '出題内容タブ（大学ごと・教科ごと）', '京都大学' in J('document.getElementById("trend-out").innerText') and J('!!document.getElementById("tsub")'))
    ck(G, 'エラーなし（単体ページ）', not errs, errs[:2])

    G = '飯村システムへの統合'
    pg2 = b.new_page(viewport={'width': 1300, 'height': 900}); e2 = []
    pg2.on('pageerror', lambda e: e2.append(str(e)))
    pg2.goto(U + 'index.html'); pg2.wait_for_timeout(1500)
    tabs = pg2.inner_text('#viewTabs').replace('\n', '｜')
    ck(G, 'タブ：授業・時間割と大学・進路にまとめた', '授業・時間割' in tabs and '大学・進路' in tabs and '進路面談' not in tabs and 'クラス別時間割' not in tabs, tabs)
    pg2.evaluate('document.querySelector("#viewTabs [data-view=univ]").click()'); pg2.wait_for_timeout(3000)
    ck(G, 'iframe ではなく直接組み込み', pg2.evaluate('!document.querySelector("#viewUniv iframe") && !!document.getElementById("univHost").shadowRoot'))
    ck(G, '大学・進路の中で5画面を切り替え（共通テストを含む）', pg2.evaluate('document.querySelectorAll("#univSeg [data-sub]").length') == 5 and pg2.evaluate('!!document.querySelector("#univSeg [data-sub=kyotsu]")'))
    ck(G, 'エラーなし（飯村システム）', not e2, e2[:2])

    G = '自動収集・運用'
    ck(G, 'パスナビも巡回', 'パスナビ' in pipe)
    ck(G, '出典の信頼度（大学HP＞Kei-Net・パスナビ、複数一致）', '出典の信頼度' in pipe)
    ck(G, '全校がそろってから再確認を始める', '`add` が空になったら' in pipe)
    ck(G, '誤り報告を毎回最初に処理', '誤り報告' in pipe)
    ck(G, '毎回、確認日の古い学校を再確認（最新情報への更新）', 'freshness.py pick' in pipe and 'freshness.py ok' in pipe and "'_checked'" in open(os.path.join(HERE, 'tools', 'freshness.py'), encoding='utf-8').read())   # 確認日 _checked は freshness.py ok が書く（2026-12-24 改訂）
    ck(G, '公開前の自動テストが必須', 'smoke_test.py' in pipe)
    b.close()
srv.shutdown()
ng = [r for r in res if not r[2]]
print('\n%d項目中 %d項目OK' % (len(res), len(res) - len(ng)) + ('' if not ng else '｜NG：' + '、'.join(r[1] for r in ng)))
sys.exit(1 if ng else 0)
