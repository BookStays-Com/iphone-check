"""Tries the live site the way someone with an iPhone does: real Safari, on Apple's own iPhone simulator. It needs a Mac with Xcode, so GitHub runs it (.github/workflows/iphone.yml), free because this repository is public.
It goes up to the payment step and never presses Pay. It holds one room for about 30 minutes, as anyone does who opens that step.
On any other computer, `python3 checks/iphone.py rehearse` walks the same way in Chromium, to try a change to this file first. That says nothing about iPhones.
Usage: python3 checks/iphone.py [rehearse] [https://www.goodvacancy.com]"""
import base64, datetime as dt, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request
ARGS = sys.argv[1:]; REHEARSE = 'rehearse' in ARGS; B = next((a for a in ARGS if a.startswith('http')), 'https://www.goodvacancy.com').rstrip('/')
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.environ.get('OUT') or HERE + '/.run/iphone'; UDID = os.environ.get('UDID', ''); PORT = int(os.environ.get('PORT', 4723)); bad = []; T0 = time.time()
SPILL = re.sub(r'^\s*//.*\n', '', open(HERE + '/spill.js').read(), flags=re.M).strip()
day = lambda n: (dt.date.today() + dt.timedelta(n)).isoformat(); mid = 45 + (1 - (dt.date.today() + dt.timedelta(45)).weekday()) % 7; TRIP = f'in={day(mid)}&out={day(mid + 2)}&guests=2'  # a Tuesday, two nights
def must(ok, what, more=''): print(f'{time.time() - T0:4.0f}s ' + ('ok    ' if ok else 'BAD   ') + what + (f': {more}' if more not in ('', None, [], {}) else ''), flush=True); ok or bad.append(what); return ok
def note(what): print(f'{time.time() - T0:4.0f}s       {what}', flush=True)

class Wrong(Exception): pass
def ask(method, path, body=None):
    # Straight to this computer: a proxy in the settings has nothing to do with it.
    r = urllib.request.Request(f'http://localhost:{PORT}{path}', method=method, data=None if body is None else json.dumps(body).encode(), headers={'content-type': 'application/json'})
    try: return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=120).read())['value']
    except urllib.error.HTTPError as e: v = json.loads(e.read()).get('value') or {}; raise Wrong(f"{v.get('error')}: {(v.get('message') or '').splitlines()[0][:200] if v.get('message') else ''}")
KEY = 'element-6066-11e4-a52e-4f735466cecf'
class Phone:
    def __init__(s, caps): v = ask('POST', '/session', {'capabilities': {'alwaysMatch': caps}}); s.id, s.caps, s.n = v['sessionId'], v['capabilities'], 0
    def do(s, method, path, body=None): return ask(method, f'/session/{s.id}{path}', body)
    def js(s, code, *args): return s.do('POST', '/execute/sync', {'script': code, 'args': list(args)})
    def go(s, path): s.do('POST', '/url', {'url': B + path})
    def path(s): return s.js('return location.pathname + location.search + location.hash')
    def until(s, code, *args, t=25, what=''):
        """Waits until this is true on the page, and gives back what it says."""
        end = time.time() + t; err = ''
        while time.time() < end:
            try:
                v = s.js(code, *args)
                if v: return v
            except Wrong as e: err = str(e)
            time.sleep(.25)
        raise Wrong(f'waited {t} seconds for {what or code[:90]} {err}'.strip())
    # The first one in sight that matches, and has these words in it if any are given.
    FIND = "const [q, t] = arguments; return [...document.querySelectorAll(q)].find(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.disabled && (!t || (e.innerText || e.getAttribute('aria-label') || '').includes(t))) || null"
    def find(s, q, t='', wait=25): return s.until(s.FIND, q, t, t=wait, what=f'{q} {t}'.strip())
    def there(s, q, t=''): return s.js(s.FIND, q, t)
    def lands(s, what, press):
        """Presses, and makes sure Safari took it for a tap. On a Mac that's too busy a tap lasts so long that Safari selects a word instead, and the page never hears of it. That's the Mac's fault, not the site's."""
        for i in range(3):
            s.js("window.__tapped = 0; addEventListener('click', () => { window.__tapped = 1 }, { capture: true, once: true })"); press(); end = time.time() + 3
            while time.time() < end:
                try:
                    if s.js('return window.__tapped ?? 1'): return True  # a new page has no such note, so the tap got there
                except Wrong: pass  # on its way to the next page
                time.sleep(.2)
            note(f"the tap on {what} never reached the page (words selected: {s.js('return getSelection().toString()')!r}), once more"); s.do('DELETE', '/actions'); s.js('getSelection().removeAllRanges()'); time.sleep(2)
        return False
    def tap(s, q, t='', wait=25):
        e = s.find(q, t, wait); what = f'{q} {t}'.strip()
        if not s.lands(what, lambda: s.do('POST', f'/element/{e[KEY]}/click', {})): must(False, f'a finger can press {what}', 'pressed by script instead, to see the rest'); s.js('arguments[0].click()', e)
        return e
    def type(s, q, text): e = s.find(q); s.do('POST', f'/element/{e[KEY]}/value', {'text': text})
    def finger(s, *spots, ms=250, hold=60):
        """One finger: down at the first spot, along the others, and up."""
        (x, y), *rest = spots; a = [{'type': 'pointerMove', 'duration': 0, 'x': int(x), 'y': int(y)}, {'type': 'pointerDown', 'button': 0}, {'type': 'pause', 'duration': hold}, *({'type': 'pointerMove', 'duration': ms, 'x': int(u), 'y': int(v)} for u, v in rest), {'type': 'pointerUp', 'button': 0}]
        s.do('POST', '/actions', {'actions': [{'type': 'pointer', 'id': 'f', 'parameters': {'pointerType': 'touch'}, 'actions': a}]})
    def shot(s, name):
        """The whole screen, Safari's own bars included."""
        s.n += 1; f = f'{OUT}/{s.n:02d}-{name}'
        if REHEARSE: open(f + '.png', 'wb').write(base64.b64decode(s.do('GET', '/screenshot'))); return
        subprocess.run(['xcrun', 'simctl', 'io', UDID, 'screenshot', '--type=png', f + '.png'], check=True, capture_output=True, timeout=60)
        subprocess.run(['sips', '-Z', '1500', '-s', 'format', 'jpeg', '-s', 'formatOptions', '70', f + '.png', '--out', f + '.jpg'], check=True, capture_output=True); os.remove(f + '.png')
    def look(s, name, picture=True):
        """What's wrong with this screen that a machine can see, and a picture for what it can't."""
        if picture: s.shot(name)
        v = s.js(f"""const seen = [...document.querySelectorAll('body *')].filter(e => {{ const c = getComputedStyle(e); return c.position === 'fixed' && c.visibility !== 'hidden' && c.opacity !== '0' && e.getClientRects().length }}).map(e => [e.className + '' || e.tagName, e.getBoundingClientRect()]), v = visualViewport
          return {{ zoom: v.scale, wide: document.documentElement.scrollWidth - document.documentElement.clientWidth, spill: ({SPILL})(), screen: [innerWidth, innerHeight, Math.round(v.height), Math.round(v.offsetTop)], cut: seen.filter(([, r]) => r.height < innerHeight * .9 && (r.bottom > innerHeight + 1 && r.top < innerHeight || r.right > innerWidth + 1 && r.left < innerWidth || r.left < -1 && r.right > 0)).map(([n, r]) => n + ' ' + Math.round(r.top) + '-' + Math.round(r.bottom)).slice(0, 4) }}""")
        must(abs(v['zoom'] - 1) < .02, f'{name}: Safari has not zoomed in by itself', '' if abs(v['zoom'] - 1) < .02 else v['zoom']); must(v['wide'] <= 0 and not v['spill'], f'{name}: nothing runs off the side', v['spill'] or max(v['wide'], 0) or ''); must(not v['cut'], f'{name}: nothing that stays on the screen is cut off', v['cut']); note(f"screen {v['screen']}"); return v

def front(g):
    g.go('/'); g.find('form.finder .go'); time.sleep(1.5); g.look('front')
    # Whatever sits on a button takes its taps.
    over = "const [q, t] = arguments, b = [...document.querySelectorAll(q)].find(e => e.getClientRects().length && e.innerText.includes(t)); b.scrollIntoView({ block: 'nearest' }); const r = b.getBoundingClientRect(), out = []; for (const x of [.03, .25, .5, .75, .97]) for (const y of [.12, .5, .88]) { const e = document.elementFromPoint(r.left + r.width * x, r.top + r.height * y); if (e && !b.contains(e)) out.push((e.className?.baseVal ?? e.className) || e.tagName) } return [...new Set(out)]"
    on = g.js(over, 'form.finder .go', 'Find rooms'); must(not on, 'nothing covers Find rooms', on)
    # Some people press slowly. Safari then selects a word in the button, unless the page says its words aren't for selecting.
    r = g.js("const r = document.querySelector('form.finder .tap').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * .65]"); g.finger(r, hold=900); time.sleep(1); word = g.js('return getSelection().toString()'); must(not word, 'a slow press on Where to? selects nothing', repr(word) if word else ''); g.shot('front-slow-press'); g.go('/')
    g.tap('form.finder .tap'); g.find('dialog.panel.place input'); time.sleep(.8); g.look('front-where')
    must(g.js("return document.activeElement.tagName") == 'INPUT', 'the place box takes the typing right away')
    g.type('dialog.panel.place input', 'Nashville'); g.find('dialog.panel.place [role=option]', 'Nashville'); time.sleep(.6); g.look('front-places')
    g.tap('dialog.panel.place [role=option]', 'Nashville'); g.find('dialog.panel.cal .btn', 'Done'); time.sleep(.6); g.look('front-dates')
    before = g.js("return document.querySelector('dialog.panel.cal .months').scrollTop"); w, h = g.js('return [innerWidth, innerHeight]'); g.finger((w / 2, h * .7), (w / 2, h * .4)); time.sleep(1)
    must(g.js("return document.querySelector('dialog.panel.cal .months').scrollTop") != before and g.js('return scrollY') < h, 'a finger moves the calendar, not the page behind it')
    g.tap('dialog.panel.cal .btn', 'Done'); time.sleep(.5); g.shot('front-filled'); g.tap('form.finder .go', 'Find rooms'); time.sleep(.6); g.shot('front-searching')
    t = time.time(); g.until("return document.querySelectorAll('article.hotel').length > 3 && /\\$\\d/.test(document.querySelector('article.hotel').innerText)", t=40, what='hotels with prices'); note(f'hotels with prices after {time.time() - t:.0f} seconds'); time.sleep(1.5); g.look('list')
    g.finger((w / 2, h * .75), (w / 2, h * .25)); time.sleep(1.2); g.look('list-scrolled')

def photos(g):
    g.go(f'/hotels/scottsdale-az?{TRIP}'); g.find('article.hotel h2 a'); time.sleep(3); g.tap('article.hotel h2 a'); g.find('.gallery .strip button'); note('hotel: ' + g.path()); time.sleep(2.5); g.look('hotel')
    # A swipe through the photos on the page, then a tap on one.
    r = g.js("const r = document.querySelector('.gallery .strip').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]"); y = r[1] + r[3] / 2; g.finger((r[0] + r[2] * .85, y), (r[0] + r[2] * .15, y), ms=180); time.sleep(1.2)
    must(g.js("return document.querySelector('.gallery .strip').scrollLeft") > r[2] * .5, 'a swipe goes to the next photo on the page', g.js("return document.querySelector('.gallery .nth')?.innerText"))
    g.lands('the photo on the page', lambda: g.finger((r[0] + r[2] / 2, y))); g.find('dialog.sheet .all-photos button'); time.sleep(1.5); g.look('photos-all')
    # The second photo: the first can sit under the row of room names. A finger goes to a place on the screen, so nothing gets scrolled out of the way for it.
    p = g.js("const r = document.querySelectorAll('dialog.sheet .all-photos button')[1].getBoundingClientRect(); return [r.left + r.width * .5, Math.min(r.top + r.height * .5, innerHeight - 90)]"); g.lands('the second photo', lambda: g.finger(p)); g.find('dialog.bp-box .bp-top'); time.sleep(1.5); g.look('photo-big')
    size = "const b = document.querySelector('dialog.bp-box'), r = b.getBoundingClientRect(), i = [...b.querySelectorAll('li img')].map(e => e.getBoundingClientRect()).find(q => q.left < innerWidth / 2 && q.right > innerWidth / 2) ?? { width: 0 }, x = b.querySelector('[aria-label=Close]').getBoundingClientRect(); return { box: [r.left, r.top, r.width, r.height].map(Math.round), screen: [innerWidth, innerHeight], photo: Math.round(i.width), close: [x.left, x.top, x.width, x.height].map(Math.round), near: !!b.querySelector('.bp-near') }"
    v = g.js(size); note(f'big photo {v}'); must(v['box'][2] >= v['screen'][0] - 1 and v['box'][3] >= v['screen'][1] - 1, 'the big photo fills the screen', v['box']); must(v['photo'] > v['screen'][0] * 1.5, 'it opens zoomed in on the spot that was pressed'); must(v['close'][1] >= 0 and v['close'][0] + v['close'][2] <= v['screen'][0] and min(v['close'][2:]) >= 44, 'the cross to close it is on the screen and big enough', v['close'])
    w, h = v['screen']; left = "return document.querySelector('.bp-near')?.scrollLeft ?? -1"; a = g.js(left); g.finger((w * .6, h / 2), (w * .4, h / 2)); time.sleep(.9); b = g.js(left); must(b != a and b >= 0, 'a finger moves around in the zoomed photo', f'{a:.0f} to {b:.0f}')
    g.lands('the big photo', lambda: g.finger((w / 2, h / 2))); time.sleep(.8); v = g.js(size); must(not v['near'], 'a tap shows the whole photo again'); g.look('photo-whole')
    g.finger((w * .85, h / 2), (w * .15, h / 2), ms=180); time.sleep(1.2); at = g.js("return document.querySelector('.bp-top .num span[aria-hidden]').innerText"); must(at.startswith('3 /'), 'a swipe goes to the next big photo', at)
    g.lands('the big photo', lambda: g.finger((w / 2, h / 2))); time.sleep(.8); must(g.js(size)['near'], 'a tap on that one zooms in'); g.shot('photo-second-zoomed')
    g.tap('dialog.bp-box [aria-label=Close]'); time.sleep(.8); must(not g.there('dialog.bp-box') and g.there('dialog.sheet .all-photos'), 'closing it goes back to all the photos'); g.tap('dialog.sheet .x'); time.sleep(.8); must(not g.there('dialog.sheet'), 'and closing those goes back to the hotel'); g.look('hotel-after')
    must(g.js("return getComputedStyle(document.documentElement).overflow") != 'hidden', 'the page can be scrolled again')

def pay(g):
    """The room, the last look, the details and the ways to pay. If one room's seller says no, the next hotel's gets a try."""
    g.go(f'/hotels/scottsdale-az?{TRIP}'); g.find('article.hotel h2 a'); time.sleep(3); links = g.js("return [...document.querySelectorAll('article.hotel h2 a')].map(a => a.getAttribute('href')).slice(0, 4)")
    for i, to in enumerate(links):
        g.go(to); g.tap('article.rs-card .rs-go', wait=40); g.find('button', 'Review my stay'); time.sleep(.8); i or g.look('rates'); g.tap('button', 'Review my stay')
        try: g.until("return !document.querySelector('.rs-spin') && [...document.querySelectorAll('button')].some(b => b.getClientRects().length && !b.disabled && /Continue (to checkout|with this room)/.test(b.innerText))", t=40, what='the held room')
        except Wrong as e: note(f'{to.split("?")[0]}: {e}'); continue
        time.sleep(.6); g.look('review'); g.tap('button', 'Continue')
        try: g.find('input[name=firstName]', wait=40); break
        except Wrong as e: note(f'{to.split("?")[0]}: {e}')
    else: raise Wrong('no room could be held')
    time.sleep(1); g.look('details'); g.tap('input[name=firstName]'); time.sleep(.8); g.look('details-typing')
    for k, v in (('firstName', 'Test'), ('lastName', 'Guest'), ('email', 'support@goodvacancy.com'), ('phone', '6025550134')): g.type(f'input[name={k}]', v)
    g.tap('input[name=agree]'); must(g.js("return document.querySelector('input[name=agree]').checked"), 'a tap ticks the box'); time.sleep(.3); g.shot('details-filled'); g.tap('.go-on')
    g.until("return location.pathname.includes('/checkout/') && document.querySelector('.rp-form:not(.rp-tucked), #pay iframe')", t=60, what='the ways to pay'); time.sleep(4); own = g.js("return !!document.querySelector('.rp-form:not(.rp-tucked)')"); must(own, "our own list of ways to pay shows, not Nuitee's form"); g.look('payment-top')
    note('Apple Pay on this phone: ' + str(g.js("try { return [ApplePaySession.canMakePayments(), !![...document.querySelectorAll('.rp-way')].find(e => e.innerText.includes('Apple'))].join(', on the page: ') } catch (e) { return String(e) }")))
    if own:
        g.js("document.querySelector('.rp-form').scrollIntoView({ block: 'start' }); scrollBy(0, -70)"); time.sleep(1); g.look('payment-ways'); frames = g.js("return [...document.querySelectorAll('.rp-form iframe')].filter(f => f.getBoundingClientRect().height > 40)"); note(f'{len(frames)} frames with something in them')
        for f in frames:
            g.do('POST', '/frame', {'id': f})
            try: n = g.js("return [...document.querySelectorAll('input')].filter(e => e.getClientRects().length).map(e => [e.name, getComputedStyle(e).fontSize])")
            except Wrong as e: n = []; note(str(e))
            note(f'fields: {n}')
            if any(k == 'number' for k, _ in n):
                # Only a finger in the box, to see what Safari does with the keyboard. Nothing is typed, and Pay isn't touched.
                try: g.tap('input[name=number]', wait=5)
                except Wrong as e: must(False, 'a tap lands in the card number', e)
                time.sleep(1.2); must(g.js('return document.activeElement?.name') == 'number', 'a tap lands in the card number'); g.do('POST', '/frame', {'id': None}); g.look('payment-card'); break
            g.do('POST', '/frame', {'id': None})
        g.do('POST', '/frame', {'id': None}); g.js("document.querySelector('.rp-go').scrollIntoView({ block: 'center' })"); time.sleep(1); g.look('payment-button'); b = g.js("const b = document.querySelector('.rp-go'), r = b.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [b.innerText.trim(), b.contains(e)]"); must(b[1] and 'pay' in b[0].lower(), 'the pay button can be reached. It is not pressed', b[0])

if __name__ == '__main__':
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    if REHEARSE: d, caps = ['chromedriver', f'--port={PORT}'], {'browserName': 'chrome', 'goog:chromeOptions': {'binary': os.environ.get('CHROME', '/opt/pw-browsers/chromium'), 'args': ['--headless=new', '--no-sandbox'], 'mobileEmulation': {'deviceMetrics': {'width': 402, 'height': 700, 'pixelRatio': 1, 'touch': True}, 'userAgent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.4 Mobile/15E148 Safari/604.1 bot'}}}
    else: d, caps = ['safaridriver', '--diagnose', '-p', str(PORT)], {'browserName': 'safari', 'platformName': 'ios', 'safari:useSimulator': True, 'safari:deviceUDID': UDID}
    p = g = None; sim = lambda *a: REHEARSE or subprocess.run(['xcrun', 'simctl', *a], capture_output=True, timeout=60)
    try:
        for i in range(3):
            p = subprocess.Popen(d, stdout=open(OUT + '/driver.log', 'a'), stderr=subprocess.STDOUT)
            for _ in range(40):
                try: ask('GET', '/status'); break
                except (OSError, urllib.error.URLError, Wrong): time.sleep(.5)
            try: g = Phone(caps); break
            except (OSError, urllib.error.URLError, Wrong) as e:
                # Safari in a phone that's still busy doesn't answer. A picture shows what it's doing, and it gets a fresh start.
                note(f'no session yet: {e}'); p.terminate(); p.wait()
                try: REHEARSE or Phone.shot(type('Blind', (), {'n': i})(), 'no-session'); sim('terminate', UDID, 'com.apple.mobilesafari'); sim('launch', UDID, 'com.apple.mobilesafari'); time.sleep(8)
                except Exception as x: note(repr(x)[:200])
        if not g: raise SystemExit('The browser never answered.')
        note(f"{g.caps.get('browserName')} {g.caps.get('browserVersion')} on {g.caps.get('safari:deviceName') or g.caps.get('platformName')} {g.caps.get('safari:platformVersion') or ''}"); g.go('/'); must(g.js('return navigator.webdriver') is True, "the site knows this visit is ours, so it isn't counted"); note(g.js('return navigator.userAgent'))
        for part in (front, photos, pay):
            if os.environ.get('ONLY') and part.__name__ not in os.environ['ONLY']: continue
            try: part(g)
            except Exception as e:
                must(False, f'{part.__name__} stopped early', repr(e)[:300])
                try: g.do('POST', '/frame', {'id': None}); note(g.path()); g.shot(part.__name__ + '-stopped')
                except Exception as x: note(repr(x)[:200])
    finally:
        try: g and g.do('DELETE', '')
        except Exception: pass
        p and p.terminate()
    print('\nNothing found by machine. Now look at the pictures.' if not bad else f'\n{len(bad)} things need a look.'); sys.exit(bool(bad))
