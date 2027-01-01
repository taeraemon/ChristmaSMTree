// 크리스마스 조명 효과. 보드와 PC 어디서나 컴파일된다(시험은 fw/test/host.cpp).
// 값은 PWM 듀티 0~1이고, 미리보기(sim/tree_preview.html)의 식과 같다.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include "leds.h"
#include "songs.h"
#ifdef ESP_PLATFORM
#include "esp_attr.h"
#else
#define DRAM_ATTR
#endif

// C3에는 실수 연산 장치가 없다(곱셈 하나에 약 140클록, expf는 3000클록). 그래서 LED마다 도는 식은 전부 16.16 고정 소수점 정수로 푼다(곱셈 6클록).
// 식 안의 실수 상수는 컴파일할 때 정수로 바뀐다
struct Q {
    int32_t v = 0;
    constexpr Q() = default;
    constexpr Q(int x) : v(x * 65536) {}
    constexpr Q(double x) : v((int32_t)(x * 65536 + (x < 0 ? -.5 : .5))) {}
    static constexpr Q raw(int32_t v) { Q q; q.v = v; return q; }
    constexpr explicit operator float() const { return v * (1 / 65536.f); }
    friend constexpr Q operator+(Q a, Q b) { return raw(a.v + b.v); }
    friend constexpr Q operator-(Q a, Q b) { return raw(a.v - b.v); }
    friend constexpr Q operator*(Q a, Q b) { return raw((int32_t)((int64_t)a.v * b.v >> 16)); }
    friend constexpr bool operator<(Q a, Q b) { return a.v < b.v; }
    friend constexpr bool operator>(Q a, Q b) { return a.v > b.v; }
};
struct Rgb { Q r, g, b; };
inline void add(Rgb& c, const Rgb& d, Q k) { c.r.v += (d.r * k).v; c.g.v += (d.g * k).v; c.b.v += (d.b * k).v; }
constexpr Rgb WARM{1, .50, .15}, GOLD{1, .43, .05}, CANDLE{1, .30, .03}, RED{1, .018, .012}, GREEN{.03, .72, .06}, AMBER{1, .30, 0}, SNOW{.72, .84, 1}, DEER{1, .34, .05}, ORN[3] = {RED, GOLD, GREEN};

enum Fx { BULBS, SANTA, SNOWFALL, CANDLES, BELLS, LIGHTUP, FESTIVE, SPIRAL, SOFT_SNOW, WHITE_BREATH, GOLD_WAVE, FIREFLIES, FX_COUNT };
constexpr float FX_LEN[FX_COUNT] = {14, 19, 14, 14, 0, 17, 14, 14, 14, 14, 14, 14};
constexpr double RIDE = 4.5, FLY = 9, FIN = 5.5;                      // 산타: 랜턴 한 바퀴, 나무 오르기, 마무리

using Arc = uint32_t;                                                  // 각도. 한 바퀴가 2^32이라 넘치면 저절로 0도부터 다시 센다
using Tick = uint32_t;                                                 // 시간. 2^20이 1초 (4095초까지)
constexpr Tick SEC = 1 << 20;
inline Tick ticks(float s) { return (Tick)(s * 1048576.f); }
constexpr Arc degrees(double d) { return (Arc)(int64_t)(d / 360 * 4294967296.0); }

// 종소리: 울린 지 e초, 높이 h, 방위 a
struct Bell { Q e = 99, h; Arc a = 0; bool top = false; };
struct Scene { Tick t = 0; Bell bell[5]; };

namespace fxm {
constexpr double TAU = 6.283185307179586;
template <int N, class F> constexpr auto table(F f) { std::array<int32_t, N> a{}; for (int i = 0; i < N; i++) a[i] = Q((double)f(i)).v; return a; }
// 표는 컴파일할 때 만들고, 플래시 캐시를 밀어내지 않게 RAM에 둔다. 사이 값은 직선으로 잇는다 (오차 0.00003 아래)
static DRAM_ATTR constexpr auto SIN = table<1025>([](int i) { return __builtin_sin(i * TAU / 1024); });
static DRAM_ATTR constexpr auto BELL = table<514>([](int i) { return __builtin_exp(-(i / 128.) * (i / 128.)); });          // exp(-x^2), x = 0~4
static DRAM_ATTR constexpr auto FADE = table<770>([](int i) { return __builtin_exp(-i / 64.); });                          // exp(-x), x = 0~12

// LED 하나에 대해 미리 셈해 둔 값
struct Dot { Arc az; Q deg, h; uint32_t k, k2; uint8_t big, star, hue, col; };
struct Dots {
    Dot d[HALVES][PER_HALF]; int big = 0;
    Dots() { for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) { const Led& l = LEDS[j][i]; d[j][i] = {(Arc)(l.az * (4294967296.f / 360)), (double)l.az, (double)l.h, (uint32_t)(l.k * 4294967296.f), (uint32_t)(l.k2 * 4294967296.f), l.big, l.star, l.hue, (uint8_t)(l.az / 24)}; big += l.big; } }
};
static Dots DOTS;

inline Q sn(Arc a) { int32_t y = SIN[a >> 22]; return Q::raw(y + ((SIN[(a >> 22) + 1] - y) * (int32_t)(a >> 6 & 0xFFFF) >> 16)); }
#define FOLD inline __attribute__((always_inline))                     // 상수가 정수로 접히도록 반드시 펼쳐 넣는다
FOLD Arc at(Tick t, double w) { return (Arc)((uint64_t)t * (uint32_t)(w / TAU * 1048576 + .5) >> 8); }                     // 1초에 w라디안씩 돈 각
FOLD Arc by(uint32_t k, double w) { return (Arc)((uint64_t)k * (uint32_t)(w / TAU * 1048576 + .5) >> 20); }                // k(0~1) x w라디안
constexpr Q clamp(Q v, Q a, Q b) { return v < a ? a : v > b ? b : v; }
FOLD Q smooth(double a, double b, Q x) { Q t = clamp((x - a) * Q(1 / (b - a)), 0, 1); return t * t * (Q(3) - t - t); }
FOLD Q gauss(Q x, double w) { int32_t q = (x * Q(1 / w)).v; if (q < 0) q = -q; if (q >= 4 * 65536) return 0; int32_t y = BELL[q >> 9]; return Q::raw(y + ((BELL[(q >> 9) + 1] - y) * (q & 511) >> 9)); }
inline Q fade(Q x) { if (x.v <= 0) return 1; if (x.v >= 12 * 65536) return 0; int32_t y = FADE[x.v >> 10]; return Q::raw(y + ((FADE[(x.v >> 10) + 1] - y) * (x.v & 1023) >> 10)); }          // exp(-x)
inline Q root(Q x) { uint32_t n = (uint32_t)x.v << 10, r = 0; for (uint32_t b = 1u << 30; b; b >>= 2) { uint32_t s = r + b; r >>= 1; if (n >= s) n -= s, r += b; } return Q::raw((int32_t)(r * 8 + 4)); }          // x는 64 미만
inline Q ipow(Q v, int p) { Q r = 1; for (; p; p >>= 1) { if (p & 1) r = r * v; if (p > 1) v = v * v; } return r; }
// 반짝임의 때: 시각 부분은 한 번만 셈하고 LED마다 곱셈 두 번이면 된다
struct Twinkle { Arc a; uint32_t w; Twinkle(Tick t) : a(at(t, .7)), w((uint32_t)((uint64_t)t * (uint32_t)(1.3 / TAU * 1048576 + .5) >> 20)) {} Q operator()(const Dot& l, int p = 8) const { return ipow(std::max(Q(0), sn(a + (Arc)((uint64_t)l.k * w >> 20) + by(l.k2, 50))), p); } };
struct Festive {
    Arc pace[4], shimmer;
    Festive(Tick t) : pace{at(t, 1.7), at(t, 2.3), at(t, 3.1), at(t, 4.6)}, shimmer(at(t, 6.0)) {}
    Rgb operator()(const Dot& l) const {
        constexpr Rgb ivory{1, .28, .07}, champagne{1, .17, .025}, pearl{1, .39, .14};
        Rgb c{};
        if (l.star) { add(c, pearl, 1); return c; }
        unsigned shade = (l.k >> 24) % 10;
        const Rgb& color = shade < 6 ? ivory : shade < 8 ? pearl : champagne;
        unsigned rate = (l.k >> 16) & 7;
        Q spark = ipow(std::max(Q(0), sn(pace[rate < 3 ? 0 : rate < 6 ? 1 : rate == 6 ? 2 : 3] + by(l.k, 70))), 5);
        Q glint = ipow(std::max(Q(0), sn(shimmer + by(l.k2, 90))), 10);
        Q brightness = Q(.08) + Q(.68) * spark + Q(.20) * glint;
        if (!l.big && !l.star) brightness = std::min(Q(1), brightness * Q(1.4));
        add(c, color, brightness);
        return c;
    }
};
// 빛의 선이 트리를 감으며 아래에서 위로 올라간다.
struct Spiral {
    Q head, fade;
    Spiral(Tick t) {
        Q s = Q::raw((int32_t)(t % (6 * SEC) >> 4));
        head = s * Q(.21) - Q(.10); fade = Q(1) - smooth(5.25, 6, s);
    }
    Rgb operator()(const Dot& l) const {
        Rgb c{};
        if (l.star) { add(c, {1, .55, .05}, 1); return c; }
        Arc angle = (Arc)((uint64_t)(uint32_t)l.h.v * 9u << 15);
        Q around = Q::raw((int32_t)((int64_t)(int32_t)(l.az - angle) * (360 << 16) >> 32));
        Q behind = head - l.h;
        Q line = gauss(around, 25) * smooth(-.03, .05, behind) * (Q(1) - smooth(.05, .16, behind)) * fade;
        Q tip = gauss(l.h - head, .05) * gauss(around, 32) * fade;
        add(c, {1, .36, .07}, .08);
        add(c, {1, .005, .002}, Q(.78) * line + Q(.20) * tip);
        return c;
    }
};
struct SoftSnow {
    Tick t;
    SoftSnow(Tick time) : t(time) {}
    Rgb operator()(const Dot& l) const {
        Rgb c{}; if (l.star) { add(c, {1, .86, .78}, .8); return c; }
        uint32_t offset = (uint32_t)l.col * 337u % 1024u;
        uint32_t p = (uint32_t)(((uint64_t)t * 1024 / (7 * SEC) + offset) % 1280);
        Q y = Q(1.12) - Q::raw((int32_t)p * 64);
        Q flake = gauss(l.h - y, .07);
        add(c, {1, .91, .88}, Q(.045) + Q(.85) * flake);
        return c;
    }
};
struct WhiteBreath {
    Q level, tint;
    WhiteBreath(Tick t) : level(Q(.38) + Q(.28) * sn(at(t, .55))), tint(Q(.5) + Q(.5) * sn(at(t, .19))) {}
    Rgb operator()(const Dot&) const { return {level, level * (Q(.90) + Q(.04) * tint), level * (Q(.83) + Q(.15) * tint)}; }
};
// 따뜻한 빛의 물결과, 천천히 떠오르는 반딧불이
struct GoldWave {
    Arc phase;
    GoldWave(Tick t) : phase(at(t, 1.0)) {}
    Rgb operator()(const Dot& l) const {
        Q wave = Q(.5) + Q(.5) * sn(phase - (Arc)((uint64_t)(uint32_t)l.h.v * 3u << 15));
        Rgb c{}; add(c, {1, .58, .28}, Q(.12) + Q(.70) * wave * wave); return c;
    }
};
struct Fireflies {
    Arc phase[3];
    Fireflies(Tick t) : phase{at(t, 1.4), at(t, 2.2), at(t, 3.1)} {}
    Rgb operator()(const Dot& l) const {
        Q spark = ipow(std::max(Q(0), sn(phase[(l.k >> 20) % 3] + by(l.k2, 80))), 8);
        Rgb c{}; add(c, l.star ? Rgb{1, .68, .35} : Rgb{1, .45, .15}, l.star ? Q(.8) : Q(.025) + Q(.85) * spark); return c;
    }
};
struct Flicker { Arc a, b, c; Flicker(Tick t) : a(at(t, 7.3)), b(at(t, 12.7)), c(at(t, 3.1)) {} Q operator()(const Dot& l) const { return Q(.72) + Q(.16) * sn(a + by(l.k, 40)) + Q(.12) * sn(b + by(l.k2, 60)) * sn(c + by(l.k, 9)); } };
struct WarmTree {
    Twinkle tw; Arc star, big; WarmTree(Tick t) : tw(t), star(at(t, 2)), big(at(t, .8)) {}
    Rgb operator()(const Dot& l, Q g) const {
        Rgb c;
        if (l.star) add(c, GOLD, g * (Q(.75) + Q(.25) * sn(star + by(l.k, 6))));
        else if (l.big) add(c, ORN[l.hue], g * (Q(.42) + Q(.22) * sn(big + by(l.k, 6.3))));
        else add(c, WARM, g * (Q(.13) + Q(.75) * tw(l)));
        return c;
    }
};
// 효과마다 구조체 하나: 만들 때 장면 전체의 값을, 부를 때 LED 하나의 색을 셈한다
struct Santa {
    static constexpr double TURN = 900;                                // 나무를 두 바퀴 반 감아 올라간다
    WarmTree warm; Q s, now, e, g, flash, crown; Arc dust;
    Santa(Tick t) : warm(t) {
        s = Q::raw((int32_t)(t % (Tick)((RIDE + FLY + FIN) * SEC) >> 4)); now = (s - RIDE) * Q((TURN + 150) / FLY); e = s - (RIDE + FLY); dust = at(t, 9);
        g = smooth(0, .8, e) * (Q(1) - smooth(4.3, 5.5, e)); flash = Q(1.6) * fade(e * 1.4); crown = Q(.05) + Q(.95) * smooth(TURN - 40, TURN + 60, now);
    }
    Rgb operator()(const Dot& l) const {
        Rgb c;
        if (e > 0) { c = warm(l, g); add(c, GOLD, l.star ? flash : Q(.9) * gauss((Q(1) - l.h) * 5 - e * 3.2, .70710678)); return c; }
        c = {0, .0015, .006}; add(c, SNOW, Q(.10) * warm.tw(l, 24));
        if (s < RIDE) { if (l.star) add(c, GOLD, .05); return c; }
        if (l.star) { add(c, GOLD, crown); return c; }
        Q best = 9, far = 9, lag;
        for (int k = 0; k < 4; k++) { Q A = l.deg + 360 * k; if (A > TURN + 60) break; Q d = l.h - .16 - Q::raw((int32_t)(l.az >> 16) + (k << 16)) * Q(.76 * 360 / TURN), m = d < 0 ? Q(0) - d : d; if (m < far) { best = d; far = m; lag = now - A; } }
        if (Q band = gauss(best, .085); band > 0) {
            add(c, RED, Q(1.5) * band * gauss(lag - 4, 7));                                                           // 루돌프 코
            add(c, DEER, Q(.50) * band * (gauss(lag - 24, 9) + gauss(lag - 47, 9)));                                  // 순록
            add(c, best > .02 ? SNOW : RED, Q(.95) * band * gauss(lag - 76, 10));                                     // 산타
            if (lag > 88) add(c, GOLD, band * fade((lag - 88) * (1 / 85.)) * (sn(by(l.k, 300) + dust) > .1 ? Q(.75) : Q(.12)));          // 별가루
        }
        add(c, GOLD, Q(.7) * gauss(best + .07, .045) * gauss(lag - 78, 15));                                          // 썰매
        if (l.big && lag > 80) add(c, ORN[l.hue], Q(.55) + Q(.9) * fade((lag - 80) * .04));                           // 지나간 자리에 오너먼트가 켜진다
        return c;
    }
};
struct Snowfall {
    // 눈송이가 떨어지는 줄마다 다른 난수 p에서 셈한 자리와 빠르기 (미리보기의 식을 배정밀도로)
    struct Fall { Arc at, sway; uint32_t rate; };
    static constexpr auto FALL = [] {
        std::array<std::array<Fall, 15>, 2> a{};
        for (int m = 0; m < 2; m++) for (int i = 0; i < 15; i++) { double p = __builtin_fabs(__builtin_sin((i + m * 31) * 12.9898) * 43758.5); p -= (double)(int64_t)p; double u = p * 7, v = .07 + .045 * (u - (int)u), w = p * 20 / TAU; a[m][i] = {(Arc)(p / 1.25 * 4294967296.0), (Arc)((w - (int)w) * 4294967296.0), (uint32_t)(v / 1.25 * 1048576 + .5)}; }
        return a;
    }();
    Twinkle tw; Arc star, big; Q y[2][15];
    Snowfall(Tick t) : tw((Tick)((uint64_t)t * 4 / 5)), star(at(t, 1.3)), big(at(t, 1)) {
        for (int m = 0; m < 2; m++) for (int i = 0; i < 15; i++) { const Fall& f = FALL[m][i]; Arc p = f.at + (Arc)((uint64_t)t * f.rate >> 8); y[m][i] = Q(1.15) - Q::raw((int32_t)(p >> 16)) * Q(1.25) + Q(.03) * sn(at(t, 1.1) + f.sway); }
    }
    Rgb operator()(const Dot& l) const {
        Rgb c;
        if (l.star) { add(c, SNOW, Q(.45) + Q(.15) * sn(star + by(l.k, 6))); return c; }
        if (l.big) { add(c, RED, Q(.20) + Q(.05) * sn(big + by(l.k, 6))); return c; }
        c = {.002, .005, .016}; add(c, SNOW, Q(.85) * (gauss(l.h - y[0][l.col], .045) + gauss(l.h - y[1][l.col], .045)) + Q(.10) * tw(l, 6)); return c;
    }
};
struct Candles {
    Flicker big, small; Q star; Candles(Tick t) : big(t), small(t / 2), star(Q(.30) + Q(.05) * sn(at(t, 1))) {}
    Rgb operator()(const Dot& l) const { Rgb c; if (l.star) add(c, GOLD, star); else if (l.big) add(c, CANDLE, Q(.85) * big(l)); else add(c, CANDLE, Q(.035) + Q(.03) * small(l)); return c; }
};
struct Bells {
    struct Ring { Q h, r, lo, hi, big, small; Arc a; }; Ring ring[5]; int n = 0; Twinkle tw; Q star = .4;
    Bells(const Scene& s) : tw(s.t) {
        for (const Bell& b : s.bell) {
            if (b.e > 4) continue;
            Q r = b.e * 1.6, lo = std::max(Q(0), r - .88), hi = r + .88; ring[n++] = {b.h, r, lo * lo, hi * hi, Q(1.3) * fade(b.e * 2.6), Q(.9) * fade(b.e * 2.2), b.a}; if (b.top) star = star + fade(b.e * 2);          // 고리에서 0.88보다 먼 LED는 0이라 제곱근을 구하지 않는다
        }
    }
    Rgb operator()(const Dot& l) const {
        Rgb c; if (l.star) add(c, GOLD, star); else if (l.big) add(c, ORN[l.hue], .10); else add(c, WARM, Q(.05) + Q(.12) * tw(l));
        Q sum; for (int i = 0; i < n; i++) {
            const Ring& b = ring[i]; Q x = (l.h - b.h) * 3.2, y = Q::raw((int32_t)((int64_t)(int32_t)(l.az - b.a) * Q(360 / 75.).v >> 32)), d = x * x + y * y;
            if (l.big) sum = sum + b.big * fade(d * (1 / .5625)); else if (d > b.lo && d < b.hi) sum = sum + b.small * gauss(root(d) - b.r, .22);
        }
        add(c, l.big ? ORN[l.hue] : GOLD, sum); return c;
    }
};
struct Lightup {
    Twinkle tw; Arc star; Q f, out;
    Lightup(Tick t) : tw(t), star(at(t, 1.4)) { Q s = Q::raw((int32_t)(t % (17 * SEC) >> 4)); f = s * .22; out = Q(1) - smooth(15, 17, s); }
    Rgb operator()(const Dot& l) const {
        Rgb c;
        if (l.star) { add(c, GOLD, Q(.50) + Q(.35) * sn(star)); return c; }
        Q d = f - l.h;
        if (d < -.12) { add(c, WARM, Q(.025) * tw(l, 20)); return c; }
        add(c, WARM, (Q(.13) + Q(.75) * tw(l)) * smooth(0, .35, d) * out + gauss(d, .06) * (l.k > (uint32_t)(.35 * 4294967296.0) ? Q(1) : Q(.2)));
        return c;
    }
};
}  // namespace fxm

// 캐럴의 가락을 종으로: 높은 음일수록 나무 위쪽에서 울린다
inline void carol(Scene& s, const Song& g, Tick t) {
    int last[5] = {-1, -1, -1, -1, -1}, m = 0; uint32_t ms = (uint32_t)((uint64_t)t * 1000 >> 20);
    for (int i = 0; i < g.count && g.n[i].ms <= ms; i++) if (g.n[i].vel & 128) last[m++ % 5] = i;
    for (int i = 0; i < 5; i++) {
        Bell& b = s.bell[i]; b = Bell{}; if (last[i] < 0) continue;
        const Note& n = g.n[last[i]]; int k = m - 1 - (m - 1 - i + 5) % 5; b.e = Q::raw((int32_t)std::min<uint32_t>(t - (Tick)(((uint64_t)n.ms << 20) / 1000), 99 * SEC) >> 4); b.h = Q(.18) + Q::raw((int32_t)(.72 * 65536) * (n.midi - g.lo) / (g.hi - g.lo)); b.a = k * degrees(137.5); b.top = n.midi == g.hi;
    }
}

// 지금 보여 줄 장면. want가 FX_COUNT면 차례로 보기이고, 한 바퀴마다 다른 캐럴을 쓴다
struct Pick { Fx fx; int song; float t; };
inline Pick pick(int want, double t) {
    double tunes = 0, rest = 0; for (int i = 0; i < SONGS; i++) tunes += SONG[i].len;
    for (float l : FX_LEN) rest += l;
    if (want == BELLS) { t = fmod(t, tunes); for (int i = 0; i < SONGS; i++) { if (t < SONG[i].len) return {BELLS, i, (float)t}; t -= SONG[i].len; } return {BELLS, 0, 0}; }
    if (want < FX_COUNT) return {(Fx)want, 0, (float)fmod(t, 3600)};
    t = fmod(t, tunes + SONGS * rest);
    for (int c = 0; c < SONGS; c++) for (int f = 0; f < FX_COUNT; f++) { double l = f == BELLS ? SONG[c].len : FX_LEN[f]; if (t < l) return {(Fx)f, c, (float)t}; t -= l; }
    return {BULBS, 0, 0};
}

// 화분 랜턴: 빛이 한 바퀴 돌면 썰매 행렬이 지나간다
inline Rgb lantern(Fx fx, int i, Tick t) {
    auto off = [](Arc a) { return Q::raw((int32_t)((int64_t)(int32_t)a * (360 << 16) >> 32)); };                            // -180~180도
    int deg = (i / 2) * 60 + 30 + (i % 2 ? 20 : -20); Arc a = (Arc)deg * degrees(1); Q v = .05, sweep;
    if (fx == SANTA) { Q s = Q::raw((int32_t)(t % (Tick)((RIDE + FLY + FIN) * SEC) >> 4)); bool ride = s < RIDE; Q p = Q(deg + 30) - s * (400 / RIDE); while (p < -180) p = p + 360; sweep = ride ? Q(1.15) * fxm::gauss(p > 180 ? p - 360 : p, 62) : Q(.25); v = ride ? .03 : .10; }
    else sweep = Q(.85) * fxm::gauss(off(a - fxm::at(t, 26 * fxm::TAU / 360)), 58);
    Rgb c; add(c, {.035, .13, .62}, v + sweep * .55); add(c, WARM, (deg > 240 && deg < 300 ? Q(.35) : Q(0)) * (Q(.10) + sweep * .25) + sweep * .035); return c;
}

// 장면 하나를 w만큼 섞어 그린다
template <class F> inline void each(const F& f, Q w, Rgb tree[HALVES][PER_HALF]) { for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) { Rgb c = f(fxm::DOTS.d[j][i]); add(tree[j][i], {fxm::clamp(c.r, 0, 1), fxm::clamp(c.g, 0, 1), fxm::clamp(c.b, 0, 1)}, w); } }
inline void paint(Fx fx, const Scene& s, Q w, Rgb tree[HALVES][PER_HALF], Rgb lamp[LAMPS]) {
    switch (fx) {
        case BULBS: { fxm::WarmTree f(s.t); each([&](const fxm::Dot& l) { return f(l, 1); }, w, tree); break; } case SANTA: each(fxm::Santa(s.t), w, tree); break; case SNOWFALL: each(fxm::Snowfall(s.t), w, tree); break;
        case CANDLES: each(fxm::Candles(s.t), w, tree); break; case BELLS: each(fxm::Bells(s), w, tree); break; case FESTIVE: each(fxm::Festive(s.t), w, tree); break; case SPIRAL: each(fxm::Spiral(s.t), w, tree); break; case SOFT_SNOW: each(fxm::SoftSnow(s.t), w, tree); break; case WHITE_BREATH: each(fxm::WhiteBreath(s.t), w, tree); break; case GOLD_WAVE: each(fxm::GoldWave(s.t), w, tree); break; case FIREFLIES: each(fxm::Fireflies(s.t), w, tree); break; default: each(fxm::Lightup(s.t), w, tree);
    }
    for (int i = 0; i < LAMPS; i++) { Rgb c = lantern(fx, i, s.t); add(lamp[i], {std::min(Q(1), c.r), std::min(Q(1), c.g), std::min(Q(1), c.b)}, w); }
}
// 밝기를 바꿀 때 나무에 눈금처럼 보여 준다 (0~1)
inline void gauge(Q level, Q w, Rgb tree[HALVES][PER_HALF]) {
    Q k = Q(1) - w, top = level * 1.08 + .02; for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) { const fxm::Dot& l = fxm::DOTS.d[j][i]; Rgb& c = tree[j][i]; c = {c.r * k, c.g * k, c.b * k}; if (!(l.h > top)) add(c, l.star ? GOLD : WARM, Q(.35) * w); }
}
// 화분 랜턴에 겹치는 배터리 눈금. 앞에서 보면 LED 0~5가, 뒤에서 보면 6~11이 왼쪽부터 차례라서 같은 여섯 칸을 두 번 그린다. bar와 warn은 겹치는 정도(0~1)
// 원래 랜턴 빛은 그만큼 걷어 내고 눈금은 over에 따로 담는다. 밝기 설정이 낮아도 보이도록 finish 뒤에 더하고, 그 전류(mA)를 돌려준다
inline float charge(int pct, Q bar, Q warn, Q breath, Rgb lamp[LAMPS], Rgb over[LAMPS]) {
    const Rgb& color = pct >= 50 ? GREEN : pct >= 20 ? AMBER : RED; int32_t sum = 0;
    for (int i = 0; i < LAMPS; i++) {
        int j = i % 6, step = std::max(j ? 0 : 65536, std::min(65536, pct * 6 * 65536 / 100 - j * 65536)); Q rest = Q(1) - bar, w = j == 2 || j == 3 ? warn * rest : Q(0);                // 첫 칸은 늘 켜 둔다. 부족할 때는 가운데 창만 빨갛게 숨 쉰다
        Rgb& c = lamp[i]; Q k = rest - w; c = {c.r * k, c.g * k, c.b * k}; over[i] = {}; add(over[i], color, bar * Q::raw(step) * .35); add(over[i], RED, w * (Q(.03) + breath * .32)); sum += over[i].r.v + over[i].g.v + over[i].b.v;
    }
    return sum * (1 / 65536.f) * 12;
}
// 한 색을 끝까지 켰을 때의 전류(mA): 작은 LED, 오너먼트, 랜턴. LED는 까맣게 켜져만 있어도 칩마다 조금씩 먹는다
constexpr float MA_SMALL = 5, MA_BIG = 11.5f, MA_LAMP = 12;
inline float chip_ma() { return FACES * (.35f * (HALVES * PER_HALF - fxm::DOTS.big) + .45f * fxm::DOTS.big) + 1.f * LAMPS; }
// 설정한 제한(limit)을 넘는 장면을 누른 뒤 밝기를 곱한다. 그래서 어떤 효과든 밝기 단계가 눈에 보인다. cap은 전원이 버티는 만큼이라 밝기를 곱한 뒤의 전류에 건다
inline float finish(float level, float limit, float cap, Rgb tree[HALVES][PER_HALF], Rgb lamp[LAMPS]) {
    int32_t sum[3] = {}; for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) sum[fxm::DOTS.d[j][i].big] += tree[j][i].r.v + tree[j][i].g.v + tree[j][i].b.v;
    for (int i = 0; i < LAMPS; i++) sum[2] += lamp[i].r.v + lamp[i].g.v + lamp[i].b.v;
    float ma = std::max(1.f, (FACES * (sum[0] * MA_SMALL + sum[1] * MA_BIG) + sum[2] * MA_LAMP) / 65536), g = std::min(level * std::min(1.f, limit / ma), cap / ma); Q k = (double)g;
    for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) { Rgb& c = tree[j][i]; c = {c.r * k, c.g * k, c.b * k}; }
    for (int i = 0; i < LAMPS; i++) { Rgb& c = lamp[i]; c = {c.r * k, c.g * k, c.b * k}; }
    return ma * g;
}

// 창은 무슨 효과든 같은 따뜻한 흰색이다
inline void brighten_lantern(Rgb lamp[LAMPS]) {
    for (int i = 0; i < LAMPS; i++) lamp[i] = {1, .68, .43};
}
// 트리와 창문의 밝기를 따로 건다. 트리의 몫은 창을 끝까지 켰을 때 남는 전류로 늘 같아서, 창문 밝기를 바꿔도 트리는 그대로다. 전원이 모자라면 창부터 채운다
inline float finish_window(float level, float window, float limit, float cap, Rgb tree[HALVES][PER_HALF], Rgb lamp[LAMPS]) {
    float full = 0;
    for (int i = 0; i < LAMPS; i++) full += ((float)lamp[i].r + (float)lamp[i].g + (float)lamp[i].b) * MA_LAMP;
    float budget = std::max(0.f, std::min(limit, cap));
    float scale = full > 0 ? std::min(window, budget / full) : 0;
    for (int i = 0; i < LAMPS; i++) { Rgb& c = lamp[i]; c = {c.r * (double)scale, c.g * (double)scale, c.b * (double)scale}; }
    float used = full * scale;
    Rgb empty[LAMPS] = {};
    return used + finish(level, std::max(0.f, limit - full), std::max(0.f, budget - used), tree, empty);
}
