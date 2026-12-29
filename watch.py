# 공용 폴더의 변동을 지켜보고 ~\.idea_lab_db\events.json 에 자료별로 모아 적는다. 창(panel.py)이 띄우고, 창이 닫히면 함께 끝난다.
# 1) 지켜보는 동안: 윈도가 알려 주는 폴더 변동을 바로 받음  2) 꺼져 있던 동안: 폴더의 바뀐 시각만 훑어 찾음
# 파일 내용은 읽지 않고, NAS에는 아무것도 쓰지 않는다. 이름과 시각만 본다.
import sys, os, json, time, gzip, pathlib, ctypes, threading, collections
from ctypes import wintypes as wt
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True; import ideadb
K = ctypes.WinDLL('kernel32', use_last_error=True); OUT = ideadb.BOX / 'events.json'; MARK = ideadb.BOX / 'watched_at.txt'; parent = int(sys.argv[1]) if len(sys.argv) > 1 else 0
K.CreateFileW.restype = wt.HANDLE; K.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]; K.CreateEventW.restype = wt.HANDLE; K.OpenProcess.restype = wt.HANDLE; K.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]; K.ResetEvent.argtypes = [wt.HANDLE]; K.CancelIo.argtypes = [wt.HANDLE]; K.CloseHandle.argtypes = [wt.HANDLE]
OV = type('OV', (ctypes.Structure,), {'_fields_': [('a', ctypes.c_void_p), ('b', ctypes.c_void_p), ('lo', wt.DWORD), ('hi', wt.DWORD), ('ev', wt.HANDLE)]})
K.ReadDirectoryChangesW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, wt.BOOL, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]; K.GetOverlappedResult.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(wt.DWORD), wt.BOOL]
KIND = {1: '추가', 2: '지움', 3: '고침', 4: '지움', 5: '추가'}; TRY = os.environ.get('IDEALAB_TRY') == '1'; SKIP = ('thumbs.db', 'desktop.ini'); TEMP = ('.tmp', '.part', '.crdownload', '.gstmp', '.lock'); boss = K.OpenProcess(0x100000, False, parent) if parent else None

C = ideadb.catalog(); own = sorted(((u.lower(), c['title'], c['owner'], u in c.get('flat', [])) for c in C for u in c['used']), key=lambda x: -len(x[0])); shares = sorted({u.split('\\')[0] for c in C for u in c['used']}); can = [s for s in shares if os.path.isdir(ideadb.root(s))]; shares = can or shares      # 권한이 없는 공유 폴더는 빼고 지켜봄
whose = lambda p: next(((t, o, u) for u, t, o, flat in own if p.lower() == u or p.lower().startswith(u + '\\') and not (flat and '\\' in p[len(u) + 1:])), None) or fresh(p)
# 목록에 없는 자리면 목록이 아는 윗폴더 바로 아래의 폴더 이름으로 부름
known = {'\\'.join(u.split('\\')[:k]) for u, *_ in own for k in range(1, u.count('\\') + 2)}; fresh = lambda p: (lambda S: (lambda k: ('새 폴더 ' + S[k] if k < len(S) - 1 else '목록에 없는 자료', next((o for u, t, o, flat in own if p.lower().startswith(u + '\\')), ''), S[0]))(max((i for i in range(1, len(S)) if '\\'.join(S[:i]).lower() in known), default=1)))(p.split('\\'))
E = json.loads(OUT.read_text(encoding='utf-8'))['events'] if OUT.exists() else []; state = dict(live=[], lost=[], checking=True, checked=0, dirs=0, at=time.time()); lock = threading.Lock(); dirty = True; shared = []; asked = 0
# 같은 자료의 같은 종류 변동은 30분 안이면 한 줄로 모음
put = lambda path, kind, n=1, when=None, how='live': (lambda w, now: (lambda e: (e.update(n=e['n'] + n, last=max(e['last'], now), path=path) if e else E.insert(0, dict(title=w[0], owner=w[1], kind=kind, n=n, first=now, last=now, path=path, how=how))))(next((e for e in E[:60] if e['title'] == w[0] and e['owner'] == w[1] and e['kind'] == kind and e['how'] == how and now - e['last'] < 1800 and (w[1] or e['path'].split('\\')[0] == path.split('\\')[0])), None)))(whose(path), when or time.time())

# ───────── 꺼져 있던 동안의 변동: 폴더의 바뀐 시각이 마지막 확인 뒤인 곳만 열어 봄 ─────────
since = float(MARK.read_text()) if MARK.exists() else time.time(); began = time.time(); dirs = []; found = []
for i in ideadb.indexes():
    try: dirs += json.loads(gzip.decompress((ideadb.root(i) / '_db' / 'dirs.json.gz').read_bytes()))
    except (OSError, ValueError): pass
dirs = sorted({d.rsplit('\\', 1)[0] for d in dirs if '\\' in d and 'IDEA_LAB_DB' not in d.split('\\')} | {d for d in dirs if '\\' not in d}); dirs = [d for d in dirs if d.split('\\')[0] in shares]; state['dirs'] = len(dirs); halt = threading.Event()
host = ideadb.conf()["host"]
# 부모 폴더 하나를 열면 그 안 폴더들의 시각이 한꺼번에 오므로 폴더마다 묻지 않음
job = lambda d: (state.__setitem__('checked', state['checked'] + 1), found.extend((d + '\\' + e.name, e.stat().st_mtime) for e in os.scandir('\\\\?\\UNC\\' + host + '\\' + d) if e.is_dir() and e.name not in ('#recycle', '@eaDir', 'IDEA_LAB_DB'))) if not halt.is_set() else None
pool = ThreadPoolExecutor(8); left = collections.deque(pool.submit(job, d) for d in dirs) if since < began - 60 else collections.deque(); state['checking'] = bool(left)

# ───────── 지켜보기 ─────────
W = {}
for s in shares:
    h = K.CreateFileW('\\\\' + host + '\\' + s, 1, 7, None, 3, 0x42000000, None)
    if h in (None, wt.HANDLE(-1).value): state['lost'].append(s); continue
    ev = K.CreateEventW(None, True, False, None); ov = OV(ev=ev); buf = ctypes.create_string_buffer(65536)
    if K.ReadDirectoryChangesW(h, buf, 65536, True, 0x1B, None, ctypes.byref(ov), None): W[s] = (h, ev, ov, buf); state['live'].append(s)      # 0x1B = 파일 이름, 폴더 이름, 크기, 쓴 시각
    else: state['lost'].append(s)
saved = 0; recent = {}
while True:
    if boss and K.WaitForSingleObject(boss, 0) == 0: halt.set(); pool.shutdown(wait=False, cancel_futures=True); break
    quiet = True
    for s, (h, ev, ov, buf) in list(W.items()):
        if K.WaitForSingleObject(ev, 0) != 0: continue
        got = wt.DWORD(); good = K.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(got), False); quiet = False
        if good and got.value == 0: put(s, '변동 많음'); dirty = True                                   # 한꺼번에 너무 많이 바뀌어 낱개를 못 받음
        k = 0; raw = buf.raw
        while good and got.value:
            nxt, act, ln = (int.from_bytes(raw[k + j:k + j + 4], 'little') for j in (0, 4, 8)); name = raw[k + 12:k + 12 + ln].decode('utf-16-le', 'replace'); p = s + '\\' + name; low = name.lower(); parts = low.split('\\'); now = time.time()
            if parts[0] != '#recycle' and '@eadir' not in parts and ('idea_lab_db' not in parts or TRY) and parts[-1] not in SKIP and not low.endswith(TEMP) and not (act == 3 and (now - recent.get(p, 0) < 60 or os.path.isdir('\\\\' + host + '\\' + p))):
                put(p, KIND.get(act, '고침')); recent[p] = now; dirty = True
            if not nxt: break
            k += nxt
        K.ResetEvent(ev)
        if not K.ReadDirectoryChangesW(h, buf, 65536, True, 0x1B, None, ctypes.byref(ov), None): W.pop(s); state['live'].remove(s); state['lost'].append(s); dirty = True
    while left and left[0].done(): left.popleft().exception()
    if state['checking'] and not left:                                                                  # 훑기가 끝나면 바뀐 폴더에서 새 파일을 셈
        for d, m in sorted(found, key=lambda x: x[1]):
            if m <= since or m > began + 5: continue
            try: new = [e for e in os.scandir('\\\\?\\UNC\\' + host + '\\' + d) if e.is_file() and e.name.lower() not in SKIP and not e.name.lower().endswith(TEMP) and max(e.stat().st_mtime, e.stat().st_ctime) > since]
            except OSError: continue
            if not new and any(m2 > since and d2.startswith(d + '\\') for d2, m2 in found): continue            # 아래 폴더의 변동으로 이미 보이는 것은 건너뜀
            put(d + ('\\' + new[-1].name if new else ''), '추가 또는 고침' if new else '폴더 안 변동', max(1, len(new)), m, 'past'); E.sort(key=lambda e: -e['last'])
        state['checking'] = False; dirty = True
    if time.time() - asked > 5:                                                                         # 사람들이 남긴 변동 기록은 5초마다 읽음
        asked = time.time(); now_shared = ideadb.changes(30); dirty = dirty or now_shared != shared; shared = now_shared
    if len(recent) > 20000: recent.clear()
    if dirty and time.time() - saved > 2 or time.time() - saved > 20:
        del E[400:]; state['at'] = time.time(); t = OUT.with_suffix('.tmp'); t.write_text(json.dumps(dict(state=state, events=E, shared=shared[:200]), ensure_ascii=False), encoding='utf-8')
        try: os.replace(t, OUT)
        except OSError: pass
        saved = time.time(); dirty = False
        if not state['checking'] and not state['lost']: MARK.write_text(str(time.time() - 5))
    if quiet: time.sleep(.3)
