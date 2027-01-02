"""휴대폰 조종 페이지를 트리 없이 PC에서 띄운다.  python 03_Software/web_preview.py [포트]

03_Software/firmware/src/page.hpp를 그대로 보여 주고, /api는 트리인 척 대답한다(알람도 울린다). page.hpp를 저장하면 열린 페이지가 저절로 새로 고쳐진다.
캐럴은 버저 소리를 흉내 내서 PC 스피커로 튼다. songs.h를 바꾸면 다시 실행해야 한다.
/wifi는 받은 것을 버리고 대답만 한다.
"""
import json, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

SRC = Path(__file__).resolve().parents[2] / "03_Software/firmware/src"
PAGE = SRC / "page.hpp"
RELOAD = "<script>{let v;setInterval(async()=>{try{const n=await(await fetch('/__v')).text();if(v&&v!==n)location.reload();v=n}catch(e){}},700)}</script>"


def text(name): return (SRC / name).read_text(encoding="utf8")
def page(): return re.search(r'PAGE\[\] = R"HTML\((.*?)\)HTML"', PAGE.read_text(encoding="utf8"), re.S).group(1)


FXN = re.findall(r'"([^"]*)"', re.search(r"NAMES\[[^]]*\] = \{(.*?)\};", text("state.hpp"), re.S).group(1))
SONGS = [(n, float(s)) for n, s in re.findall(r'\{"([^"]*)", SCORE\d+, \d+, ([\d.]+)f', text("songs.h"))][:int(re.search(r"SONGS = (\d+)", text("songs.h")).group(1))]
SCORES = [[[int(ms), int(p), int(v) & 127, int(v) >> 7] for ms, p, v in re.findall(r"\{(\d+),(\d+),(\d+)\}", body)] for body in re.findall(r"SCORE\d+\[\] = \{(.*?)\};", text("songs.h"))]
# 버저 흉내는 미리보기(preview_template.html)의 것을 가져다 쓴다. 페이지가 받는 /api 대답을 엿보고 곡과 소리 크기를 따라간다(크기는 PC에서 들리게 비례로 했다. 트리의 곡선과 다르다)
BUZZ = re.search(r"^const hits = .*?(?=^const hush)", (Path(__file__).resolve().parents[2] / "01_Documents/src/scripts/preview_template.html").read_text(encoding="utf8"), re.S | re.M).group(0)
SOUND = """<script>(async()=>{const FS=32000,bufs={},G={songs:await(await fetch("/__songs")).json()};let ac,node,vol,now=-1;
""" + BUZZ + """
addEventListener("pointerdown",()=>{if(!ac){ac=new AudioContext({sampleRate:FS});vol=ac.createGain();vol.connect(ac.destination)}ac.resume()},true);
const get=window.fetch;window.fetch=async(...a)=>{const r=await get(...a);if(String(a[0]).startsWith("/api"))r.clone().json().then(s=>{if(!ac)return;vol.gain.value=s.vol/100;if(s.play===now)return;now=s.play;node?.stop();node=null;if(now<0)return;node=ac.createBufferSource();node.buffer=tuneBuf(now);node.connect(vol);node.start()});return r}})()</script>"""
AROUND = [[quote(n.encode(c), safe=""), db] for n, c, db in (("Home_2.4G", "utf8", -48), ("우리집 와이파이", "utf8", -57), ("옛날공유기", "euc-kr", -63), ('Cafe "A" & B', "utf8", -71), ("iptime", "utf8", -80), ("KT_GiGA_2G_Wave2_ABCD_longname_32", "utf8", -84))]          # 주변 공유기인 척. 이름을 EUC-KR로 내보내는 옛 공유기도 있다
S = dict(fx=5, level=40, window=100, vol=25, timer=0, on=1, play=-1)                                 # state.hpp의 처음 값
LIMITS = dict(fx=(0, len(FXN) - 1), level=(5, 100), window=(0, 100), vol=(0, 100), timer=(0, 8), on=(0, 1), play=(-1, len(SONGS) - 1))
alarms, clock, since, song, guest, minute = [], None, time.time(), 0, False, None                    # clock: 트리 시계 - PC 시계(초). None이면 시각을 모른다
lock = threading.Lock()


def turn(on):
    global since, guest
    guest = False
    if S["on"] != on: S["on"], since = on, time.time()
    if not on: S["play"] = -1


def play(n):
    global song
    S["play"], song = n, time.time()


def tick():                                                           # 펌웨어의 ring과 같은 일
    global guest, minute
    if S["play"] >= 0 and time.time() - song > SONGS[S["play"]][1]: S["play"] = -1
    if S["timer"] and S["on"] and time.time() - since > S["timer"] * 3600: turn(0)
    if clock is not None and (m := int((time.time() + clock) / 60)) != minute:
        minute = m
        for at, what, on in sorted(alarms, key=lambda a: {-2: 0, -1: 1}.get(a[1], 2)):
            if not on or at != (m + 540) % 1440: continue
            if what < 0: turn(int(what == -1)); continue
            was = S["on"] and not guest; turn(1); play(what); guest = not was
    if guest and S["play"] < 0: turn(0)


def answer(query):
    global alarms, clock, since
    q = {k: v[0] for k, v in parse_qs(query).items()}
    for k, v in q.items():
        if k not in LIMITS or not re.fullmatch(r"-?\d+", v) or not LIMITS[k][0] <= int(v) <= LIMITS[k][1]: continue
        n = int(v)
        if k == "on": turn(n)
        elif k == "play":
            if n >= 0: turn(1)
            play(n)
        else: S[k] = n
        if k == "fx": S["play"] = -1; turn(1)
        if k == "timer": since = time.time()
    if re.fullmatch(r"-|(\d+\.-?\d+\.[01])(,\d+\.-?\d+\.[01]){0,5}", a := q.get("alarms", "")): alarms = [] if a == "-" else [[int(x) for x in i.split(".")] for i in a.split(",")]
    if q.get("time", "").isdigit(): clock = int(q["time"]) - time.time()
    tick()
    ma = int(596 * S["level"] / 100 + 304 * S["window"] / 100) if S["on"] else 0
    left = max(0, int(S["timer"] * 60 - (time.time() - since) / 60)) if S["timer"] and S["on"] else -1
    return {**S, "now": 0 if clock is None else int(time.time() + clock), "alarms": alarms, "usb": 0, "bat": 1, "mv": 3920, "pct": 78, "run": int(3000 * .85 * .78 / (ma + 252) * 60), "ma": ma, "low": 0, "left": left, "configured": 0, "ip": "", "name": "tree", "fxn": FXN, "songs": [n for n, _ in SONGS]}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, body, kind="text/plain"):
        b = body.encode(); self.send_response(200); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urlsplit(self.path)
        if u.path == "/": self.send(page() + RELOAD + SOUND, "text/html")
        elif u.path == "/api":
            with lock: self.send(json.dumps(answer(u.query), ensure_ascii=False), "application/json")
        elif u.path == "/scan": time.sleep(1.5); self.send(json.dumps(AROUND), "application/json")
        elif u.path == "/__songs": self.send(json.dumps([dict(len=s, notes=n) for (_, s), n in zip(SONGS, SCORES)]), "application/json")
        elif u.path == "/__v": self.send(str(PAGE.stat().st_mtime_ns))
        else: self.send_error(404)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0))); self.send("ok")


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
print(f"http://localhost:{port}", flush=True)
ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
