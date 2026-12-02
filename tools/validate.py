# data.json 검사기. 매일 갱신한 뒤 올리기 전에 반드시 돌린다.
#   python3 validate.py [data.json] [--today 2026-12-01]
# 문제가 하나라도 있으면 "FAIL" 줄을 찍고 종료 코드 1로 끝난다(이때는 올리지 않는다).
import json, re, sys, datetime, pathlib

path = pathlib.Path(__file__).parent / 'data.json'
today = None
args = sys.argv[1:]
while args:
    a = args.pop(0)
    if a == '--today': today = args.pop(0)
    else: path = pathlib.Path(a)
if today is None:
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')   # 한국 날짜

errs, warns = [], []
def err(m): errs.append(m)
def warn(m): warns.append(m)
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
def is_date(s):
    if not isinstance(s, str) or not DATE.match(s): return False
    try: datetime.date.fromisoformat(s); return True
    except ValueError: return False
def days(a, b): return (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days

try:
    d = json.loads(path.read_text(encoding='utf-8'))
except Exception as e:
    print('FAIL JSON으로 읽을 수 없다:', e); sys.exit(1)

def text_ok(where, s, lo=1, hi=400):
    if not isinstance(s, str) or not (lo <= len(s.strip()) <= hi): err(f'{where}: 글자 수가 {lo}~{hi} 밖이거나 문자열이 아니다'); return
    if '<' in s or '>' in s: err(f'{where}: < > 는 쓸 수 없다')

if d.get('schema') != 1: err('schema는 1이어야 한다')
if not is_date(d.get('updated')): err('updated는 YYYY-MM-DD 날짜여야 한다')
elif d['updated'] > today: err(f"updated({d['updated']})가 오늘({today})보다 뒤다")
tiers = d.get('tiers')
if not (isinstance(tiers, list) and tiers and all(isinstance(x, int) and not isinstance(x, bool) for x in tiers) and tiers == sorted(set(tiers), reverse=True) and tiers[0] == 10000 and tiers[-1] >= 3000): err('tiers는 10000에서 시작해 작아지는 정수 목록이어야 한다(예: [10000, 7000, 5000])'); tiers = [10000]
TOP = tiers[0]
if not isinstance(d.get('notice', ''), str) or len(d.get('notice', '')) > 200 or '<' in d.get('notice', ''): err('notice는 200자 이하 문자열')
apps, passes, regions = d.get('apps', {}), d.get('passes', {}), d.get('regions', {})
for k, a in apps.items():
    if not re.match(r'^[a-z0-9]+$', k): err(f'apps.{k}: 키는 영문 소문자와 숫자')
    text_ok(f'apps.{k}.name', a.get('name'), 1, 20); text_ok(f'apps.{k}.short', a.get('short'), 1, 8)
for k, p in passes.items():
    if p.get('app') not in apps: err(f'passes.{k}.app이 apps에 없다')
    text_ok(f'passes.{k}.name', p.get('name'), 1, 20); text_ok(f'passes.{k}.fee', p.get('fee'), 1, 30)
for k, n in regions.items():
    if not re.match(r'^[a-z0-9-]+$', k): err(f'regions.{k}: 키는 영문 소문자·숫자·붙임표')
    text_ok(f'regions.{k}', n, 1, 20)

seen = set()
def common(kind, x):
    w = f"{kind} {x.get('id')}"
    if not isinstance(x.get('id'), str) or not re.match(r'^[a-z0-9-]{3,60}$', x['id']): err(f'{w}: id는 영문 소문자·숫자·붙임표 3~60자')
    if x.get('id') in seen: err(f'{w}: id가 겹친다')
    seen.add(x.get('id'))
    if x.get('app') not in apps: err(f'{w}: app이 apps에 없다')
    text_ok(w + ' title', x.get('title'), 2, 40)
    if not is_date(x.get('start')): err(f'{w}: start 날짜가 틀렸다')
    if not is_date(x.get('checked')): err(f'{w}: checked 날짜가 틀렸다')
    elif x['checked'] > today: err(f'{w}: checked가 오늘보다 뒤다')
    end = x.get('end')
    if end is None:
        if not isinstance(x.get('life'), int) or not (1 <= x['life'] <= 60): err(f'{w}: end가 없으면 life(1~60일)가 있어야 한다. 갱신이 멈춰도 스스로 사라지게 하기 위해서다')
    else:
        if not is_date(end): err(f'{w}: end 날짜가 틀렸다')
        elif is_date(x.get('start')) and end < x['start']: err(f'{w}: end가 start보다 앞이다')
        elif end < today: warn(f'{w}: 이미 끝난 항목이다({end}). 지워도 된다')
    if x.get('region') is not None and x.get('region') not in regions: err(f'{w}: region이 regions에 없다')
    if 'always' in x and not isinstance(x['always'], bool): err(f'{w}: always는 true/false')
    if x.get('conf') not in ('official', 'press', 'unverified'): err(f'{w}: conf는 official·press·unverified 중 하나')
    src = x.get('src')
    if not isinstance(src, list): err(f'{w}: src는 목록이어야 한다'); src = []
    if x.get('conf') != 'unverified' and not any(isinstance(s, dict) and str(s.get('url', '')).startswith('https://') for s in src): err(f'{w}: 확인된 항목에는 https 주소가 있는 출처가 하나 이상 있어야 한다')
    for s in src:
        if not isinstance(s, dict): err(f'{w}: src 항목이 틀렸다'); continue
        text_ok(w + ' src.name', s.get('name'), 2, 40)
        u = s.get('url', '')
        if u and not re.match(r'^https://[^\s"<>]+$', u): err(f'{w}: 출처 주소는 https:// 로 시작해야 한다')

def total_of(r):
    food = extra = 0; unknown = 0
    for l in r['lines']:
        v = l.get('won')
        if v is None: unknown += 1; continue
        if l['t'] in ('menu', 'disc'): food += v
        else: extra += v
    return max(0, food) + extra, unknown

routes = d.get('routes', []); events = d.get('events', [])
if not isinstance(routes, list) or not isinstance(events, list): err('routes와 events는 목록이어야 한다'); routes, events = [], []
for r in routes:
    common('route', r); w = f"route {r.get('id')}"
    text_ok(w + ' menu', r.get('menu'), 2, 80); text_ok(w + ' caveat', r.get('caveat'), 2, 200)
    if r.get('pass') is not None and r.get('pass') not in passes: err(f'{w}: pass가 passes에 없다')
    if r.get('hideIfPass') is not None and r.get('hideIfPass') not in passes: err(f'{w}: hideIfPass가 passes에 없다')
    if not isinstance(r.get('first'), bool): err(f'{w}: first는 true/false')
    if r.get('conf') == 'unverified': err(f'{w}: 미확인(unverified) 항목은 길에 넣지 않는다. events로 옮긴다')
    how = r.get('how')
    if not isinstance(how, list) or not (1 <= len(how) <= 5): err(f'{w}: how는 1~5줄')
    else:
        for h in how: text_ok(w + ' how', h, 2, 120)
    lines = r.get('lines')
    if not isinstance(lines, list) or not (1 <= len(lines) <= 6): err(f'{w}: lines는 1~6줄'); continue
    ok = True
    for l in lines:
        if not isinstance(l, dict) or l.get('t') not in ('menu', 'disc', 'fee', 'etc'): err(f'{w}: 줄의 t는 menu·disc·fee·etc'); ok = False; continue
        text_ok(w + ' line.label', l.get('label'), 1, 30)
        v = l.get('won')
        if v is None:
            text_ok(w + ' line.hint', l.get('hint'), 2, 60)
        elif not isinstance(v, int) or isinstance(v, bool): err(f'{w}: won은 정수이거나 null'); ok = False
        elif l['t'] == 'disc' and v > 0: err(f'{w}: 할인(disc)은 0 이하'); ok = False
        elif l['t'] != 'disc' and v < 0: err(f'{w}: 할인이 아닌 줄은 0 이상'); ok = False
        elif abs(v) > 100000: err(f'{w}: 금액이 너무 크다'); ok = False
    if not any(isinstance(l, dict) and l.get('t') == 'menu' for l in lines): err(f'{w}: 음식값(menu) 줄이 있어야 한다'); ok = False
    if not any(isinstance(l, dict) and l.get('t') == 'fee' for l in lines): err(f'{w}: 배달비(fee) 줄이 있어야 한다. 0원이면 0을 적는다'); ok = False
    if ok:
        t, u = total_of(r)
        if t > TOP + 2000: warn(f'{w}: 합계 {t}원은 {TOP + 2000:,}원을 넘어 화면에 나오지 않는다. events로 옮기는 편이 낫다')
for e in events:
    common('event', e); w = f"event {e.get('id')}"
    text_ok(w + ' text', e.get('text'), 10, 400); text_ok(w + ' cut', e.get('cut'), 5, 200)

def alive(x):
    if x.get('start', '') > today: return 'soon'
    if x.get('end'): return 'on' if x['end'] >= today else 'gone'
    return 'on' if days(x['checked'], today) <= x.get('life', 30) else 'gone'

if errs:
    for m in errs: print('FAIL', m)
    for m in warns: print('warn', m)
    sys.exit(1)
for m in warns: print('warn', m)
print(f"OK  {path.name}  갱신 {d['updated']}  기준일 {today}  길 {len(routes)}  행사 {len(events)}")
for r in routes:
    t, u = total_of(r); a = alive(r)
    kind = ('확인 필요' if t <= TOP else '확인 전에도 넘음') if u else ('통과' if t <= TOP else ('아깝다' if t <= TOP + 2000 else '초과'))
    print(f"  [{a:4}] {apps[r['app']]['short']:5} {r['title']}: {t:,}원" + (' + 미확인 %d줄' % u if u else '') + f' → {kind}' + (f" (지역 {regions[r['region']]})" if r.get('region') else ''))
