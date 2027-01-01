"""오르골 캐럴 악보. 펌웨어(fw/src/songs.h)와 미리보기가 같은 음표를 쓴다.

저작권이 끝난 캐럴과, 그 가락을 새로 편곡한 것(Jingle Bells (Rock)), Sound로 만든 원본에서 추출한 곡이 있다. 저장소가 공개라서 저작권이 남은 노래는 넣지 않는다.
가락은 "음:박", 화음은 "이름:박"으로 쓰고, 반주는 화음에서 만든다.
python tools/songs.py 폴더   ->  곡마다 wav를 만들어 들어 본다
"""
import json, math, re, sys
from pathlib import Path

TUNES = [
    dict(name="Jingle Bells", bpm=196, up=0, bar=4, style="walk", melody="""E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1.5 D5:.5 E5:4 F5:1 F5:1 F5:1.5 F5:.5 F5:1 E5:1 E5:1 E5:.5 E5:.5 E5:1 D5:1 D5:1 E5:1 D5:2 G5:2
        E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1.5 D5:.5 E5:4 F5:1 F5:1 F5:1.5 F5:.5 F5:1 E5:1 E5:1 E5:.5 E5:.5 G5:1 G5:1 F5:1 D5:1 C5:4""",
         chords="C:16 F:4 C:4 D7:4 G7:4 C:16 F:4 C:4 G7:4 C:4"),
    dict(name="O Christmas Tree", bpm=104, up=0, bar=3, style="waltz", pickup=1, melody="""C5:1 F5:.75 F5:.25 F5:1 G5:1 A5:.75 A5:.25 A5:1.5 A5:.5 G5:.5 A5:.5 Bb5:1 E5:1 G5:1 F5:1 R:.5 C6:.5
        C6:.5 A5:.5 D6:1.5 C6:.5 C6:.5 Bb5:.5 Bb5:1.5 Bb5:.5 Bb5:.5 G5:.5 C6:1.5 Bb5:.5 Bb5:.5 A5:.5 A5:1 C5:1
        F5:.75 F5:.25 F5:1 G5:1 A5:.75 A5:.25 A5:1.5 A5:.5 G5:.5 A5:.5 Bb5:1 E5:1 G5:1 F5:2""",
         chords="F:6 C7:3 F:3 Dm:3 Gm:3 C7:3 F:3 F:6 C7:3 F:3"),
    dict(name="Silent Night", bpm=100, up=0, bar=3, style="arp", melody="""G5:1.5 A5:.5 G5:1 E5:3 G5:1.5 A5:.5 G5:1 E5:3 D6:2 D6:1 B5:3 C6:2 C6:1 G5:3 A5:2 A5:1 C6:1.5 B5:.5 A5:1 G5:1.5 A5:.5 G5:1 E5:3
        A5:2 A5:1 C6:1.5 B5:.5 A5:1 G5:1.5 A5:.5 G5:1 E5:3 D6:2 D6:1 F6:1.5 D6:.5 B5:1 C6:3 E6:3 C6:1.5 G5:.5 E5:1 G5:1.5 F5:.5 D5:1 C5:6""",
         chords="C:12 G7:6 C:6 F:6 C:6 F:6 C:6 G7:6 C:6 C:3 G7:3 C:6"),
    dict(name="We Wish You a Merry Christmas", bpm=176, up=7, bar=3, style="waltz", pickup=1, melody="""G4:1 C5:1 C5:.5 D5:.5 C5:.5 B4:.5 A4:1 A4:1 A4:1 D5:1 D5:.5 E5:.5 D5:.5 C5:.5 B4:1 G4:1 G4:1 E5:1 E5:.5 F5:.5 E5:.5 D5:.5 C5:1 A4:1 G4:.5 G4:.5 A4:1 D5:1 B4:1 C5:2
        G4:1 C5:1 C5:1 C5:1 B4:2 B4:1 C5:1 B4:1 A4:1 G4:2 D5:1 E5:1 D5:1 C5:1 G5:1 G4:1 G4:.5 G4:.5 A4:1 D5:1 B4:1 C5:2
        G4:1 C5:1 C5:.5 D5:.5 C5:.5 B4:.5 A4:1 A4:1 A4:1 D5:1 D5:.5 E5:.5 D5:.5 C5:.5 B4:1 G4:1 G4:1 E5:1 E5:.5 F5:.5 E5:.5 D5:.5 C5:1 A4:1 G4:.5 G4:.5 A4:1 D5:1 B4:1 C5:2""",
         chords="C:3 F:3 D7:3 G7:3 E7:3 Am:3 G7:3 C:3 C:3 G7:3 D7:3 G7:3 C:3 C:3 G7:3 C:3 C:3 F:3 D7:3 G7:3 E7:3 Am:3 G7:3 C:3"),
    dict(name="Deck the Halls", bpm=184, up=2, bar=4, style="walk", melody="""G5:1.5 F5:.5 E5:1 D5:1 C5:1 D5:1 E5:1 C5:1 D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 C5:1 B4:1 C5:2 G5:1.5 F5:.5 E5:1 D5:1 C5:1 D5:1 E5:1 C5:1 D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 C5:1 B4:1 C5:2
        D5:1.5 E5:.5 F5:1 D5:1 E5:1.5 F5:.5 G5:1 D5:1 E5:.5 F#5:.5 G5:1 A5:.5 B5:.5 C6:1 B5:1 A5:1 G5:2 G5:1.5 F5:.5 E5:1 D5:1 C5:1 D5:1 E5:1 C5:1 A5:.5 A5:.5 A5:.5 A5:.5 G5:1.5 F5:.5 E5:1 D5:1 C5:2""",
         chords="C:8 G7:2 C:2 C:1 G7:1 C:2 C:8 G7:2 C:2 C:1 G7:1 C:2 G7:4 C:2 G:2 C:2 D7:2 G:1 D7:1 G:2 C:8 F:2 C:2 C:1 G7:1 C:2"),
    dict(name="Jingle Bells (Rock)", bpm=168, up=0, bar=4, style="walk", melody="""E5:.67 E5:.33 E5:1 R:1 C5:.67 D#5:.33 E5:.67 E5:.33 E5:1 R:1 C5:.67 D#5:.33 E5:.67 G5:.33 C5:.67 D5:.33 E5:1 G5:.67 A5:.33 Bb5:.67 A5:.33 G5:.67 E5:.33 C5:1 R:1
        F5:.67 F5:.33 F5:1 F5:.67 E5:.33 E5:.67 E5:.33 E5:.67 D5:.33 D5:.67 E5:.33 D5:1 G5:1 E5:.67 E5:.33 E5:1 R:1 C5:.67 D#5:.33 E5:.67 E5:.33 E5:1 R:1 C5:.67 D#5:.33 E5:.67 G5:.33 C5:.67 D5:.33 E5:1 G5:.67 A5:.33 Bb5:.67 A5:.33 G5:.67 E5:.33 C5:1 R:1
        F5:.67 F5:.33 F5:1 F5:.67 E5:.33 E5:.67 E5:.33 G5:.67 G5:.33 F5:.67 D5:.33 C5:1 R:1 C5:.67 E5:.33 G5:.67 A5:.33 Bb5:.67 A5:.33 G5:.67 E5:.33 D#5:.67 E5:.33 C5:.67 G5:.33 C6:2""",
         chords="C:12 C7:4 F:2 C:2 D7:2 G7:2 C:12 C7:4 F:2 C:2 G7:2 C:2 C7:4 G7:2 C:2"),
    dict(name="Joy to the World", bpm=104, up=12, bar=2, style="walk", melody="""D5:1 C#5:.75 B4:.25 A4:1.5 G4:.5 F#4:1 E4:1 D4:1.5 A4:.5 B4:1.5 B4:.5 C#5:1.5 C#5:.5 D5:1.5 D5:.5 D5:.5 C#5:.5 B4:.5 A4:.5 A4:.75 G4:.25 F#4:.5 D5:.5 D5:.5 C#5:.5 B4:.5 A4:.5 A4:.75 G4:.25 F#4:.5
        F#4:.5 F#4:.5 F#4:.5 F#4:.5 F#4:.25 G4:.25 A4:1.5 G4:.25 F#4:.25 E4:.5 E4:.5 E4:.5 E4:.25 F#4:.25 G4:1.5 F#4:.25 E4:.25 D4:.5 D5:1 B4:.5 A4:.75 G4:.25 F#4:.5 G4:.5 F#4:1 E4:1 D4:2""",
         chords="D:4 D:1 A7:1 D:2 G:2 A7:2 D:14 A7:4 D:2 D:1 G:1 D:1 A7:1 D:2"),
    dict(name="Hark! The Herald Angels Sing", bpm=132, up=12, bar=4, style="walk", melody="""D4:1 G4:1 G4:1.5 F#4:.5 G4:1 B4:1 B4:1 A4:1 D5:1 D5:1 D5:1.5 C5:.5 B4:1 A4:1 B4:2 D4:1 G4:1 G4:1.5 F#4:.5 G4:1 B4:1 B4:1 A4:1 D5:1 A4:1 A4:1.5 F#4:.5 F#4:1 E4:1 D4:2
        D5:1 D5:1 D5:1 G4:1 C5:1 B4:1 B4:1 A4:1 D5:1 D5:1 D5:1 G4:1 C5:1 B4:1 B4:1 A4:1 E5:1 E5:1 E5:1 D5:1 C5:1 B4:1 C5:2 A4:1 B4:.5 C5:.5 D5:1.5 G4:.5 G4:1 A4:1 B4:2 E5:1.5 E5:.5 E5:1 D5:1 C5:1 B4:1 C5:2 A4:1 B4:.5 C5:.5 D5:1.5 G4:.5 G4:1 A4:1 G4:2""",
         chords="G:7 D7:1 G:5 D7:1 G:2 G:7 D:1 D:1 A7:3 D:1 A7:1 D:2 G:4 D7:1 G:2 D7:1 G:4 D7:1 G:2 D7:1 C:4 Am:1 E7:1 Am:2 D7:2 G:3 D7:1 G:2 C:4 Am:1 E7:1 Am:2 D7:2 G:3 D7:1 G:2"),
    dict(name="Angels We Have Heard on High", bpm=132, up=12, bar=4, style="walk", melody="""A4:1 A4:1 A4:1 C5:1 C5:1.5 Bb4:.5 A4:2 A4:1 G4:1 A4:1 C5:1 A4:1.5 G4:.5 F4:2
        C5:2 D5:.5 C5:.5 Bb4:.5 A4:.5 Bb4:2 C5:.5 Bb4:.5 A4:.5 G4:.5 A4:2 Bb4:.5 A4:.5 G4:.5 F4:.5 G4:1.5 C4:.5 C4:2 F4:1 G4:1 A4:1 Bb4:1 A4:2 G4:2
        C5:2 D5:.5 C5:.5 Bb4:.5 A4:.5 Bb4:2 C5:.5 Bb4:.5 A4:.5 G4:.5 A4:2 Bb4:.5 A4:.5 G4:.5 F4:.5 G4:1.5 C4:.5 C4:2 F4:1 G4:1 A4:1 Bb4:1 A4:2 G4:2 F4:4""",
         chords="F:4 C7:2 F:3 C7:1 F:3 C7:1 F:2 F:2 Dm:2 Gm:2 C7:2 F:2 Bb:2 C:4 F:1 C7:1 F:1 Bb:1 F:2 C7:2 F:2 Dm:2 Gm:2 C7:2 F:2 Bb:2 C:4 F:1 C7:1 F:1 Bb:1 F:2 C7:2 F:4"),
    dict(name="The First Noel", bpm=108, up=12, bar=3, style="waltz", pickup=1, melody="""F#4:.5 E4:.5 D4:1.5 E4:.5 F#4:.5 G4:.5 A4:2 B4:.5 C#5:.5 D5:1 C#5:1 B4:1 A4:2 B4:.5 C#5:.5 D5:1 C#5:1 B4:1 A4:1 B4:1 C#5:1 D5:1 A4:1 G4:1 F#4:2
        F#4:.5 E4:.5 D4:1.5 E4:.5 F#4:.5 G4:.5 A4:2 D5:.5 C#5:.5 B4:2 B4:1 A4:3 D5:1 C#5:1 B4:1 A4:1 B4:1 C#5:1 D5:1 A4:1 G4:1 F#4:3""",
         chords="D:6 G:3 D:3 G:3 D:1 A7:2 D:2 A7:1 D:3 D:6 G:3 D:3 G:3 D:1 A7:2 D:2 A7:1 D:3"),
    dict(name="O Come, All Ye Faithful", bpm=132, up=12, bar=4, style="walk", pickup=1, melody="""G4:1 G4:2 D4:1 G4:1 A4:2 D4:2 B4:1 A4:1 B4:1 C5:1 B4:2 A4:1 G4:1 G4:2 F#4:1 E4:1 F#4:1 G4:1 A4:1 B4:1 F#4:2 E4:1.5 D4:.5 D4:4
        D5:2 C5:1 B4:1 C5:2 B4:2 A4:1 B4:1 G4:1 A4:1 F#4:2 D4:1 G4:1 G4:1 F#4:1 G4:1 A4:1 G4:2 D4:1 B4:1 B4:1 A4:1 B4:1 C5:1 B4:2 A4:1 B4:1 C5:1 B4:1 A4:1 G4:1 F#4:2 G4:1 C5:1 B4:2 A4:1.5 G4:.5 G4:4""",
         chords="G:4 D:4 G:1 D:1 G:1 C:1 G:2 D:2 Em:2 D:1 A7:1 D:1 G:1 D:1 G:1 D:2 A7:2 D:4 G:4 D7:2 G:2 D:1 G:1 Em:1 D:1 D:4 G:1 D7:1 G:1 D7:1 G:4 G:1 D7:1 G:1 C:1 G:2 D:2 Am:1 G:1 D7:1 G:1 D:2 G:1 C:1 G:2 D7:2 G:4"),
    dict(name="God Rest Ye Merry, Gentlemen", bpm=160, up=12, bar=4, style="walk", pickup=1, melody="""E4:1 E4:1 B4:1 B4:1 A4:1 G4:1 F#4:1 E4:1 D4:1 E4:1 F#4:1 G4:1 A4:1 B4:3 E4:1 E4:1 B4:1 B4:1 A4:1 G4:1 F#4:1 E4:1 D4:1 E4:1 F#4:1 G4:1 A4:1 B4:3
        B4:1 C5:1 A4:1 B4:1 C5:1 D5:1 E5:1 B4:1 A4:1 G4:1 E4:1 F#4:1 G4:1 A4:2 G4:1 A4:1 B4:2 C5:1 B4:1 B4:1 A4:1 G4:1 F#4:1 E4:2 G4:.5 F#4:.5 E4:1 A4:2 G4:1 A4:1 B4:1 C5:1 D5:1 E5:1 B4:1 A4:1 G4:1 F#4:1 E4:4""",
         chords="Em:7 D:1 Em:3 Am:1 B7:4 Em:7 D:1 Em:3 Am:1 B7:4 Am:4 G:4 Em:4 D:4 G:4 Em:2 B7:2 Em:4 D:4 G:4 Em:2 B7:2 Em:4"),
    dict(name="Carol of the Bells", bpm=184, up=12, bar=3, style="waltz", melody=" ".join(["Bb4:1 A4:.5 Bb4:.5 G4:1"] * 6 + ["D5:1 C5:.5 D5:.5 Bb4:1"] * 4) + """ G5:1 G5:.5 G5:.5 F5:.5 Eb5:.5 D5:1 D5:.5 D5:.5 C5:.5 Bb4:.5 C5:1 C5:.5 C5:.5 D5:.5 C5:.5 G4:1 G4:.5 G4:.5 G4:1
        D4:.5 E4:.5 F#4:.5 G4:.5 A4:.5 Bb4:.5 C5:.5 D5:.5 C5:1 Bb4:1 D4:.5 E4:.5 F#4:.5 G4:.5 A4:.5 Bb4:.5 C5:.5 D5:.5 C5:1 Bb4:1 """ + " ".join(["Bb4:1 A4:.5 Bb4:.5 G4:1"] * 4) + " G4:3",
         chords="Gm:6 Gm:3 F:3 Eb:3 D:3 Gm:3 F:3 Eb:3 D:3 Eb:3 Gm:3 Cm:3 Gm:3 D7:6 D7:6 Gm:3 F:3 Eb:3 D:3 Gm:3"),
    dict(name="What Child Is This", bpm=176, up=12, bar=6, style="waltz", pickup=1, melody="""E4:1 G4:2 A4:1 B4:1.5 C#5:.5 B4:1 A4:2 F#4:1 D4:1.5 E4:.5 F#4:1 G4:2 E4:1 E4:1.5 D#4:.5 E4:1 F#4:2 D#4:1 B3:2 E4:1 G4:2 A4:1 B4:1.5 C#5:.5 B4:1 A4:2 F#4:1 D4:1.5 E4:.5 F#4:1 G4:1.5 F#4:.5 E4:1 D#4:1.5 C#4:.5 D#4:1 E4:6
        D5:3 D5:1.5 C#5:.5 B4:1 A4:2 F#4:1 D4:1.5 E4:.5 F#4:1 G4:2 E4:1 E4:1.5 D#4:.5 E4:1 F#4:2 D#4:1 B3:3 D5:3 D5:1.5 C#5:.5 B4:1 A4:2 F#4:1 D4:1.5 E4:.5 F#4:1 G4:1.5 F#4:.5 E4:1 D#4:1.5 C#4:.5 D#4:1 E4:6""",
         chords="Em:6 D:6 Em:6 B7:6 Em:6 D:6 Em:3 B7:3 Em:6 G:6 D:6 Em:6 B7:6 G:6 D:6 Em:3 B7:3 Em:6"),
    dict(name="Auld Lang Syne", bpm=112, up=12, bar=4, style="walk", pickup=1, melody="""C4:1 F4:1.5 F4:.5 F4:1 A4:1 G4:1.5 F4:.5 G4:1 A4:1 F4:1.5 F4:.5 A4:1 C5:1 D5:3 D5:1 C5:1.5 A4:.5 A4:1 F4:1 G4:1.5 F4:.5 G4:1 A4:1 F4:1.5 D4:.5 D4:1 C4:1 F4:3
        D5:1 C5:1.5 A4:.5 A4:1 F4:1 G4:1.5 F4:.5 G4:1 D5:1 C5:1.5 A4:.5 A4:1 C5:1 D5:3 D5:1 C5:1.5 A4:.5 A4:1 F4:1 G4:1.5 F4:.5 G4:1 A4:1 F4:1.5 D4:.5 D4:1 C4:1 F4:4""",
         chords="F:4 C7:4 F:4 Bb:4 F:4 C7:4 Bb:2 C7:2 F:4 F:4 C7:4 F:4 Bb:4 F:4 C7:4 Bb:2 C7:2 F:4"),
]
STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
KIND = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10)}


def midi(n): m = re.fullmatch(r"([A-G])([#b]?)(\d)", n); return 12 * (int(m[3]) + 1) + STEP[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]
def chord(n): m = re.fullmatch(r"([A-G])([#b]?)(m|7|)", n); r = STEP[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]; return r, KIND[m[3]]


def notes(s):
    """[(초, 음, 세기, 가락인지)] 시간순, 곡 길이(초)."""
    beat = 60 / s["bpm"]; out = []; t = 0
    for tok in s["melody"].split():
        n, d = tok.split(":"); d = float(d)
        if n != "R": strong = (t - s.get("pickup", 0)) % s["bar"] < .01; out.append((t * beat, midi(n) + s["up"], 112 if strong else 98, 1))
        t += d
    end = t; b = s.get("pickup", 0); fold = lambda p, lo: lo + (p - lo) % 12
    for tok in s["chords"].split():
        n, d = tok.split(":"); d = float(d); r, k = chord(n); r += s["up"]; lo = 55; root = fold(r, lo); up = sorted(fold(r + i, 60) for i in k[1:]); q = 0
        while q < d - 1e-6:                                           # 반주: 왼손 흉내
            pos = (b + q - s.get("pickup", 0)) % s["bar"]
            if s["style"] == "arp":
                out += [((b + q + i * .5) * beat, p, 44, 0) for i, p in enumerate((root, up[0], up[1]))]
                q += 1.5; continue
            if pos < .01: out.append(((b + q) * beat, root, 60, 0))
            elif s["style"] == "walk" and abs(pos - 2) < .01: out.append(((b + q) * beat, fold(r + 7, lo), 54, 0))
            else: out += [((b + q) * beat, p, 38, 0) for p in up]
            q += 1
        b += d
    assert abs(b - end) < 1e-6 or abs(b - end - s.get("pickup", 0)) < 1.01, (s["name"], "가락과 화음의 길이가 다름", end, b)
    assert abs((end - s.get("pickup", 0)) % s["bar"]) < 1e-6 or s.get("pickup"), (s["name"], end)
    out = sorted(q for q in out if q[0] < end * beat - .01); return [(round(a, 3), p, v, m) for a, p, v, m in out], round(end * beat + 2.2, 3)


def lightup():
    """점등식: 불이 올라가는 동안 한 음씩 올라가다 별에서 화음."""
    up = (60, 64, 67, 69, 72, 76, 79, 81, 84, 88); n = [(round(.35 + .46 * i, 3), p, 70 + 4 * i, 1) for i, p in enumerate(up)]; return n + [(5.1, p, v, 1) for p, v in ((72, 80), (79, 90), (84, 100), (88, 112))] + [(5.45, 91, 80, 1), (5.75, 96, 90, 1)], 9.0


SONGS = [(s["name"], *notes(s)) for s in TUNES]
# Sound로 생성한 원본 녹음에서 추출한 단음 가락. 원본과 추출 결과를 함께 보관한다.
_source = Path(__file__).resolve().parent.parent / "assets/sound/transcribed.jsonl"
_names = ("작은 별빛", "눈송이 산책", "겨울의 꿈")
for _name, _line in zip(_names, _source.read_text(encoding="utf8").splitlines()):
    _events = [tuple(x) for x in json.loads(_line)["notes"]]
    if not _events:
        raise ValueError("빈 오르골 녹음")
    SONGS.append((_name, _events, round(_events[-1][0] + 1.8, 3)))
LIGHT = ("점등식", *lightup())


def render(ev, length, fs=32000):
    """fw/src/music.hpp와 같은 소리(wav로 들어 보기용)."""
    import numpy as np
    x = np.zeros(int(length * fs) + fs)
    for t, p, v, _ in ev:
        f = 440 * 2 ** ((p - 69) / 12); i = int(t * fs); n = min(len(x) - i, int(3 * fs)); q = np.arange(n) / fs; T = .85 * (523 / f) ** .5
        for r, a, d in ((1, 1, 1), (2, .16, .55), (3.93, .20, .22), (6.27, .12, .07)):
            if f * r < fs * .45: x[i:i + n] += (v / 127) ** 1.5 * a * np.exp(-q / (T * d)) * np.sin(2 * np.pi * f * r * q)
    return x


if __name__ == "__main__":
    for n, ev, L in SONGS + [LIGHT]: print(f"{n:12s} {L:5.1f}초, 음표 {len(ev)}개 (가락 {sum(m for *_, m in ev)}), 음 높이 {min(p for _, p, _, _ in ev)}~{max(p for _, p, _, _ in ev)}")
    if len(sys.argv) > 1:
        import numpy as np, pathlib, wave
        for i, (n, ev, L) in enumerate(SONGS + [LIGHT]):
            x = render(ev, L); x = np.tanh(x * .45) * .9
            with wave.open(str(pathlib.Path(sys.argv[1]) / f"song{i + 1}.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(32000); w.writeframes((x * 32000).astype("<i2").tobytes())
