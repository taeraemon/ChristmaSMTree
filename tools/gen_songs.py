"""Regenerate only the firmware song table from tools/songs.py."""
from pathlib import Path
import songs

out = ["// tools/songs.py의 악보를 tools/gen_songs.py가 옮긴 파일. 직접 고치지 말 것.",
       "#pragma once", "#include <cstdint>",
       "struct Note { uint16_t ms; uint8_t midi, vel; };          // vel의 128은 가락",
       "struct Song { const char* name; const Note* n; int count; float len; int lo, hi; };"]
items = songs.SONGS + [songs.LIGHT]
for i, (_, events, _) in enumerate(items):
    out.append(f"static const Note SCORE{i}[] = {{" + ",".join("{%d,%d,%d}" % (round(t * 1000), p, v + 128 * m) for t, p, v, m in events) + "};")
out.append(f"constexpr int SONGS = {len(songs.SONGS)};          // SONG[SONGS]는 점등식")
entries = []
for i, (name, events, length) in enumerate(items):
    melody = [p for _, p, _, m in events if m]
    entries.append(f'{{"{name}", SCORE{i}, {len(events)}, {length:.3f}f, {min(melody)}, {max(melody)}}}')
out.append("static const Song SONG[SONGS + 1] = {" + ", ".join(entries) + "};")
(Path(__file__).resolve().parent.parent / "fw/src/songs.h").write_text("\n".join(out) + "\n", encoding="utf8")
