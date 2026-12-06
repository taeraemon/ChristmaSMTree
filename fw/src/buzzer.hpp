// 버저 오르골: 악보에서 가락만 골라 한 번에 한 음씩 튕긴다. 하드웨어와 상관없는 계산이라 PC에서도 시험한다(test/host.cpp)
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include "songs.h"

struct Buzzer {
    static constexpr int LOW = 90, HIGH = 107, MAX = 200;              // 버저가 제소리를 내는 음: 1480~3951 Hz (2.7 kHz에서 가장 크다)
    static constexpr float DUTY = .35f;                                // 코일에 흐르는 평균 전류를 묶는 한계 (4.6 V에서 100 mA)
    struct Hit { uint16_t ms; uint8_t midi, vel; } hit[MAX]; int count = 0;

    // 곡 전체를 같은 만큼 올린다. 옥타브로 들어맞으면 옥타브로, 아니면 조를 옮긴다(음마다 옥타브를 접으면 가락이 꺾인다). 세 옥타브를 훑는 점등식만 한 옥타브 안으로 접는다
    static int shift(const Song& g) { int lo = LOW - g.lo, hi = HIGH - g.hi; if (lo > hi) return -1; for (int o = 12; o <= 48; o += 12) if (o >= lo && o <= hi) return o; return std::max(lo, std::min(hi, 99 - (g.lo + g.hi) / 2)); }
    void load(const Song& g) {
        int up = shift(g), same = 0; count = 0; auto put = [&](int ms, int midi, int vel) { if (count < MAX) hit[count++] = {(uint16_t)ms, (uint8_t)midi, (uint8_t)vel}; };
        auto next = [&](int i) { while (i < g.count && !(g.n[i].vel & 128)) i++; return i < g.count ? (int)g.n[i].ms : 65535; };                  // i번부터 처음 나오는 가락의 시각
        int last = -10000, tick = -1;
        for (int i = 0; i < g.count; i++) {
            const Note& n = g.n[i]; int ms = n.ms;
            if (n.vel & 128) { same = ms == last ? same + 1 : 0; last = ms; put(ms + same * 60, up < 0 ? 96 + n.midi % 12 : n.midi + up, n.vel & 127); }                  // 한꺼번에 울리는 화음은 0.06초씩 차례로 굴린다
            else if (ms - last >= 550 && next(i) - ms >= 250) {        // 가락이 길게 끄는 동안 소리가 다 사그라들면 반주를 작게 짚어 박자를 잇는다
                int m = n.midi + (up < 0 ? 24 : up); while (m < LOW) m += 12; while (m > HIGH) m -= 12; if (ms == tick) hit[count - 1].midi = m; else put(ms, m, 50); tick = ms;          // 같이 울리는 반주는 맨 위 음 하나만
            }
        }
    }
    int find(int ms) const { int i = -1; while (i + 1 < count && hit[i + 1].ms <= ms) i++; return i; }                                          // 지금 울리는 음. 아직이면 -1
    struct Tone { float hz = 2000, amp = 0, tau = 1; float at(float s) const { return amp * expf(-s / tau); } };                               // 튕긴 지 s초 된 소리의 세기(0~1)
    static Tone tone(const Hit& h) { float f = 440 * powf(2, (h.midi - 69) / 12.f); return {f, powf(h.vel / 127.f, 1.5f), .42f * sqrtf(2700 / f)}; }          // 높은 음이 빨리 사그라든다
    static float volume(int v) { return v > 0 ? .055f * powf(18, v / 10.f) : 0; }                                                              // 소리 크기 1~10 -> 0.07~0.99
};
