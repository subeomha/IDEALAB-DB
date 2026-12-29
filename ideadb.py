# IDEA LAB DB의 찾기와 변동 기록. 창(panel.py)과 각자의 Claude Code가 같은 코드를 쓴다. 표준 라이브러리만 쓴다.
#   python -X utf8 ideadb.py find "2022년 토지피복도 원본"
#   python -X utf8 ideadb.py recent [--new] [--days 7]          --new: 마지막으로 확인한 뒤의 변동만
#   python -X utf8 ideadb.py record --action 추가 --path "공유폴더\자료 폴더" --note "한 문장" [--who 이름] [--dry]
# 자료 파일에는 손대지 않는다. record 만 _db\changes 에 새 파일을 하나 만든다.
import sys, os, re, json, time, pathlib, secrets, argparse
from concurrent.futures import ThreadPoolExecutor
BOX = pathlib.Path(os.environ.get('IDEALAB_HOME') or pathlib.Path.home() / '.idea_lab_db'); BOX.mkdir(exist_ok=True); CONF = BOX / 'config.json'; ACTIONS = ('추가', '고침', '새 판', '옮김', '지움')
conf = lambda: json.loads(CONF.read_text(encoding='utf-8')) if CONF.exists() else {}
root = lambda i='': (lambda c: pathlib.Path(c['root'], i) if c.get('root') else pathlib.Path('\\\\' + c.get('host', '') + '\\' + str(i)))(conf())      # 파이썬 3.11까지는 서버 이름만 있는 경로를 다르게 읽으므로 한 번에 이음
indexes = lambda: [i for i in conf().get('indexes', []) if root(i).joinpath('_db').is_dir()]
load = lambda f: (lambda t: t if isinstance(t, (dict, list)) else {})(json.loads(pathlib.Path(f).read_text(encoding='utf-8')))

# ───────── 목록: NAS에서 읽고 이 컴퓨터에 사본을 둠. NAS에 못 닿으면 사본을 씀 ─────────
KEEP = BOX / 'catalog.json'
# 화면 자료: 공유 폴더마다 나눠 둔 것을 모음. 닿지 못한 곳은 지난번에 받아 둔 것을 씀
VIEW = BOX / 'view.json'; FIRST = 'Project\\IDEA_LAB_DB'
parts = lambda: (lambda old, new: (lambda V: (VIEW.write_text(json.dumps(V, ensure_ascii=False), encoding='utf-8') if new else None, V)[1])({i: v for i, v in {**old, **new}.items() if i in conf().get('indexes', [])}))(load(VIEW) if VIEW.exists() else {}, {i: load(root(i) / '_db' / 'view.json') for i in indexes() if (root(i) / '_db' / 'view.json').exists()})
# 볼 수 있는 과제만 넣고, 비율도 볼 수 있는 자료로 셈
view = lambda: (lambda V: (lambda T, G: dict(T, host=conf().get('host', ''), groups=G, same=[p for v in V.values() for p in v['same']], owners=[o for o in T['owners'] if any(g['owner'] == o['name'] for g in G)], head=f"{T['owners'][0]['name']}: {sum(g['bytes'] for g in G if g['owner'] == T['owners'][0]['name']) / max(1, sum(g['bytes'] for g in G)) * 100:.0f}%"))(V[FIRST]['text'], [dict(g, id=k) for k, g in enumerate(g for v in V.values() for g in v['groups'])]) if FIRST in V else {})(parts())
catalog = lambda: OWNER.update((load(VIEW) if VIEW.exists() else parts()).get(FIRST, {}).get('alias', {})) or (lambda C: (KEEP.write_text(json.dumps(C, ensure_ascii=False), encoding='utf-8'), C)[1] if C else load(KEEP) if KEEP.exists() else [])([c for i in indexes() for c in load(root(i) / '_db' / 'catalog.json')])

# ───────── 찾기 ─────────
SAME = [('코페르니쿠스', 'copernicus'), ('토지피복', '토지피복도', '피복도', '피복', 'landcover'), ('임상도', '임상', 'foresttype'), ('습도', '실효습도', '상대습도', 'humidity'), ('강수', '강우', '비', '강수량', 'precip'), ('기온', '온도', 'temperature'), ('풍속', '바람', 'wind'), ('vpd', '증기압차'), ('적설', '눈', 'snow'),
        ('dem', '고도', '지형', '경사', 'terrain'), ('인구', '인구밀도', 'population'), ('도로', 'road'), ('지적도', '연속지적도', 'cadastre'), ('산불', '화재', '화점', 'fire', 'wildfire'), ('토양수분', 'soilmoisture', 'smap'), ('ndvi', '식생지수', '식생'), ('ndmi', '식생지수', '수분지수'),
        ('예보', 'ldaps', 'forecast'), ('국가유산', '문화재', '문화유산', '지정유산', 'heritage'), ('거주지', '마을', '주거지', 'settlement'), ('농경지', '농지', '밭', 'cropland'), ('격자', 'grid'), ('마스크', 'mask'), ('플럭스', 'koflux', 'flux', '타워'), ('지표온도', 'lst', 'landsat'),
        ('sentinel-1', 'sentinel1', '센티널1', 'sar', '레이더'), ('sentinel-2', 'sentinel2', '센티널2', '광학'), ('병해충', '재선충', '소나무재선충', 'pest'), ('산사태', 'landslide'), ('경계', '행정구역', 'boundary'), ('토양도', 'soilmap'), ('학습', '학습자료', '데이터셋', 'dataset'), ('모델', 'model'), ('회의록', '랩미팅', '공문', '보고서', 'doc')]
STAGE = {'원본': 'Raw', '원자료': 'Raw', 'raw': 'Raw', '가공': 'Processed', '전처리': 'Processed', '분석용': 'Curated', '결과': 'Output', '성과품': 'Output', '코드': 'Document', '스크립트': 'Document', '문서': 'Document'}
OWNER = {}      # 과제를 줄여 부르는 말. NAS의 view.json에서 채움
SOFT = {'격자', '만든', '이상', '합계', '하루', '모델'}      # 있으면 점수를 더하고, 없어도 틀렸다고 보지 않는 말
DROP = set('자료 데이터 파일 폴더 경로 위치 어디 어디에 어디야 어딨어 어딨지 있어 있나 있나요 있는지 있지 있는 알려줘 알려 찾아줘 찾아 찾기 줘 좀 보여줘 보여 싶어 필요해 필요한 써야 쓰는 쓸 무슨 어느 어떤 해 달라 우리 연구실 nas 나스 최신 최근 지금 과제 년 월 의 것 거 뭐야 뭐 있음 받은 저장된 저장 자료는 전국 해상도 및 와 과 그리고 for the of shp tif csv 파일들 자료들 전부 모두 관련 관한 대한 돼 시간별 시간당 일별 매시간 매일 월별로'.split())
TAIL = re.compile(r'(에서는|에서|으로|이랑|에는|부터|까지|이나|은|는|이|가|을|를|의|에|로|도|만|와|과|랑|야|요)$')
VERB = re.compile(r'(했지|했어|했나|했더라|됐지|됐어|됐나|하나|할까|하지|있을까|있더라|주세요|줄래|해줘|인가|인지|건가|려고|싶은데|해야|하려면|합니까|습니까|나요|가요|어요|세요|하면|가면|되나|되지)$')
plain = lambda s: re.sub(r'\s+', '', str(s).lower())
near = lambda w: next((set(g) for g in SAME if w in g), None) or {w}
words = lambda q: [w for w in ((lambda w: w if any(w in g for g in SAME) or w in STAGE or w in OWNER or len(w) < 3 else TAIL.sub('', w))(x) for x in re.findall(r'[가-힣]+|[a-z][a-z0-9-]*[a-z0-9]', re.sub(r'(?<!\d)(20\d\d)\s*[-~–]\s*(20\d\d)|(?<!\d)\d+(\.\d+)?\s*(년도?|월|m|km|미터|킬로미터|시간|일|h|d)(?![a-z])|(?<!\d)(20\d{2,4})(?!\d)', ' ', re.sub(r'(센티넬|센티널|sentinel)[\s-]*([12])(?!\d)', r'sentinel\2 ', q.lower()))) ) if w and w not in DROP and (len(w) > 1 or near(w) != {w}) and not VERB.search(w) and not w.startswith('저장')]
ask = lambda q: dict(words=words(q), years=re.findall(r'(?<!\d)((?:19|20)\d\d)(?=\D|\d{2}(?!\d)|$)', q), month=(lambda m: f'{int(m[1]):02d}' if m and 1 <= int(m[1]) <= 12 else '')(re.search(r'(?<!\d)(\d{1,2})\s*월', q)), res=[f'{a}{"km" if "k" in b or "킬" in b else "m"}' for a, b in re.findall(r'(?<!\d)(\d+)\s*(km|m|미터|킬로미터)(?![a-z])', q.lower())], step=(['1h'] if re.search('시간별|매시간|시간당', q) else ['1d'] if re.search('일별|매일', q) else []) + [a + {'시간': 'h', '일': 'd', 'h': 'h', 'd': 'd'}[b] for a, b in re.findall(r'(?<!\d)(\d+)\s*(시간|일|h|d)(?![a-z])', q.lower())])
covers = lambda c, y: (lambda s: any(int(a) <= int(y) <= int(b or a) for a, b in s) if s else None)([(a, b) for a, b in re.findall(r'(20\d\d)(?:[-\d]*–(20\d\d))?', c.get('period', ''))])
span = lambda c, r: '_' + r + '_' in c['name'] + '_' or bool(re.search(r'(?<!\d)' + r[:-1] + {'d': '일', 'h': '시간'}[r[-1]], c['title']))
text = lambda c: (plain(c['title']), plain(c['name'] + c['topic']), plain(c.get('what', '') + c.get('source', '') + c['owner']), plain(' '.join(c['used']) + ' '.join(k for v in c.get('subs', {}).values() for k in v if re.search('[가-힣](시|군|구)$', k))))
hit = lambda c, w: (lambda T: c['layer'] == STAGE[w] and 4 or 0 if w in STAGE else (4 if c['owner'] == OWNER[w] else 0) if w in OWNER else max((5 if v in T[0] else 4.5 if v in T[1] else 2 if v in T[2] else 1.5 if v in T[3] else 0) - (0 if v == w else .3) for v in near(w)) if near(w) else 0)(text(c))
rate = lambda c, a: (lambda H: dict(c=c, all=bool(H or a['years'] or a['res']) and all(h > 0 or w in SOFT for h, w in zip(H, a['words'])) and all(covers(c, y) is not False for y in a['years']) and all('_' + r + '_' in c['name'] + '_' for r in a['res']) and all(span(c, r) for r in a['step']), s=sum(H) + sum({True: 3, False: -4, None: 0}[covers(c, y)] for y in a['years']) + sum(4 if '_' + r + '_' in c['name'] + '_' else -2 for r in a['res']) + sum(4 if span(c, r) else -2 for r in a['step']) + {'공용 자료': .8, '개인·실습': -1.5}.get(c['owner'], 0) + {'쓰는 판': 1, '이전 판': -4}.get(c.get('state', ''), 0) - (c['n'] == 0) * 5, some=any(h >= 2 for h in H)))([hit(c, w) for w in a['words']])
# 연도, 달, 지역 이름이 질문에 있으면 자료 폴더 안의 그 폴더까지 짚어 줌
deep = lambda c, a, q: [(p, next((p + '\\' + s for t in ([y + a['month'] for y in a['years']] if a['month'] else []) + [x for x in re.findall(r'[가-힣]{2,}', q)] + a['years'] for s in c.get('subs', {}).get(p, []) if (t in s if t.isdigit() else plain(s).startswith(t[:2]) and len(t) > 1 and s[-1:] in '시군구도')), p)) for p in c['used']]
find = lambda q, C, top=5: (lambda a: (lambda R: dict(ask=a, sure=bool(R and R[0]['all'] and (R[0]['some'] or not a['words']) and all(covers(R[0]['c'], y) for y in a['years'])), rows=[dict(r['c'], paths=(lambda D: [d for p, d in D if d != p] or [p for p, d in D])(deep(r['c'], a, q))) for r in R if r['all'] == R[0]['all'] and (r['all'] or r['some']) and r['s'] >= R[0]['s'] - 6][:top]))(sorted((r for r in (rate(c, a) for c in C) if r['all'] or r['some']), key=lambda r: (-r['all'], -r['s'], -r['c']['bytes']))))(ask(q))

# 목록을 만든 뒤에 새로 생긴 폴더. 변동 감지(watch.py)가 찾은 것이라 이름과 위치만 앎
fresh = lambda: list({d['used'][0]: d for e in (load(BOX / 'events.json').get('events', []) if (BOX / 'events.json').exists() else []) if e['title'].startswith('새 폴더 ') and e['kind'] != '지움' for n in [e['title'][5:]] for S in [e['path'].split('\\')] if n in S for d in [dict(title=n, name=n, owner=e['owner'], used=['\\'.join(S[:S.index(n) + 1])], period='', res='', state='새 폴더', what='')]}.values())
newer = lambda q: (lambda a: [dict(d, exact=d['title'].lower() in q.lower(), paths=d['used']) for d in fresh() for t in [plain(d['title'])] if d['title'].lower() in q.lower() or a['words'] and all(any(plain(v) in t for v in near(w)) for w in a['words'] if w not in STAGE and w not in SOFT) and any(w not in STAGE and w not in SOFT for w in a['words']) and all(r in t for r in a['res']) and all(y in t for y in a['years'])])(ask(q))

# ───────── 변동 기록 ─────────
# 한 번 읽은 기록은 다시 읽지 않음. 글이 깨졌거나 시각과 경로가 없는 기록은 건너뛰고, 다음에 다시 읽어 봄
READ = {}; HAND = ThreadPoolExecutor(1); safe = lambda f: (lambda j: j.result() if j.exception() is None else {})(HAND.submit(lambda: json.loads(f.read_text(encoding='utf-8-sig'))))
tidy = lambda d: {k: str(d.get(k, ''))[:500] for k in ('time', 'who', 'action', 'path', 'note', 'by')} if isinstance(d, dict) and re.match(r'20\d\d-\d\d-\d\dT\d\d:\d\d', str(d.get('time', ''))) and d.get('path') else {}
once = lambda f: READ.get(f.stem) or (lambda r: READ.setdefault(f.stem, r) if r else {})(tidy(safe(f)))
changes = lambda days=7: sorted((dict(READ[f.stem], id=f.stem, index=i) for i in indexes() for f in (root(i) / '_db' / 'changes').glob('20*.json') if f.stat().st_mtime > time.time() - days * 86400 and once(f)), key=lambda r: str(r.get('time', '')), reverse=True)
relative = lambda p: re.sub(r'^\\\\[^\\]+\\', '', p.strip().rstrip('\\').replace('/', '\\')) if p.strip().startswith(('\\\\', '//')) else p.strip().rstrip('\\').replace('/', '\\')
where = lambda p: next((i for i in indexes() if i.split('\\')[0].lower() == p.split('\\')[0].lower()), next((i for i in indexes() if i.startswith('Project')), None))
SECRET = re.compile(r'(?i)(api[_-]?key|password|passwd|token|secret|비밀번호|인증키)\s*[:=]\s*\S+|\b[A-Za-z0-9_\-]{36,}\b')

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); A = argparse.ArgumentParser(); A.add_argument('do', choices=['find', 'recent', 'record']); A.add_argument('q', nargs='*'); A.add_argument('--new', action='store_true'); A.add_argument('--days', type=int, default=7)
    A.add_argument('--action', choices=ACTIONS); A.add_argument('--path'); A.add_argument('--note'); A.add_argument('--who'); A.add_argument('--by', default='Claude Code'); A.add_argument('--dry', action='store_true'); a = A.parse_args()
    if not indexes(): sys.exit('NAS에 닿지 못했거나 IDEA LAB DB 설정이 없음(' + str(CONF) + ')')
    if a.do == 'find':
        r = find(' '.join(a.q), catalog()); X = [d for d in newer(' '.join(a.q)) if os.path.isdir(root(d['used'][0]))]; r['rows'] = [d for d in X if d['exact']] or r['rows'] + X; r['sure'] = r['sure'] or any(d['exact'] for d in X); print('' if r['sure'] else '딱 맞는 자료는 없음. 가까운 자료:' if r['rows'] else '찾은 자료 없음')
        for c in r['rows']: print(f"- {c['title']} [{c['owner']}{', ' + c['state'] if c.get('state') else ''}] {c.get('period', '')} {c.get('res', '')}"); [print('   ', root(p), '' if os.path.exists(root(p)) else '(지금은 없음)') for p in c['paths'][:4]]
    elif a.do == 'recent':
        seen = BOX / 'read_at.txt'; since = seen.read_text().strip() if a.new and seen.exists() else ''; R = [r for r in changes(a.days) if str(r.get('time', '')) > since]
        print(f'변동 {len(R)}건' + (f'({since} 뒤)' if since else f'(최근 {a.days}일)'))
        for r in R: print(f"- {str(r.get('time', ''))[:16].replace('T', ' ')} {r.get('who', '')} {r.get('action', '')}: {r.get('path', '')} — {str(r.get('note', ''))[:300]}")
        if a.new: seen.write_text(time.strftime('%Y-%m-%dT%H:%M:%S'))
    else:
        if not (a.action and a.path and a.note): sys.exit('--action, --path, --note 가 모두 필요함')
        p = relative(a.path); who = a.who or conf().get('who') or os.environ.get('COMPUTERNAME', '이름 없음'); i = where(p)
        if not i or '..' in p.split('\\') or ':' in p: sys.exit('경로는 공유 폴더 이름부터 적어야 함: ' + p)
        if p.split('\\')[0].lower() in ('homes', 'prof'): sys.exit('개인 공간은 기록하지 않음')
        if SECRET.search(a.note): sys.exit('키나 비밀번호로 보이는 글이 있어 기록하지 않음')
        if a.action != '지움' and not os.path.exists(root(p)): sys.exit('그 경로가 NAS에 없음: ' + p)
        rec = dict(time=time.strftime('%Y-%m-%dT%H:%M:%S'), who=who, action=a.action, path=p, note=a.note.strip()[:500], by=a.by); f = root(i) / '_db' / 'changes' / f"{time.strftime('%Y%m%d_%H%M%S')}_{re.sub(r'[^0-9A-Za-z가-힣]', '', who)[:20]}_{secrets.token_hex(3)}.json"
        if not a.dry:
            t = f.with_suffix('.tmp'); h = open(t, 'x', encoding='utf-8'); h.write(json.dumps(rec, ensure_ascii=False)); h.close(); os.rename(t, f)       # 다 쓴 뒤 이름을 바꿔 넣으므로 쓰다 만 기록이 보이지 않음
        print('기록함' if not a.dry else '시험(쓰지 않음)', json.dumps(rec, ensure_ascii=False))
