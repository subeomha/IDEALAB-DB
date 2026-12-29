# 작업표시줄에 연구실 로고로 보이고, 고정해도 로고와 실행 명령이 남게 한다. 창(panel.py)과 설치(setup.py)가 함께 쓴다.
# 앱 창은 Edge가 띄우므로 그대로 고정하면 Edge로 고정된다. 창과 바로가기에 같은 앱 이름표(ID)와 다시 실행할 명령, 그림, 이름을 적어 이를 막는다.
import ctypes, uuid, sys, pathlib
from ctypes import wintypes as wt
HERE = pathlib.Path(__file__).resolve().parent; ID = 'IdeaLab.SharedDB'; NAME = 'IDEA LAB DB'; ICON = HERE / 'web' / 'icon.ico'
RUN = next((p for p in [pathlib.Path(sys.executable).with_name('pythonw.exe')] if p.exists()), pathlib.Path(sys.executable)); ARGS = f'-X utf8 "{HERE / "panel.py"}"'
GUID = ctypes.c_byte * 16; guid = lambda s: GUID.from_buffer_copy(uuid.UUID(s).bytes_le)
KEY = type('KEY', (ctypes.Structure,), {'_fields_': [('set', GUID), ('id', wt.DWORD)]}); VALUE = type('VALUE', (ctypes.Structure,), {'_fields_': [('kind', ctypes.c_ushort), ('gap', ctypes.c_ushort * 3), ('text', ctypes.c_wchar_p), ('rest', ctypes.c_void_p)]})
STORE = guid('886d8eeb-8cf2-4446-8d02-cdba1dbdcf99'); key = lambda n: KEY(guid('9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3'), n)      # 2 다시 실행할 명령, 3 그림, 4 이름, 5 앱 이름표
S = ctypes.WinDLL('shell32'); S.SHGetPropertyStoreForWindow.argtypes = [wt.HWND, ctypes.c_void_p, ctypes.c_void_p]; S.SHGetPropertyStoreFromParsingName.argtypes = [wt.LPCWSTR, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]; ctypes.WinDLL('ole32').CoInitialize(None)
# 속성 저장소의 기능을 번호로 부름: 2 놓기, 5 읽기, 6 쓰기, 7 저장
use = lambda p, n, *a: ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *[ctypes.c_void_p] * len(a))(ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[n])(p, *[ctypes.byref(x) for x in a])
opened = lambda get: (lambda p: p if get(ctypes.byref(p)) >= 0 and p.value else None)(ctypes.c_void_p())
window = lambda h: opened(lambda out: S.SHGetPropertyStoreForWindow(h, ctypes.byref(STORE), out)); file = lambda f: opened(lambda out: S.SHGetPropertyStoreFromParsingName(str(f), None, 2, ctypes.byref(STORE), out))
read = lambda p, n: (lambda v: v.text if p and use(p, 5, key(n), v) >= 0 and v.kind == 31 else '')(VALUE())
write = lambda p, rows: p is not None and all([use(p, 6, key(n), VALUE(31, (0, 0, 0), t)) >= 0 for n, t in rows]) and use(p, 7) >= 0
close = lambda p: p and use(p, 2)
# 앱 이름표는 맨 뒤에 씀. 이름표가 바뀔 때 윈도가 나머지 값을 다시 읽음
mark = lambda h: (lambda p: (read(p, 5) == ID or write(p, [(2, f'"{RUN}" {ARGS}'), (4, NAME), (3, f'{ICON},0'), (5, ID)]), close(p))[0])(window(h))
stamp = lambda f: (lambda p: (write(p, [(5, ID)]), close(p))[0])(file(f))
