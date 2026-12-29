# 飯村システム（tiimura6/lesson-swap）

GitHub Pages: https://tiimura6.github.io/lesson-swap/

## 構成
- `index.html`：飯村システム本体。1ファイル構成。タブは ホーム／授業・時間割（中で 授業交換／クラス別時間割 を切り替え）／大学・進路／清掃当番作成／試験監督割当。1つのタブで複数画面を切り替える仕組みはタブ切替 script の `GROUP`（授業・時間割）と、大学・進路の script（Searchuniv）。
- `searchuniv/`：大学検索アプリ Searchuniv 一式（2026-11-07 に tiimura6/searchuniv から統合。旧リポジトリは 2026-11-08 に削除）。飯村システムの「🎓 大学・進路」タブの中身（中で 大学検索／進路面談／大学比較／出題内容 を切り替える）。
  - 画面とロジックの元：`searchuniv/tools/template.html`。データ：`searchuniv/data/*.json`。
  - `python3 searchuniv/tools/build.py` で `searchuniv/index.html`（単体ページ）・`searchuniv/su-module.js`（飯村システム用）・`detail.json` などを生成する。生成物は直接編集しない。
  - データ収集の手順は `searchuniv/PIPELINE.md`（毎時の定期実行「Searchuniv データ拡充」がこれに従う）。
  - Claude のアーティファクト版（slug 8174544a-a178-4a35-a835-6e4a0156f302）も `searchuniv/` の生成物から公開する（index.html・detail.json・world.json・muni.json）。

- 「🏫 短大・専門」タブ（`#ts`、`index.html` の「短大・専門タブ」script）：短期大学・専門学校の名前と場所だけの地図。`searchuniv/ts-module.js`（`TanSenModule.mount(host)`、Shadow DOM）を読み込む。元は `searchuniv/tools/ts_template.js`、データは `searchuniv/data/ts_raw/*.txt`（文部科学省「学校コード一覧」）→ `python3 tools/ts_import.py`（座標）→ `python3 tools/build_ts.py`。専門学校は定期実行が少しずつ読み取る（PIPELINE.md）。アーティファクト版「短大・専門学校マップ」（slug 54b601c1-ec32-4c21-9a37-793f9e5745ab）は ts.html と ts-module.js から公開する。

## Searchuniv を直すとき（不具合を防ぐ決まり）
1. `searchuniv/tools/template.html` か `searchuniv/tools/build.py` を直す。
2. `cd searchuniv && python3 tools/build.py && python3 tools/smoke_test.py` を実行し、「すべて合格」を確認してからコミットする。不合格なら生成物をコミットしない。画面や機能を変えたときは `python3 tools/feature_check.py`（先生から依頼された改良点59項目の確認）も通す。
3. 飯村システム側の読み込み部分は `index.html` の「大学・進路タブ（…Searchuniv を直接組み込み）」の script。`SearchunivModule.apiVersion`（いまは 1）・`mount()` の引数・`Searchuniv` の関数名を変えるときは、両方を同時に直す。
4. Searchuniv の中は Shadow DOM。飯村システムの CSS・要素ID と混ざらない。Searchuniv 側で `location.hash` や `document.getElementById` を直接使わない（`NAV`・`ROOT` を使う）。モジュールの最上位の名前は `SU_` で始める。
5. 大学の画面：学部が2つ以上ある大学の「大学全体」は、最初に「学部・学科の要点」（各学部・学科タブの要点の一覧）、続いて 指導のポイント／大学の基本情報／入試（全学部共通）／学費・奨学金（全学部共通）／オープンキャンパス・出典。学部名を含む日程・方式・科目・学科別難易度・学部別学費などは `commonRecord()` で学部タブへ回す（学部タブは `facRecord()`）。
6. 日付は `withYear()` で年を付けて表示し、入試年度（`CUR_FY`。4月で切り替わる）より古い年度の入試情報は `staleYear()` でオレンジ色＋「更新待ち」の印。自動収集で year が新しくなると戻る。動作確認は localStorage `searchuniv:today` に日付を入れる。
7. 進路面談の志望校は 大学（st-uN）＞学部（st-fN）＞学科（st-dN）＞入試区分・方式（st-mN、値は「区分|方式名」）。`stFill()` が選択肢を作り、`stRoutes(name,fac,dep,meth)` がその募集単位の方式だけで戦略を作る。
8. 「共通テスト」画面（Searchuniv の view `kyotsu`、飯村システムの #univ-kyotsu）は `searchuniv/data/kyotsu_test.json`（大学入試センターの資料）から作る。
9. 比較候補は localStorage の `searchuniv:cands`（両方で共通）。進路面談の生徒の記録は `searchuniv:students:<操作者名>`（クラス＋出席番号がキー、個人名は持たない）。呼び出し中・最後に保存した生徒（`SU_stuCur`）以外の、すでにある記録へ保存するときは、画面内のボタンで確認してから上書きする。CSV の列名は「表示名[項目ID]」で、読み込みは[]の中で照合する。

10. 検索画面（2026-12-29 先生の依頼「検索ウィンドウは一つに。ほかの検索方法はまとめるかチェックボタンに。シンプルに」。予備校講師・進路指導・担任・使いやすさ担当の役の AI で検討）：入力欄は窓 `#mq` の1つだけ（旧「何で探すか」`#mby`、学びたい内容・学部学科・学問・職業・資格の欄は窓に統合して廃止）。常に見えるのは 地域 `#q-area`（県を選ぶと「隣の県も」`#q-near`＝`NEAR`）・偏差値 `#f-hmin`〜`#f-hmax`・チェック `.fo`（推薦／総合型／後期／共テ利用は「どれか」、英検が使える・数学なしは「両方」）・種別 `.fk`（最初から全部オン）。残りは「くわしい条件」`#sdet`（学費・受験の型・試験日・倍率・共テ得点率・教科数・英検の使い方・R:L・学部系統）。
    - 窓の読み取り：`readQuery()` が偏差値55・50〜55・共テ65%・2教科・学費100万円・2月上旬・「茨城から通える」・「数学が苦手」・「お金をかけられない」などを条件 `QV`（選択欄と同じ id の値。`FV(id)` で読む）か入試の言葉に直し、残りの言葉は `resolveWord()` が 国公私／地域／職業（JOBS）／文章（xLearn）／資格／学部・学科／説明全体 のどれかに当てる。読み取った内容は必ず札 `#schips`（`chipList()`、×で1つずつ外せる）に出し、読み取れない言葉は除いたことを `#snote` に出す（黙って別の意味で探さない）。言い方を足すときは `readQuery()` だけ直せばよい。
    - 条件の判定は `CONDS`（true／false／null＝データ未登録）。null の学校は `LENIENT` で数え、「データが未登録で判定できない学校」`#sunk` に理由つきで出す。0件のときは `zeroHTML()` が「どの条件を外すと何校」を出す。
    - 学科を調べているとき（`SQ.tests`）は、偏差値・共テ得点率・学費・入試方式・英検をその学科の値だけで判定する（`diffRows()`・`tuitionOf()`・`facRowTest()`）。学科の値が無ければ「未登録」と出し、大学全体の値で代用しない。どの学部か書かれていない方式は「学部は要項で確認」を付ける。前期の値を先に使う。公立の学費は県内の人の額も読む。
    - 学部・学科名や資格に直接当たらない学校（興味のテーマなど）は「関連する分野の学校」として下に分ける（`SQ.ind`）。並びは偏差値の高い順。各行に当たった学部・学科、その学科の偏差値、当たった入試方式、「＋ 比較」を出す。情報○%は行に出さない（正確さと誤解されるため）。情報充足率と更新日はページの下。
11. 興味のテーマ（2026-11-11 先生の依頼「いろいろな検索語に対応し、関連して学べることを提案」）：辞書は `searchuniv/data/topics.json`（say＝生徒が使う言葉、f＝関連して学べる分野 {n,w,why}、g＝将来の適性学問診断に使う系統）。build.py が `TOPICS` として埋め込む。検索窓 `#mq` の言葉がテーマの言葉に当たると、`topicFieldHits()`（学部・学科名と研究分野に分野の言葉があるか。`美術+教育` は両方を含むときだけ）で関連分野を学べる学校も候補にし、一覧の上に「〇〇に関心がある人は、こんな分野でも学べます」（分野ボタン＝`TSEL` で絞り込み）、各行に「関連」を出す。1分野だけ当たる学校は、学部名などにテーマの言葉そのものがあるときだけ候補にする。何も見つからないときは `fuzzyUnivs()`（説明文の文字の並び）→ テーマ一覧を提案。検索前の画面の「興味のテーマから探す」と、大学の基本情報の「関連して学べるテーマ」（`topicsOfUniv()`、2分野以上）からも同じ検索に入れる。テーマを足すときは topics.json だけ直せばよい。
12. 「取得できる資格」の資格名は、各大学の licenses（公式・Kei-Net の「取得できる資格」）から `tools/lic_names.py` が資格名をそろえて作る（build.py の `LICN`。2校以上、または1校でも「〜士・〜師」など資格名らしいもの）。データ収集で資格が増えると候補も自動で増える。`xLic()` は表記ゆれ（「高等学校教諭」と「教員免許（中・高）」など）を `LICN.by` で照らす。職業の対応表は template.html の `JOBS`（呼び名 a・資格 lic・学部 fac・進路 car・校名 nm の正規表現）。
13. ほかの大学ではなく、ここを選ぶ理由（2026-11-11 先生の依頼「大学のストーリーを語るため、どうして他の大学じゃダメなのかの視点を」）：「指導のポイント」の下半分に出る（`whyRows()`）。①出典つきで集めた `data/guide.json` の `story`（summary＝この大学のストーリー／only＝ここだけの点／vs＝他校との違い。形は `searchuniv/tools/STORY_SPEC.md`、batch の `story` を merge_batch.py が取り込み、src の無い項目は捨てる。定期実行が毎回2校ずつ集める＝PIPELINE.md 2c）。②登録データからの自動比較 `whyAuto()`：比べられやすい学校 `whyRivals()`（同じ分野・偏差値帯の中央±3・同じ地方を優先）と、学科名が全国／地方／県でここだけ、県内でその分野を学べる大学がここだけ、比べた学校に無い資格・学費・協定校・学生数・倍率・入試区分を比べ、「ここを選ぶ理由（＋）」と「他校のほうが合う場合（△）」を出す。進路面談のおすすめのカードにも `whyShort()` で1〜2点出す。
14. 検索欄 `#mq` の組み合わせ検索（2026-11-11 先生の依頼「AIを使わなくても、ワードを入れればAIと同じ精度で関連する大学が出るように」）：`searchUnivs()` が入口で、1語の照合は `resolveWord()`→`searchOne()`。スペース（全角・半角）や「、」で区切った言葉は AND（地域どうし・国公私どうしは「どれか」）。`parseTerms()` が言葉を 入試区分 `EXAM_K`（推薦・総合型・指定校・前期など）／入試の形態 `EXAM_C`（集団討論・面接・小論文・プレゼン・実技・英検・共テなど。単独でも入試として探す）／科目 `EXAM_W`（数学・英語など。「数学なし」「数学受験」や入試の言葉と一緒のときだけ）／ふつうの言葉 に分け、`examMatch()` が methods.list・subjects.rows の「同じ方式の中で」区分・含む要素・含まない要素（「〜なし」「〜不要」「-〜」）がそろう学校を残す。一覧の行に「入試」（当たった方式）を出す。学部名などに無い言葉は `fullTextOne()` が学校の説明全体（`allText()`：特色・学部・研究・資格・進路・奨学金・入試・OC・指導のポイントなど）から SYN・LEARN_SYN の言い換えも使って探し、行に「説明に「〜」」を出す。「女子大」「共学」は `ATTR_Q`（校名で判定）。言い換えや入試の言葉を足すときは EXAM_C などの辞書だけ直せばよい。

15. 情報充足率（2026-11-11 先生の依頼「大学検索に、すべての大学とその情報の収集率を表示」）：検索画面の「情報充足率」（`#fdet`、開いたときに `renderFill()`）に、全校の平均・項目ごとの収集率（押すとその項目が未収集の学校だけ）・全校の一覧（充足率・まだ集めていない項目、大学名で絞り込み・種別・並び順）を出す。（検索結果の各行の「情報○%」は 2026-12-29 に廃止。）項目は build.py の `FILL_ITEMS`（22項目）で、build.py が `FILL`（学校ごとに 1/0 の並び、外部AI未確認の学校 ext）を埋め込む。項目を足すときは FILL_ITEMS だけ直せばよい。CSS のクラス名は既存と混ざらないよう `fl` で始める。

16. 取得できなかった項目（2026-11-19 先生の依頼「何度か取得に失敗したら優先度を最後に、該当ページに取得失敗と最新情報の確認を書く」）：定期実行は enrich で取れなかった項目を `python3 tools/queue_fail.py "<大学名>" <need> "<内容>"` で記録する（fails・last_fail・note。2回で `deferred: true` になり enrich の最後に回る。選ぶときは deferred 以外を先に使う）。build.py の `noget()` が deferred の項目を `NOGET` として埋め込み、大学の画面の上（学部タブの上）に `nogetBox()` が注意を出す。need の表示名は build.py の `NEED_LABEL`。CSS は `ng` で始める。

17. 出典の区分（2026-11-25 先生の方針「最終的な出典は各大学の公式の募集要項などの一次資料。予備校などの二次資料は誤り・欠けがありうる。偏差値は残してよい」）：`searchuniv/tools/provenance.py` が項目ごとに p（大学公式）／m（一部公式）／d（公的データ）／s・u（公式で未確認）／e（予備校の推定値）を判定し、build.py が `INFO[name]._pv` に入れる。画面は `pvTag(f,key)` で各欄の見出しにバッジ、`sourceBlock()` に「大学公式で確認済み／確認待ち」の一覧。項目ごとの出典 URL は info の `_src`（batch の `info._src`）。merge_batch.py は公式で確認済みの欄を公式の出典が無い値で置き換えない。一次資料化の優先校は `searchuniv/data/primary_ledger.json`（茨城県の大学→主要校の100校。pages に公式の入試トップ・募集要項・入試結果の URL）、定期実行は PIPELINE.md 2d で毎回2校ずつ。CSS は `pv` で始める。

18. 収集率を上げる仕組み（2026-12-20 先生の依頼「収集率が上がっていくように」）：`tools/pick_enrich.py --gaps` が、収集率の低い項目（学部別難易度 fdiff・倍率 ratios・英語外部試験 eng・OC）が空の学校を項目ごとに15件まで enrich に積み足す（`FILL_NEEDS`・`FILL_TOPUP`）。指導のポイント（guide の fit・ask・caution）はページを開かずに data/ の材料から書ける項目で、`tools/pick_guide.py` が材料を出し、定期実行が毎回10校（取得の許可が得られない回は30校）書く（PIPELINE.md 2e）。WebFetch が PROVENANCE_REQUIRED で止まった回は、取得失敗（queue_fail・台帳 fails）として数えない。`provenance.py --pick` は失敗回数の少ない学校から選ぶ。

19. 3周方式（2026-12-20 先生の依頼「取得に失敗した情報は次の周に回す」）：1周目＝`tools/keinet_bulk.py` がシェルから Kei-Net を直接読み（WebFetch を使わない・1.5秒に1回）、空の項目（difficulty・fdiff・ratios・founded・students・licenses・careers・oc・scholar・subjects・kyotsu）だけを batch にする。大学の改称は `tools/rename_univ.py`（data/ 全体の名前を変え、旧名を aliases に残す）。結果は `data/keinet_ledger.json`（ok／none／err、改称の疑いは `_name`）、研究分野の材料は `data/keinet_material.json`（文章は PIPELINE.md 2f で自分の言葉にまとめる）。2周目＝`tools/round2.py pick` の項目を WebSearch から入って探し、取れなければ `round2.py fail`。3周目＝2周目で2回取れず公式にも無いと確かめた項目を `round2.py na` で info の `_na` に確定（充足率では確認済みとして数え、`nogetBox()` が「公表されていない項目」として出す）。充足率85%までは `pick_enrich.py` が段2（埋まっている欄の手直し）を選ばない。WebFetch は会話に出てこなかった URL を開くと PROVENANCE_REQUIRED で止まるので、WebSearch の結果か開いたページ内のリンクだけを開く。

20. 2周目の追加対象と定期点検（2026-12-24 先生の依頼「充足率100%に」「見つからない情報は公表無しなどに」「定期的にすべての情報が最新かの点検」「AIのトークンを使いすぎない」）：`tools/round2.py` の `EXTRA`（eng→partners→qtrend の順）を 2周目で探す（2026-12-27 先生の判断「すすめて」で並びを 基本項目→eng→主要校の qtrend→主要校の partners に変え、主要校以外の qtrend・partners は探さない＝`MAJOR_ONLY`。主要校＝国公立＋学生数5,000人以上の私立＋primary_ledger の100校＝`majors()`）。2回見つからなかった項目は `round2.py na-auto` が info._na（auto: 1）に入れ（海外協定校 partners は除く＝`NO_AUTO`。2026-12-27 先生の了承で、読み取れなくても空欄のまま）、充足率では確認済み、画面は「公表されていない（公表を確認できない）項目」。最新かどうかは `tools/freshness.py`（AI を使わない）が、項目ごとの点検月 `CAL`（4・5・7・9月）を過ぎて未確認のもの・入試年度より古いまま30日・「公表なし」から180日を選び、学校ごとにまとめて出す（PIPELINE.md 2b）。変わっていなければ `freshness.py ok` で確認日（info._checked）だけ更新する。

21. 出典の取り違えの防止（2026-12-27 先生の依頼「点検」）：Kei-Net のコードは `searchuniv/data/keinet_codes.json`（Kei-Net の都道府県別一覧で大学名を確かめた対応表。改称した大学は u が登録名、kn が Kei-Net の表記）だけを使う。`tools/check_sources.py`（通信なし）が、別の大学の Kei-Net のページ・複数の大学で共有しているパスナビ／マナビジョンの番号を見つける。0件でなければコミットしない。`keinet_bulk.py` はページのタイトルの大学名で照合し、`merge_batch.py` は別の大学のページを出典にした項目を取り込まない。偏差値・共テ得点率 difficulty は Kei-Net の「方式別ランク」の範囲（BF があれば「BF〜」）にそろえる。

## 操作者
- タイトル横の「👤 操作者」で選ぶ（localStorage `ttOperator`）。PINは `opPins`／GAS。
- 時間割に名前が無い人は、一覧の最後の「＋ 新規作成」（または検索欄で該当なしのまま Enter）で名前を決める。作成した名前はこの端末の localStorage `opCustomNames` に保存し、一覧の最後に並ぶ（新規作成の画面から削除できる）。作成後は通常どおり初回PINを設定する。
- 作成・削除は操作ログ（`操作者を新規作成`／`新規作成した操作者を削除`、内容＝名前）で GAS の log シートに送られる。スプレッドシート「飯村システム」の「新規作成した操作者」シートが log・pins シートから数式で一覧にする（名前・作成日時・作成した人・端末・Googleアカウント・PIN設定日時・最終操作日時・操作回数・状態）。この操作名を変えるときは、そのシートの数式も直す。
- PIN（2026-11-28 総点検）：GAS の URL があるのに通信できないときは新しい PIN を作らせない（URL が無いときだけ端末で新規設定）。端末での判定は名前ごとに5回失敗で5分ロック（localStorage `opPinFails`）。操作ログは各件に id を付け、送る役は1つのタブだけ（`opLogLock`）。操作者が変わると `window` に `tt-operator-change`（detail.name）を送り、Searchuniv の進路面談が生徒一覧を作り直す。
- 他の端末で作成された名前は、GAS の `action=op_names`（`gas/op_names.gs` を GAS に追加・再デプロイしたもの）から読み、localStorage `opSharedNames` に覚えて一覧に出す。GAS が古い版なら何もしない。

## 保存した記録（授業交換・清掃当番・試験監督）
- `index.html` の「保存した記録」script（`window.ttRecords`）。localStorage の `ttRecords:<操作者名>` に、名前付きの記録を種類ごとに最大60件残す。
- 授業交換は印刷用の選択（`window.ttPrintCart`）を保存・復元。清掃当番は `seisou_touban_app_v6_proposal:<操作者名>`、試験監督は `examProctor_v1` の中身を丸ごと保存し、開くときはそのキーに戻して再読み込みする。これらのキーや保存形式を変えるときは、古い記録が開けるか確かめる。
- 清掃当番の入力は操作者ごと（2026-12-30 先生の選択）。キーは `window.ttCleanKey(操作者名)`。操作者が変わると `tt-operator-change` で前の先生の分を保存してから切り替える。名前の付かない `seisou_touban_app_v6_proposal` は分ける前の入力で、消さない（最初に開いた操作者に引き継ぎ、ほかの先生には `#cleanOldBox` で「読み込む／使わない」を出す。答えは `…_old`）。試験監督 `examProctor_v1` は端末で共通のまま。
- 清掃当番の記録を開くときは、書き戻す前に `window.ttCleanSuppressSave = true` にする（清掃当番の beforeunload の自動保存で上書きされるのを防ぐ）。授業交換の印刷の選択は各案に `tt`（選んだ時間割）を持ち、時間割を切り替えても消えない。

## ホーム：担任クラスの今日カードと、行事による授業の変更（2026-12-29 先生の選択）
- 今日カード（`#hrCard`、カレンダーの script の `renderHR()`）：担任クラスの今日と次の授業日。担任クラスは localStorage `ttHomeroom:<操作者名>`（`{sc,g,c}`／担任なしは `{none:1}`）、未登録なら時間割の LHR の担当から自動で選ぶ（`window.ttHomeroom()`）。ホームの学年と「クラス別時間割」の最初の選択にも使う。「連絡文をコピー」は `hrText()`。
- 行事の文面から授業の変更を読む `dayRule(校種, 日付, 学年)`：「N時間授業」「N限カット」＝その時限まで、定期試験（「～18日」などの期間は `spans()`）＝通常授業を出さない、「自宅学習」「授業なし」＝授業なし、実力試験・クラスマッチなど＝注意書き。「1・2年」などの学年の指定も見る（`gradesIn()`）。行事予定の書き方を変えるときはここを確かめる。
- `dayRule` を使うほかの画面：授業交換の実施日の警告 `window.ttSlotWarn(校種, 日付, 学年, 時限)`（「土曜3限の授業を水3限に実施」の振替も見る）、試験監督の「行事予定から入れる」`window.ttExamPeriods(校種, 学年)`（定期試験だけ。追試・実力試験は含めない）。
- 時間割を更新するときは `TIMETABLE_SWITCH_DATE` と一緒に `TIMETABLE_END_ISO`（時間割データの最終日）も直す。過ぎた日は「未登録」と表示する。
- 移動教室の一覧は旧時間割（10/26〜）に合わせたもの。新時間割で科目が変わったコマの教室は `window.ttRoomsOf()` が出さない。教室の表示には `ttMoveRooms.roomsOf` を直接使わない。新しい一覧を入れたら、この比較（旧と新の科目が同じか）と注意書き `ttRoomsNote` を見直す。

## 用語
- 進路面談では「滑り止め」「安全校」を使わず「有望校」に統一する（2026-11-27 先生の依頼）。
- 進路面談では「実力相応校」を使わず「標準校」に統一する（2026-11-28 先生の依頼）。

## コミット
作者は `tiimura6 <tiimura6@icc.ac.jp>`。
