# IDEA LAB DB 창을 띄운다. 이 컴퓨터에서만 열리는 작은 서버(127.0.0.1)와 Edge 앱 창으로 되어 있고, 창을 닫으면 서버도 꺼진다.
# 쓰는 법: python panel.py            창 띄우기(이미 떠 있으면 앞으로 가져옴)
#          python panel.py --no-window  서버만 띄우고 주소를 알림(점검용)
# 표준 라이브러리만 쓴다. NAS에는 아무것도 쓰지 않는다. 변동을 지켜보는 watch.py 를 함께 띄우고, 창이 닫히면 watch.py 도 끝난다.
import sys, os, re, json, time, socket, select, secrets, pathlib, subprocess, tempfile, ctypes, urllib.request, urllib.parse
from ctypes import wintypes as wt
sys.dont_write_bytecode = True; import ideadb, advisor, taskbar
HERE = pathlib.Path(__file__).resolve().parent; WEB = HERE / 'web'; 
BOX = ideadb.BOX; INFO = BOX / 'panel.json'; TITLE = 'IDEA LAB DB'
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')

# ───────── 윈도 창 다루기 ─────────
ctypes.windll.shcore.SetProcessDpiAwareness(1); U = ctypes.WinDLL('user32', use_last_error=True); EACH = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
U.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]; U.LoadImageW.restype = wt.HANDLE; U.LoadImageW.argtypes = [wt.HANDLE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
U.SendMessageTimeoutW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.UINT, ctypes.c_void_p]
K = U.GetDpiForSystem() / 96      # 화면 배율(150%면 1.5). 창 크기는 배율을 곱한 값으로 맞춤
text = lambda h, call: (lambda b: (call(h, b, 200), b.value)[1])(ctypes.create_unicode_buffer(200))
ours = lambda h: U.IsWindowVisible(h) and text(h, U.GetWindowTextW) == TITLE and text(h, U.GetClassNameW).startswith('Chrome_WidgetWin')      # 다른 창은 건드리지 않게 제목과 종류를 모두 봄
find = lambda: (lambda got: (U.EnumWindows(EACH(lambda h, _: (got.append(h) if ours(h) else None, True)[1]), 0), got[0] if got else None)[1])([])

# ───────── 이미 떠 있으면 앞으로 ─────────
if INFO.exists() and '--no-window' not in sys.argv:
    try:
        old = json.loads(INFO.read_text(encoding='utf-8')); urllib.request.urlopen(old['base'] + '/ping?k=' + old['key'], timeout=2).read(); h = find()
        if h:
            U.ShowWindow(h, 9) if U.IsIconic(h) else None; U.SetForegroundWindow(h); print('떠 있는 창을 앞으로 가져옴'); sys.exit(0)
    except (OSError, ValueError, KeyError):
        pass

# ───────── 설정 확인 ─────────
if not ideadb.conf().get('host'):
    U.MessageBoxW(0, '설치 필요: install.cmd 실행', TITLE, 0x40) if '--no-window' not in sys.argv else print('설치 필요'); sys.exit(1)

# ───────── 서버 ─────────
key = secrets.token_hex(16); srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen(32); port = srv.getsockname()[1]; base = f'http://127.0.0.1:{port}'; url = f'{base}/#{key}'
FILES = {'/': ('index.html', 'text/html; charset=utf-8'), '/logo.png': ('logo.png', 'image/png'), '/icon.png': ('icon.png', 'image/png')}
if '--no-window' in sys.argv:
    print(url, flush=True)
else:
    INFO.write_text(json.dumps(dict(base=base, key=key, pid=os.getpid())), encoding='utf-8')
    edge = next((p for p in (pathlib.Path(os.environ.get(v, 'C:/')) / t for v in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA') for t in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe')) if p.exists()), None)
    if not edge:
        U.MessageBoxW(0, 'Edge나 Chrome을 찾지 못함', TITLE, 0x30); sys.exit(1)
    area = wt.RECT(); U.SystemParametersInfoW(48, 0, ctypes.byref(area), 0); w, h = 456, min(820, int((area.bottom - area.top) / K) - 80)      # 48 = 작업 표시줄을 뺀 화면 크기, Edge에는 배율을 뺀 값으로 넘김
    subprocess.Popen([str(edge), f'--app={url}', f'--user-data-dir={BOX / "browser"}', f'--window-size={w},{h}', f'--window-position={int(area.right / K) - w - 24},{int(area.top / K) + 40}', '--force-dark-mode', '--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-features=Translate'])

# ───────── 자료 목록, 찾기, 변동 ─────────
J = ideadb.view()
if not J:                                                                                            # NAS에 닿지 못했고 받아 둔 자료도 없음
    U.MessageBoxW(0, f"NAS 연결 실패: \\\\{ideadb.conf()['host']}\n탐색기에서 NAS 로그인 후 다시 실행", TITLE, 0x30) if '--no-window' not in sys.argv else print('NAS 연결 실패'); INFO.unlink(missing_ok=True); sys.exit(1)
C = ideadb.catalog(); NUM = {(g['owner'], g['name'], g['used'][0]): g['id'] for g in J['groups']}; C = [c for c in C if (c['owner'], c['name'], c['used'][0]) in NUM]
ident = lambda c: NUM.get((c['owner'], c['name'], c['used'][0]), -1); card = lambda c, paths=None: dict(id=ident(c), title=c['title'], owner=c['owner'], period=c['period'], res=c['res'], state=c['state'], what=c['what'], paths=(paths or c['used'])[:4], more=max(0, len(paths or c['used']) - 4))
RULES = (HERE / 'rules' / '공용규칙.md').read_text(encoding='utf-8'); EVENTS = BOX / 'events.json'; talks = {}; before = []
news = lambda: json.loads(EVENTS.read_text(encoding='utf-8')) if EVENTS.exists() else dict(state={}, events=[], shared=[])
said = lambda: (lambda N: [f"{r['time'][:16]} {r['who']} {r['action']} {r['path']} — {r['note']}" for r in N['shared'][:20]] + [f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(e['last']))} 감지 {e['kind']} {e['n']}건 {e['title']} ({e['owner']})" for e in N['events'][:20]])(news())
# 찾기만으로 답할 수 없는 말(고르기, 비교, 이유, 저장할 자리, 고쳐 달라는 말)은 Claude에게 보냄
THINK = re.compile(r'새 자료|새로 받|저장할|넣을|둘 곳|둘 자리|어디(에|다) (저장|넣|두|둬|올)|차이|달라|다른 점|비교|왜|어느 (걸|것|게|쪽)|어떤 (걸|것|게)|뭐가|추천|써야|쓰면|될까|저장해야|저장하면|넣어야|두어야|둬야|올려야|올리면|어떻게|무슨|만드는|만들었|뭐야|무엇|설명|규칙|이름은|지워|삭제|옮겨|고쳐|바꿔')
CHANGE = re.compile(r'변동|바뀐|바뀌|변경|업데이트|새로 (들어|올라|추가|생긴)|추가된|달라진|올라온')
allowed = lambda p: bool(p) and '..' not in p.split('\\') and '/' not in p and ':' not in p and any(p == u or p.startswith(u + '\\') for g in J['groups'] for u in g['used'] + [g['place']] + [g['place'].split('\\IDEA_LAB_DB\\')[0] + '\\IDEA_LAB_DB'] + [d['used'][0] for d in ideadb.fresh()]) or p in {u.rsplit('\\', 1)[0] for g in J['groups'] for u in g['used'] if '\\' in u}
watch_at = 0; watcher = None; SAFE = "default-src 'self' 'unsafe-inline' data:"
pics = [U.LoadImageW(None, str(WEB / 'icon.ico'), 1, n, n, 0x10) for n in (16, 48)]; conns = {}; seen = False; gone = started = drawn = time.time(); keep = None

while True:
    ready = select.select([srv, *conns], [], [], 1)[0]; now = time.time()
    for c in [c for c, t in conns.items() if now - t > 30]:
        conns.pop(c); c.close()
    if now - watch_at > 30 and (watcher is None or watcher.poll() is not None):                      # 변동 지켜보기가 멈추면 30초 뒤 다시 띄움
        watch_at = now; watcher = subprocess.Popen([sys.executable, '-X', 'utf8', str(HERE / 'watch.py'), str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    for i, T in list(talks.items()):                                                                 # Claude의 답이 끝났는지 봄. 60초가 넘으면 멈춤
        if T['p'] and (T['p'].poll() is not None or now - T['at'] > 60):
            if T['p'].poll() is None: T['p'].kill()
            try: T['out'].seek(0); a = advisor.read(T['out'].read().decode('utf-8', 'replace'), len(C)); T['done'] = dict(answer=a['answer'], rows=[card(C[k]) for k in a['ids']], save=a.get('save') and advisor.spot(a['save'], C[a['save']['id']])); before.append(f"질문: {T['q']} / 답: {a['answer']}"); del before[:-4]
            except (ValueError, KeyError, AttributeError): T['done'] = dict(answer='', rows=[], bad=True)
            T['p'] = None; T['out'].close()
        elif now - T['at'] > 300: talks.pop(i)
    if '--no-window' not in sys.argv and now - drawn > 1:
        drawn = now; win = find()
        if win:
            if not seen or int(now) % 5 == 0:
                taskbar.mark(win)                                             # 고정해도 Edge가 아니라 이 프로그램으로 남게 함
                for n in (0, 1): U.SendMessageTimeoutW(win, 0x80, n, pics[n], 2, 300, None)      # 작업 표시줄 그림을 연구실 로고로
            seen = True; gone = now
        elif now - gone > (6 if seen else 60):                       # 창이 닫히면 함께 끝냄
            INFO.unlink(missing_ok=True); sys.exit(0)
    for c in ready:
        if c is srv:
            n, _ = srv.accept(); n.settimeout(3); conns[n] = now; continue
        conns.pop(c, None)
        try:
            ask = c.recv(65536).decode('utf-8', 'replace'); line = ask.split('\r\n', 1)[0].split(' ')
            if len(line) < 2: c.close(); continue
            u = urllib.parse.urlsplit(line[1]); q = dict(urllib.parse.parse_qsl(u.query)); host = next((x[5:].strip() for x in ask.split('\r\n') if x.lower().startswith('host:')), '')
            code, kind, body = 404, 'text/plain; charset=utf-8', b''
            if host != f'127.0.0.1:{port}' or line[0] != 'GET': code = 403
            elif u.path in FILES: code, kind, body = 200, FILES[u.path][1], (WEB / FILES[u.path][0]).read_bytes()
            elif not secrets.compare_digest(q.get('k', ''), key): code = 403                      # 자료와 창 단추는 이 창만 쓸 수 있음
            elif u.path == '/ping': code, body = 200, b'ok'
            elif u.path == '/data': code, kind, body = 200, 'application/json; charset=utf-8', json.dumps(J, ensure_ascii=False).encode()
            elif u.path == '/open':                                                                # 목록에 있는 폴더만 탐색기로 엶
                p = q.get('p', ''); p = p if os.path.isdir(f"\\\\{J['host']}\\{p}") else p.rpartition('\\')[0]       # 파일이면 그 파일이 든 폴더
                if allowed(p) and os.path.isdir(f"\\\\{J['host']}\\{p}"): os.startfile(f"\\\\{J['host']}\\{p}"); code, body = 200, b'ok'
            elif u.path == '/changes': code, kind, body = 200, 'application/json; charset=utf-8', json.dumps(dict(news(), now=now), ensure_ascii=False).encode()
            elif u.path == '/ask':                                                                 # 먼저 목록에서 바로 찾고, 모자라면 Claude에게 물음
                text_q = q.get('q', '').strip()[:300]; r = ideadb.find(text_q, C); X = [d for d in ideadb.newer(text_q) if os.path.isdir(f"\\\\{J['host']}\\{d['used'][0]}")]; r.update(sure=r['sure'] or any(d['exact'] for d in X), rows=[d for d in X if d['exact']] or r['rows'][:4] + X[:2]); change = bool(CHANGE.search(text_q)); think = bool(THINK.search(text_q)) or not (r['sure'] or change)
                a = dict(sure=r['sure'], change=change, rows=[card(c, c['paths']) for c in r['rows']][:0 if change and not r['sure'] else 5], id='', need=think and not advisor.exe())
                if think and text_q and advisor.exe() and sum(bool(T['p']) for T in talks.values()) < 3:
                    i = secrets.token_hex(4); out = tempfile.TemporaryFile(); talks[i] = dict(q=text_q, at=now, out=out, done=None, p=advisor.start(advisor.prompt(text_q, C, RULES, said(), before), out)); a['id'] = i
                code, kind, body = 200, 'application/json; charset=utf-8', json.dumps(a, ensure_ascii=False).encode()
            elif u.path == '/reply' and q.get('id') in talks: code, kind, body = 200, 'application/json; charset=utf-8', json.dumps(talks[q['id']]['done'] or dict(wait=True), ensure_ascii=False).encode()
            elif u.path == '/win' and find():
                win = find(); m = q.get('m'); r = wt.RECT(); U.GetWindowRect(win, ctypes.byref(r)); size = (r.right - r.left, r.bottom - r.top); code = 200; top = bool(U.GetWindowLongW(win, -20) & 8)
                if m == 'pin': top = not top; U.SetWindowPos(win, -1 if top else -2, 0, 0, 0, 0, 0x13)
                elif m == 'big':
                    if U.IsZoomed(win): U.ShowWindow(win, 9)
                    else:
                        if size[1] < 420 * K and keep: U.SetWindowPos(win, -2, r.right - keep[0], r.top, *keep, 0x10)
                        top = False; U.SetWindowPos(win, -2, 0, 0, 0, 0, 0x13); U.ShowWindow(win, 3)
                elif m == 'mini':
                    if U.IsZoomed(win): U.ShowWindow(win, 9)
                    elif size[1] < 420 * K: top = False; k = keep or (int(456 * K), int(820 * K)); U.SetWindowPos(win, -2, r.right - k[0], r.top, *k, 0x10)
                    else: keep = size; top = True; U.SetWindowPos(win, -1, r.right - int(360 * K), r.top, int(360 * K), int(300 * K), 0x10)
                body = json.dumps(dict(top=top, big=bool(U.IsZoomed(win)))).encode()
            c.sendall(f'HTTP/1.1 {code} OK\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nContent-Security-Policy: {SAFE}\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n'.encode() + body)
        except (OSError, ValueError, KeyError):
            pass
        c.close()
