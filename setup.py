# IDEA LAB DB 설치. 이 컴퓨터가 쓰던 NAS를 찾고(못 찾으면 주소를 묻고), 이름을 묻고, 바로가기를 만들고, 작업표시줄에 고정한 뒤 창을 띄운다. install.cmd 가 부른다.
#   python -X utf8 setup.py            설치(관리자 확인 창이 한 번 뜸)
#   python -X utf8 setup.py --host 주소 --who 이름 --no-pin --no-start      묻지 않고 설치, 고정과 창 띄우기는 뺌
#   python -X utf8 setup.py --dry      무엇을 바꾸는지만 보여 줌
#   python -X utf8 setup.py --undo     고정과 바로가기 되돌리기
# 윈도에는 프로그램이 몰래 자기를 고정하는 기능이 없다. 그래서 마이크로소프트가 안내하는 작업표시줄 배치 정책을 쓴다.
# 이미 다른 배치 정책이 있는 컴퓨터에서는 아무것도 바꾸지 않는다. 고정된 뒤에는 각자 고정을 풀 수 있다(PinGeneration).
import sys, os, re, time, json, ctypes, pathlib, subprocess, threading, winreg as R
sys.dont_write_bytecode = True; import taskbar as T, ideadb
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
LINK = pathlib.Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs' / (T.NAME + '.lnk'); XML = pathlib.Path(os.environ['PROGRAMDATA']) / T.NAME / 'taskbar.xml'; POLICY = r'SOFTWARE\Policies\Microsoft\Windows\Explorer'
dry, undo, admin = ('--dry' in sys.argv), ('--undo' in sys.argv), ('--admin' in sys.argv); LAYOUT = f'''<?xml version="1.0" encoding="utf-8"?>
<LayoutModificationTemplate
    xmlns="http://schemas.microsoft.com/Start/2014/LayoutModification"
    xmlns:defaultlayout="http://schemas.microsoft.com/Start/2014/FullDefaultLayout"
    xmlns:start="http://schemas.microsoft.com/Start/2014/StartLayout"
    xmlns:taskbar="http://schemas.microsoft.com/Start/2014/TaskbarLayout"
    Version="1">
  <CustomTaskbarLayoutCollection>
    <defaultlayout:TaskbarLayout>
      <taskbar:TaskbarPinList>
        <taskbar:DesktopApp DesktopApplicationLinkPath="%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\{T.NAME}.lnk" PinGeneration="1"/>
      </taskbar:TaskbarPinList>
    </defaultlayout:TaskbarLayout>
  </CustomTaskbarLayoutCollection>
</LayoutModificationTemplate>
'''
TOP = {R.HKEY_LOCAL_MACHINE: 'HKLM\\', R.HKEY_CURRENT_USER: 'HKCU\\'}; value = lambda hive, name, at=POLICY: (lambda m: m[1].strip() if m else None)(re.search(r'REG_\w+[ \t]+(.+)', subprocess.run(['reg', 'query', TOP[hive] + at, '/v', name], capture_output=True, creationflags=0x08000000).stdout.decode('mbcs', 'replace')))
files = [value(h, 'StartLayoutFile') for h in (R.HKEY_LOCAL_MACHINE, R.HKEY_CURRENT_USER)]; ours = files[0] == str(XML); others = [f for f in files if f and f != str(XML)] + (['다른 배치 정책'] if not ours and any(value(h, 'LockedStartLayout') for h in (R.HKEY_LOCAL_MACHINE, R.HKEY_CURRENT_USER)) else [])
w = sys.getwindowsversion(); ubr = R.QueryValueEx(R.OpenKey(R.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Windows NT\CurrentVersion'), 'UBR')[0]; fits = w.build > 26100 or w.build == 26100 and ubr >= 7705      # 고정을 각자 풀 수 있는 기능이 확실히 들어 있는 판만

# ───────── 관리자 확인 뒤: 정책 두 값과 배치 파일 하나만 씀 ─────────
if admin:
    if others: sys.exit(2)
    if undo:
        if ours:
            k = R.OpenKey(R.HKEY_LOCAL_MACHINE, POLICY, 0, R.KEY_SET_VALUE); R.DeleteValue(k, 'StartLayoutFile'); R.DeleteValue(k, 'LockedStartLayout'); XML.unlink(missing_ok=True)
    else:
        XML.parent.mkdir(exist_ok=True); XML.write_text(LAYOUT, encoding='utf-8'); k = R.CreateKeyEx(R.HKEY_LOCAL_MACHINE, POLICY, 0, R.KEY_SET_VALUE); R.SetValueEx(k, 'StartLayoutFile', 0, R.REG_EXPAND_SZ, str(XML)); R.SetValueEx(k, 'LockedStartLayout', 0, R.REG_DWORD, 1)
    sys.exit(0)

BY_HAND = '직접 고정: 창을 띄우고 작업표시줄의 로고를 오른쪽 클릭 → 작업 표시줄에 고정'
if dry:
    print('시작 메뉴 바로가기:', LINK, '\n배치 파일:', XML, '\n정책:', 'HKLM\\' + POLICY, '(StartLayoutFile, LockedStartLayout)', '\n윈도 판:', f'{w.build}.{ubr}', '자동 고정 가능' if fits else '자동 고정 안 됨. ' + BY_HAND, '\n지금 정책:', others or ('이 프로그램' if ours else '없음'), '\n\n' + LAYOUT); sys.exit(0)

# ───────── NAS 주소와 이름 ─────────
given = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv and sys.argv.index(k) + 1 < len(sys.argv) else ''; old = ideadb.conf()
if not undo:
    ask = '--host' not in sys.argv; host = given('--host') or old.get('host', ''); good = lambda h: bool(re.fullmatch(r'[0-9A-Za-z][0-9A-Za-z.-]*', h)); view = lambda h: pathlib.Path('\\\\' + h + '\\' + ideadb.FIRST, '_db', 'view.json')
    if ask:      # 네트워크 드라이브와 전에 연 네트워크 폴더의 컴퓨터 이름만 모아, 조회용 폴더가 있는 곳을 고름. 처음 보는 주소는 뒤지지 않음
        text = b'\n'.join(subprocess.run(c, capture_output=True, creationflags=0x08000000).stdout for c in (['net', 'use'], ['reg', 'query', r'HKCU\Network', '/s', '/v', 'RemotePath'], ['reg', 'query', r'HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\MountPoints2'])).decode('mbcs', 'replace')
        seen = list(dict.fromkeys(h.lower() for h in [host] + re.findall(r'(?:\\\\|\\##)([0-9A-Za-z][0-9A-Za-z.-]*)[\\#]', text) if good(h))); found = set()
        jobs = [threading.Thread(target=lambda h=h: os.path.isfile(view(h)) and found.add(h), daemon=True) for h in seen]; [k.start() for k in jobs]; end = time.time() + 8; [k.join(max(0, end - time.time())) for k in jobs]      # 꺼져 있는 곳 때문에 오래 멈추지 않게 8초까지만 기다림
        hit = [h for h in seen if h in found]; host = hit[0] if hit else host
        if len(hit) == 1: ask = False; print('NAS 찾기: 완료(' + host + ')')
    while True:
        if ask: host = (input(f'NAS 주소{" [" + host + "]" if host else ""}: ').strip() or host).strip('\\/ ')
        first = view(host) if good(host) else None
        if first and os.path.isfile(first): break
        print('NAS 연결 실패: ' + (host or '주소 없음'))
        if '--host' in sys.argv: sys.exit(1)
        ask = True
        if first:
            print('열린 탐색기에서 NAS 로그인 후 다시 입력'); subprocess.Popen(['explorer', '\\\\' + host])      # 로그인 창은 윈도가 띄움. 비밀번호는 이 프로그램이 받지 않음
    name = old.get('who') or os.environ.get('USERNAME', ''); who = given('--who') or (input(f'이름(변동 기록에 표시) [{name}]: ').strip() if '--host' not in sys.argv else '') or name
    ideadb.CONF.write_text(json.dumps(dict(old, host=host, indexes=json.loads(first.read_text(encoding='utf-8'))['indexes'], who=who, program=str(T.HERE), python=str(sys.executable)), ensure_ascii=False, indent=1), encoding='utf-8')
    n = len(ideadb.view().get('groups', [])); print(f'NAS 연결: 완료(자료 {n}건)')

# ───────── 바로가기 ─────────
if undo: LINK.unlink(missing_ok=True); print('시작 메뉴 바로가기: 삭제')
else:
    q = lambda s: "'" + str(s).replace("'", "''") + "'"; LINK.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['powershell', '-NoProfile', '-Command', f'$l=(New-Object -ComObject WScript.Shell).CreateShortcut({q(LINK)});$l.TargetPath={q(T.RUN)};$l.Arguments={q(T.ARGS)};$l.WorkingDirectory={q(T.HERE)};$l.IconLocation={q(str(T.ICON) + ",0")};$l.Save()'], check=True)
    print('시작 메뉴 바로가기: ' + ('완료' if T.stamp(LINK) else '만들었으나 앱 이름표 없음'))

# ───────── 작업표시줄 고정 ─────────
if '--no-pin' in sys.argv: pass
elif others and not undo: print('작업표시줄 자동 고정: 건너뜀(이 컴퓨터에 다른 정책이 있음). ' + BY_HAND)
elif not fits and not undo: print('작업표시줄 자동 고정: 건너뜀(이 윈도 판은 지원 안 함). ' + BY_HAND)
elif ours != undo: print('작업표시줄 자동 고정: ' + ('해제할 것 없음' if undo else '이미 설정됨'))
else:
    print('관리자 확인 창에서 "예" 선택'); run = ctypes.WinDLL('shell32').ShellExecuteW(None, 'runas', str(T.RUN), f'-X utf8 "{pathlib.Path(__file__).resolve()}" --admin' + (' --undo' if undo else ''), str(T.HERE), 0); end = time.time() + 20
    while run > 32 and time.time() < end and (value(R.HKEY_LOCAL_MACHINE, 'StartLayoutFile') == str(XML)) == undo: time.sleep(.5)
    done = (value(R.HKEY_LOCAL_MACHINE, 'StartLayoutFile') == str(XML)) != undo
    print('작업표시줄 자동 고정: ' + (('해제됨' if undo else '설정됨. 윈도 로그아웃 후 적용') if done else '안 됨(관리자 확인 필요). ' + BY_HAND))
if not undo and '--no-start' not in sys.argv: subprocess.Popen([str(T.RUN), '-X', 'utf8', str(T.HERE / 'panel.py')], cwd=str(T.HERE)); print('창 실행: 완료')
