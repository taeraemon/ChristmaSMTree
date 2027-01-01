// 알람: 매일 정한 시각에 불을 켜고 끄거나 캐럴을 튼다. 하드웨어와 상관없는 계산이라 PC에서도 시험한다(test/host.cpp)
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <cstring>

constexpr int KST = 540;                                               // 한국 시각은 세계 표준시보다 540분 빠르다

struct Alarm {
    static constexpr int MAX = 6, OFF = -2, ON = -1;                   // what: 불 끄기, 불 켜기, 0부터는 곡 번호
    bool used = false, on = false; int min = 0, what = ON;             // min: 0시부터 센 분
    // 태스크끼리 잠금 없이 주고받도록 알람 하나를 32비트에 담는다. 0이면 빈 자리
    uint32_t pack() const { return used ? 1u << 31 | (uint32_t)on << 20 | (uint32_t)min << 8 | (uint32_t)(what + 2) : 0; }
    static Alarm unpack(uint32_t v, int songs) { Alarm a; a.used = v >> 31; a.on = v >> 20 & 1; a.min = v >> 8 & 2047; a.what = (int)(v & 255) - 2; if (a.min > 1439 || a.what >= songs) a = Alarm{}; return a; }
};

// "1080.-1.1,1380.-2.0"(분.할 일.켜 두었는지)을 읽는다. "-"는 알람 없음. 하나라도 이상하면 아무것도 바꾸지 않는다
inline bool parse_alarms(const char* s, int songs, uint32_t out[Alarm::MAX]) {
    uint32_t a[Alarm::MAX] = {}; int n = 0;
    auto num = [&](long lo, long hi, long& v) { char* e; v = strtol(s, &e, 10); if (e == s || v < lo || v > hi) return false; s = e; return true; };
    if (strcmp(s, "-")) for (;;) {
        long min, what, on; if (n == Alarm::MAX || !num(0, 1439, min) || *s++ != '.' || !num(Alarm::OFF, songs - 1, what) || *s++ != '.' || !num(0, 1, on)) return false;
        Alarm k; k.used = true; k.on = on; k.min = (int)min; k.what = (int)what; a[n++] = k.pack();
        if (!*s) break;
        if (*s++ != ',') return false;
    }
    std::copy(a, a + Alarm::MAX, out); return true;
}

// 마지막으로 살핀 분(last) 다음부터 지금(now)까지 한 분씩 넘겨준다. 둘 다 1970년부터 센 분이고, 넘겨주는 것은 한국 시각으로 0시부터 센 분이다
// 시계를 조금(3분까지) 고치면 그 사이의 알람을 빠뜨리거나 두 번 울리지 않고, 크게 고치면 지금 분만 본다
template <class F> inline void each_minute(int64_t& last, int64_t now, F&& f) {
    if (last < 0 || now - last > 3 || last - now > 3) last = now - 1;
    while (last < now) f((int)((++last + KST) % 1440));
}

// 꺼진 트리를 다음에 깨울 때까지 남은 시간(us). 불 끄기 알람으로는 깨지 않는다. 없으면 0. 분이 바뀐 것을 확실히 보도록 1초 늦게 깬다
inline int64_t until_alarm(const uint32_t a[Alarm::MAX], int songs, int64_t now_us) {
    int64_t now = now_us / 60000000; int today = (int)((now + KST) % 1440), best = 0;
    for (int i = 0; i < Alarm::MAX; i++) { Alarm k = Alarm::unpack(a[i], songs); if (!k.used || !k.on || k.what == Alarm::OFF) continue; int d = (k.min - today + 1440) % 1440; if (!d) d = 1440; if (!best || d < best) best = d; }
    return best ? (now + best) * 60000000 - now_us + 1000000 : 0;
}
