"""보드 설계에서 펌웨어가 쓰는 표를 만든다: 03_Software/firmware/src/leds.h(LED 자리), pins.h(GPIO), songs.h(오르골 악보).

날개 j(60j도)의 앞면과 뒷면은 같은 신호를 받아 똑같이 켜진다. LED 하나가 죽어도 반대쪽 면은 그대로이다. 미리보기(JS)와 같은 난수를 써서 두 쪽 그림이 똑같다.
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[2] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import geometry as g, songs
from check_net import ESP, LAMPS
from kisch import PROJECT

L = g.leds(); N = len(L); s = 1225


def rand():
    global s
    s = s * 16807 % 2147483647; return s / 2147483647


rows = [[dict(big=k == "B", star=z > g.TOP + 1, az=j * 60, h=z / g.TOP, k=rand(), k2=rand(), hue=0) for _, z, k in L] for j in range(6)]          # 미리보기와 같은 순서로 난수를 뽑는다
for j, q in enumerate(rows):
    for b, l in enumerate([l for l in q if l["big"]]): l["hue"] = (j + b) % 3
out = [f"// gen_fw.py가 만든 파일. 직접 고치지 말 것.", "#pragma once", "#include <cstdint>", f"constexpr int HALVES = 6, PER_HALF = {N}, FACES = 2, LAMPS = {LAMPS};          // 날개 수, 한 면의 LED, 같은 신호를 받는 면(앞뒤), 랜턴", "// 방위각(도), 높이(꼭대기 = 1), 난수 두 개, 큰 LED, 별, 오너먼트 색 번호", "struct Led { float az, h, k, k2; uint8_t big, star, hue; };", "static const Led LEDS[HALVES][PER_HALF] = {"]
for r in rows: out.append("  {" + ",".join("{%.4ff,%.5ff,%.6ff,%.6ff,%d,%d,%d}" % (l["az"], l["h"], l["k"], l["k2"], l["big"], l["star"], l["hue"]) for l in r) + "},")
out += ["};", ""]
(PROJECT / "03_Software/firmware/src").mkdir(parents=True, exist_ok=True); (PROJECT / "03_Software/firmware/src/leds.h").write_text("\n".join(out), encoding="utf8", newline="\n")
pin = {n: io for n, (_, io) in ESP.items()}; names = dict(VSENSE="VSENSE", VBUS="VBUS_S", BTN_MODE="BTN_MODE", LED_ON="LED_ON", BUZZ="BUZZ", BTN_FX="BTN_FX")
p = ["// gen_fw.py가 회로도에서 만든 파일. 직접 고치지 말 것.", "#pragma once", "constexpr int PIN_LED[7] = {" + ", ".join(str(pin[f"LED{i + 1}"]) for i in range(7)) + "};      // 날개 0~300도, 랜턴"] + [f"constexpr int PIN_{k} = {pin[v]};" for k, v in names.items()]
(PROJECT / "03_Software/firmware/src/pins.h").write_text("\n".join(p) + "\n", encoding="utf8", newline="\n"); print("leds.h", 12 * N, "개, pins.h", pin)
h = ["// songs.py의 악보를 gen_fw.py가 옮긴 파일. 직접 고치지 말 것.", "#pragma once", "#include <cstdint>", "struct Note { uint16_t ms; uint8_t midi, vel; };          // vel의 128은 가락(불빛이 따라간다)", "struct Song { const char* name; const Note* n; int count; float len; int lo, hi; };"]
for i, (n, ev, L) in enumerate(songs.SONGS + [songs.LIGHT]): h.append(f"static const Note SCORE{i}[] = {{" + ",".join("{%d,%d,%d}" % (round(a * 1000), p, v + 128 * m) for a, p, v, m in ev) + "};")
mel = lambda ev: [p for _, p, _, m in ev if m]
h += [f"constexpr int SONGS = {len(songs.SONGS)};          // SONG[SONGS]는 점등식 소리", "static const Song SONG[SONGS + 1] = {" + ", ".join(f'{{"{n}", SCORE{i}, {len(ev)}, {L:.3f}f, {min(mel(ev))}, {max(mel(ev))}}}' for i, (n, ev, L) in enumerate(songs.SONGS + [songs.LIGHT])) + "};", ""]
(PROJECT / "03_Software/firmware/src/songs.h").write_text("\n".join(h), encoding="utf8", newline="\n")
