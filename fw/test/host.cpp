// PC에서 펌웨어의 셈을 돌려 보는 시험: g++ -O2 -std=c++17 -I fw/src fw/test/host.cpp
// 인자가 "dump"이면 여러 순간의 LED 값을 JSON으로 내보낸다(미리보기와 비교용). "wav 폴더"면 버저 소리를 흉내 내어 파일로 만든다.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "alarm.hpp"
#include "buzzer.hpp"
#include "effects.hpp"
#include "pixels.hpp"
#include "power.hpp"

static Rgb tree[HALVES][PER_HALF], lamp[LAMPS]; static int bad = 0;
static void check(bool ok, const char* what) { if (!ok) { printf("틀림: %s\n", what); bad++; } }
static void draw(Fx fx, const Scene& s) { memset((void*)tree, 0, sizeof tree); memset((void*)lamp, 0, sizeof lamp); paint(fx, s, 1, tree, lamp); }
static float amps() { float ma = 0; auto sum = [](const Rgb& c) { return (float)c.r + (float)c.g + (float)c.b; }; for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) ma += FACES * sum(tree[j][i]) * (LEDS[j][i].big ? 11.5f : 5); for (Rgb& c : lamp) ma += sum(c) * 12; return ma; }          // finish와 따로 센 전류

static void effects() {
    const char* N[] = {"꼬마전구", "산타 썰매", "함박눈", "촛불", "캐럴", "점등식", "반짝임", "올라가는 빛", "눈", "하얀 숨결", "황금 물결", "반딧불이"};
    for (int f = 0; f < FX_COUNT; f++) {
        float sum = 0, peak = 0, raw = 0, off = 0, capped = 0; int k = 0;
        for (float t = 0; t < 120; t += .02f, k++) {
            Pick q = pick(f, t); Scene s; s.t = ticks(q.t); carol(s, SONG[q.song], s.t); draw(q.fx, s);
            for (auto& h : tree) for (Rgb& c : h) if (c.r < 0 || c.g < 0 || c.b < 0 || c.r > 1 || c.g > 1 || c.b > 1) bad++;
            raw = std::max(raw, amps()); float ma = finish(1, 900, 900, tree, lamp), real = amps(); sum += ma; peak = std::max(peak, real); off = std::max(off, fabsf(real - ma)); draw(q.fx, s); finish(.6f, 900, 150, tree, lamp); capped = std::max(capped, amps());
        }
        printf("%-14s 평균 %4.0f mA, 최대 %4.0f mA (제한 없이 %4.0f)\n", N[f], sum / k, peak, raw); check(peak < 900.5f && capped < 150.5f && off < 2, "전류 제한");
    }
    for (int j = 0; j < HALVES; j++) for (Rgb& c : tree[j]) c = {1, 1, 1};
    for (Rgb& c : lamp) c = {1, 1, 1};
    float all = amps(); finish(1, 900, 900, tree, lamp); printf("전부 흰색       %4.0f mA -> %4.0f mA, 까맣게 켜 두기만 해도 %.0f mA\n", all, amps(), chip_ma()); check(amps() < 900.5f, "흰색 전류 제한");
    double rest = 0; for (float len : FX_LEN) rest += len;
    double loop = 0; for (int c = 0; c < SONGS; c++) loop += SONG[c].len + rest; int seen = 0;                                   // 차례로 보기가 빈틈없이 이어지는지
    for (double t = .0123; t < loop; t += .05) { Pick a = pick(FX_COUNT, t), b = pick(FX_COUNT, t + loop * 1000); seen |= 1 << a.fx; check(a.fx == b.fx && a.song == b.song && fabsf(a.t - b.t) < .01f, "차례로 보기의 순서"); } check(seen == (1 << FX_COUNT) - 1, "차례로 보기");
}

static void brightness() {                                             // 트리와 창문의 밝기가 서로 상관없고, 둘을 더해도 제한을 넘지 않는지
    auto lit = [](float lv, float win, float cap, int f, float t, float& tree_ma, float& lamp_ma) {
        Pick q = pick(f, t); Scene s; s.t = ticks(q.t); carol(s, SONG[q.song], s.t); draw(q.fx, s); brighten_lantern(lamp); float said = finish_window(lv, win, 900, cap, tree, lamp), all = amps();
        lamp_ma = 0; for (Rgb& c : lamp) lamp_ma += ((float)c.r + (float)c.g + (float)c.b) * MA_LAMP; tree_ma = all - lamp_ma; check(fabsf(all - said) < 2 && all < std::min(900.f, cap) + .5f, "밝기: 전류 제한");
    };
    float most = 0, full = 0, apart = 0;
    for (int f = 0; f < FX_COUNT; f++) for (float t = .5f; t < 40; t += .77f) for (float lv : {.05f, .4f, 1.f}) {
        float a, b, c, la, lb, lc, x, y; lit(lv, 0, 900, f, t, a, la); lit(lv, .5f, 900, f, t, b, lb); lit(lv, 1, 900, f, t, c, lc); most = std::max(most, c + lc); full = lc; apart = std::max({apart, fabsf(a - b), fabsf(a - c)});
        check(la == 0 && fabsf(lb * 2 - lc) < 1, "창문 밝기"); for (float cap : {90.f, 250.f, 550.f}) lit(lv, 1, cap, f, t, x, y);
    }
    printf("밝기           창문 최대 %.0f mA, 트리까지 최대 %.0f mA, 창문을 바꿀 때 트리 전류 차이 %.1f mA\n", full, most, apart); check(apart < 1, "창문을 바꿔도 트리는 그대로");
}

static void alarm_clock() {
    constexpr int64_t DAY = 20819LL * 1440 - KST, M = 60000000;        // 2027-01-01 0시(한국)를 1970년부터 센 분
    uint32_t a[Alarm::MAX] = {}, old[Alarm::MAX]; auto at = [&](int i) { return Alarm::unpack(a[i], SONGS); };
    check(parse_alarms("1080.-1.1,1380.-2.1,1140.3.1,0.0.0", SONGS, a) && at(0).min == 1080 && at(0).what == Alarm::ON && at(1).what == Alarm::OFF && at(2).what == 3 && at(2).on && at(3).used && !at(3).on && !at(3).min && !at(4).used, "알람 읽기");
    const std::string none_such = "60." + std::to_string(SONGS) + ".1";            // 마지막 곡 다음 번호
    memcpy(old, a, sizeof a); for (const char* s : {"", "1440.-1.1", "-1.-1.1", "60.-3.1", none_such.c_str(), "60.1.2", "60.1", "60.1.1,", "60.1.1;", "60.1.1x", "a.b.c", "1.1.1,1.1.1,1.1.1,1.1.1,1.1.1,1.1.1,1.1.1"}) check(!parse_alarms(s, SONGS, a) && !memcmp(a, old, sizeof a), s);
    check(!Alarm::unpack(0x80000000u | 2000 << 8, SONGS).used && !Alarm::unpack(0x80000000u | 200, SONGS).used, "망가진 알람 버리기");
    // 다음에 깰 때까지: 끄기(23:00)와 꺼 둔 알람(0:00)으로는 깨지 않는다
    auto wake = [&](int h, int m, int s) { return (until_alarm(a, SONGS, (DAY + h * 60 + m) * M + s * 1000000LL) - 1000000) / 1e6; };
    check(wake(17, 0, 0) == 3600 && wake(18, 0, 20) == 3580 && wake(19, 0, 0) == 23 * 3600 && wake(23, 30, 0) == 18.5 * 3600 && wake(0, 0, 0) == 18 * 3600, "깨어날 시각"); uint32_t none[Alarm::MAX] = {}; check(until_alarm(none, SONGS, DAY * M) == 0, "알람이 없으면 깨지 않는다");
    // 0.1초마다 이틀을 돌려 분마다 꼭 한 번씩 지나가는지
    std::vector<int> hits(1440); int64_t last = -1; for (int64_t t = DAY * M; t < (DAY + 2880) * M; t += 100000) each_minute(last, t / M, [&](int m) { hits[m]++; }); check(std::all_of(hits.begin(), hits.end(), [](int n) { return n == 2; }), "분마다 한 번");
    auto seen = [&](int64_t from, int64_t to) { int n = 0; last = from; each_minute(last, to, [&](int) { n++; }); return n; };
    check(seen(DAY, DAY) == 0 && seen(DAY, DAY + 2) == 2 && seen(DAY, DAY - 2) == 0 && seen(DAY, DAY + 600) == 1 && seen(DAY, DAY - 600) == 1 && seen(-1, DAY) == 1, "시계를 고칠 때");
    // 잠들었다 깨어도 그 분의 알람이 울리는지. 깨는 것이 2분 늦거나 이르더라도
    for (int late : {-2, 0, 1, 2}) { int64_t due = ((DAY + 1020) * M + until_alarm(a, SONGS, (DAY + 1020) * M)) / M; int rang = 0; last = due - 1; for (int64_t m = due + late; m < due + late + 6; m++) each_minute(last, m, [&](int k) { rang += k == 1080; }); check(rang == 1, "알람에 깨어 울리기"); }
    printf("알람           읽기, 깨어날 시각, 시계 고치기, 잠에서 깨기 확인\n");
}

static void signal() {                                                 // SPI 데이터를 LED처럼 읽어 본다
    static uint16_t px[PER_HALF][3]; static uint8_t err[PER_HALF][3]; static uint32_t w[WAVE_WORDS]; static int sum[PER_HALF][3], last[PER_HALF][3]; srand(1);
    for (int i = 0; i < PER_HALF; i++) { for (int k = 0; k < 3; k++) px[i][k] = i < 4 ? i * 340 : rand() % (FULL + 1), err[i][k] = rand() & 3; }
    for (int round = 0; round < 8; round++) {
        int n = encode(px, err, PER_HALF, w); check(n == WAVE_WORDS && !w[0] && !w[n - 1], "앞뒤의 0"); const uint8_t* b = (const uint8_t*)(w + 1);
        for (int i = 0; i < PER_HALF; i++) for (int k = 0; k < 3; k++) {
            int v = 0; for (int q = 0; q < 8; q++) { int c = b[(i * 3 + k) * 4 + q / 2] >> (q % 2 ? 0 : 4) & 15; check(c == 8 || c == 14, "한 비트의 모양"); v = v * 2 + (c == 14); }
            int color = k == 0 ? 1 : k == 1 ? 0 : 2; sum[i][color] += v; last[i][color] = v;                        // 모두 GRB
        }
    }
    for (int i = 0; i < PER_HALF; i++) for (int k = 0; k < 3; k++) check(sum[i][k] == 2 * px[i][k] && abs(last[i][k] * 4 - px[i][k]) < 4, "디더링 평균과 색 순서");          // 네 번에 한 바퀴
    float us = WAVE_WORDS * 32 * 1e6f / SPI_HZ, lamp = (LAMPS * 3 + 2) * 32 * 1e6f / SPI_HZ; printf("LED 신호       비트 %.2f us, 날개 %.2f ms, 한 바퀴 %.1f ms = %.0f Hz, 가장 느린 디더링 %.0f Hz\n", 4e6f / SPI_HZ, us / 1000, (6 * us + lamp) / 1000, 1e6f / (6 * us + lamp), .25e6f / (6 * us + lamp));
}

static void buzzer() {
    static Buzzer b;
    for (int i = 0; i <= SONGS; i++) {
        const Song& g = SONG[i]; b.load(g); int up = Buzzer::shift(g), k = 0, ticks = 0, lo = 999, hi = 0; check(b.count > 0 && b.count < Buzzer::MAX, "버저 악보 길이");
        for (int q = 0; q < g.count; q++) if (g.n[q].vel & 128) {      // 가락이 순서와 박자를 지켜 빠짐없이 들어갔는지
            while (k < b.count && b.hit[k].vel == 50) k++, ticks++;
            if (k >= b.count) { check(false, "가락이 빠짐"); break; }
            int late = b.hit[k].ms - g.n[q].ms; check(late >= 0 && late <= (up < 0 ? 180 : 0) && (b.hit[k].midi - g.n[q].midi) % 12 == (up < 0 ? 0 : up % 12) && (up < 0 || b.hit[k].midi == g.n[q].midi + up), "가락의 음과 박자"); k++;
        }
        while (k < b.count) check(b.hit[k++].vel == 50, "없던 음"), ticks++;
        float top = 0, quiet = 0; for (int q = 0; q < b.count; q++) { float f = Buzzer::tone(b.hit[q]).hz; lo = std::min(lo, (int)b.hit[q].midi); hi = std::max(hi, (int)b.hit[q].midi); check(f > 1470 && f < 4000, "버저 음역"); if (q) check(b.hit[q].ms - b.hit[q - 1].ms >= 60, "음이 너무 붙음"); }
        for (int ms = 0; ms < g.len * 1000; ms += 4) { int q = b.find(ms); float a = q < 0 ? 0 : Buzzer::tone(b.hit[q]).at((ms - b.hit[q].ms) * .001f) * Buzzer::volume(100); top = std::max(top, a * Buzzer::DUTY); quiet += a < .03f ? .004f : 0; }
        int first = b.find(b.hit[0].ms + 12); check(first == 0 && Buzzer::tone(b.hit[0]).at(.012f) > .3f, "첫 음"); check(top <= .35f, "듀티 한계");
        printf("%-30s %s%d반음, %4.0f~%4.0f Hz, 가락 %d + 반주 %d, 듀티 최대 %.0f%%, 잠잠한 시간 %.1f초\n", g.name, up < 0 ? "한 옥타브로 접음 " : "+", std::max(0, up), 440 * powf(2, (lo - 69) / 12.f), 440 * powf(2, (hi - 69) / 12.f), b.count - ticks, ticks, top * 100, quiet);
    }
    check(Buzzer::volume(0) == 0 && Buzzer::volume(100) <= 1, "소리 크기");
}

// 충전기와 배터리를 흉내 내어 전원 살피기를 돌려 본다
struct Source { double open, ohm, limit, charge, cell; };              // 빈 전압(V), 선 저항, 낼 수 있는 전류(A), 충전 전류, 배터리 전압
static double vbus(const Source& s, double load) {                     // 충전 칩은 전압이 배터리 근처로 내려오면 저절로 덜 먹는다
    double lo = s.cell - .4, hi = s.open; for (int i = 0; i < 40; i++) { double v = (lo + hi) / 2, want = load + std::max(0., std::min(s.charge, (v - s.cell - .05) / .4)), can = std::min(s.limit, (s.open - v) / s.ohm); (can > want ? lo : hi) = v; } return lo;          // 그래도 모자라면 Q2의 다이오드로 배터리가 거드는 데서 멈춘다
}
static void tick(Supply& p, double bus, double v, double ma, double other, bool rail) { float m[10], a = 9999, b = 0, sum = 0; for (float& x : m) x = (float)v + rand() % 13 - 6, a = std::min(a, x), b = std::max(b, x), sum += x; p.step((float)bus, sum / 10, a, b, (float)ma, (float)other, rail); }          // 10 ms마다 잰 값에 잡음을 섞는다
static void usb(const char* name, Source s, bool wavy, double floor, double ceiling, double soon, bool boot = false) {
    Supply p; p.start(boot, (float)(s.cell * 1000), 252); double cap = 900, ma = 900, when = -1, low = 99, jump = 0, before = 0, end = 0, weak = 0; int dips = 0;
    for (int i = 0; i < 18000; i++) {                                  // 30분
        double t = i * .1, want = wavy ? 520 + 380 * sin(t * .7) : 900; for (int q = 0; q < 7; q++) cap += .15 * (p.cap - cap); ma = std::min(want, cap); double v = vbus(s, (ma + 167 + 85) / 1000), in = std::max(0., std::min(s.charge, (v - s.cell - .05) / .4));
        tick(p, v * 1000 + rand() % 21 - 10, s.cell * 1000 + in * 270, ma, 252, true); check(p.cell != Supply::NONE && (p.cell == Supply::HAVE || i < 30), "충전 전류가 흔들려도 배터리는 있다"); if (when < 0 && p.cap >= ceiling) when = t; if (i > 100) { low = std::min(low, v); if (before - p.cap > 1) dips++, jump = std::max(jump, (before - p.cap) / before); weak += v < 4.4; } before = p.cap; end = p.cap;
    }
    printf("%-30s %3.0f mA까지 %4.1f초, 끝 %3.0f mA, 10초 뒤 줄인 횟수 %d(한 번에 최대 %2.0f%%), USB 최저 %.2f V\n", name, ceiling, when, end, dips, jump * 100, low); check(when >= 0 && when <= soon && end >= floor && dips <= 12 && jump < .13 && (weak <= 12 || s.limit < .6), name);          // 0.5 A로는 LED를 다 줄여도 모자라다
}
// 3000 mAh 배터리: 쉬는 전압, 안쪽 저항, 몇 분에 걸쳐 생기는 분극
struct Pack {
    double soc, pol = 0; Pack(double s) : soc(s) {}
    static double ocv(double s) { static const double V[] = {3000, 3300, 3450, 3540, 3620, 3690, 3730, 3770, 3830, 3900, 3970, 4050, 4185}; double x = std::max(0., std::min(11.999, s / 10 + 2)); int i = (int)x; return V[i] + (V[i + 1] - V[i]) * (x - i); }
    double rest() const { return ocv(soc); }
    double step(double ma, double sec = .1) { soc -= ma * sec / 3600 / 30; pol += (ma * .03 - pol) * sec / 300; return rest() - pol - ma * .27; }                // ma가 음수면 충전. VBAT를 돌려준다
    double charger() const { return std::max(0., std::min(600., (4200 - rest() + pol) / .27)); }                                                                  // 정전류 0.6 A, 4.20 V 정전압
};
static void discharge() {                                              // 가득 찬 배터리를 끝까지: 매끄럽게 어두워지고 한 번만 꺼지는지
    for (int level : {60, 100}) {
        Pack b(100); Supply p; double ma = 0, v = b.step(25), led = 0, dim = 0, hour = 0, cap = 900, wrong = 0, up = 0, low = 100, vb = v; p.start(false, (float)v, 25); double peak = p.pct;
        for (; !p.low && hour < 20; hour += .1 / 3600) {
            double want = level * 9 * (.75 + .25 * sin(hour * 3600 * .6)); cap += .7 * (p.cap - cap); ma = std::min(want, cap); v = b.step(ma + 252); led = v - (ma + 252) * .11; tick(p, 0, v, ma, 252, true);
            if (!dim && p.cap < want - 5) dim = led; low = std::min(low, (double)p.pct); if (hour > .1) up = std::max(up, p.pct - low), wrong = std::max(wrong, fabs(p.pct - std::max(0., b.soc))); peak = p.pct; vb = v;
        }
        printf("배터리 밝기 %3d%%  %.1f시간 뒤 VLED %.2f V, VBAT %.2f V, 쉬는 전압 %.2f V, 표시 %.0f%%에서 끝. 어두워지기 시작한 VLED %.2f V, 표시 오차 최대 %.0f점, 되오르기 %.1f점\n", level, hour, led / 1000, vb / 1000, b.rest() / 1000, peak, dim / 1000, wrong, up);
        check(p.low && led > 3270 && led < 3320 && vb > 3300 && peak < 5 && wrong < 12 && up < 4 && dim > 3350 && dim < 3620, "방전");
        for (int i = 0; i < 600; i++) { v = b.step(i < 90 ? 110 : .1); tick(p, 0, v, 0, 110, false); check(p.low, "한 번 비면 충전할 때까지 꺼져 있다"); }                       // 쉬면서 전압이 되올라도
        check(v + 25 * CELL_OHM < REFILL_MV, "깨어 다시 재도 비었다"); Supply q; q.start(false, (float)v, 25); check(v + 25 * CELL_OHM < START_MV || q.cap < 260, "스위치로 다시 켜도 어둡게");
        tick(p, 4900, v + 160, 0, 110, false); tick(p, 4900, v + 160, 0, 110, false); check(!p.low && p.usb && p.cap <= Supply::FLOOR, "꽂으면 다시 켠다");
    }
    { Pack b(6); Supply p; double v = b.step(25), cap, ma, least = 9999; p.start(false, (float)v, 25); cap = p.cap; for (int i = 0; i < 600; i++) { cap += .7 * (p.cap - cap); ma = std::min(540., cap) * std::min(1., i / 8.); v = b.step(ma + 252); least = std::min(least, v - (ma + 252) * .11); tick(p, 0, v, ma, 252, true); } printf("6%% 남은 배터리로 켜면 VLED 최저 %.2f V, %.0f mA\n", least / 1000, p.cap); check(!p.low && least > 3290, "거의 빈 배터리로 켜기"); }
}
static void charging() {
    for (int on = 0; on < 2; on++) {                                   // 10%에서 가득 찰 때까지
        Pack b(10); Supply p; double v = b.step(110), last, wrong = 0, down = 0, full = -1, done = -1, cv = -1, at = 0, left = 0, hour = 0, i = 600; p.start(false, (float)v, 110); last = p.pct;
        for (int k = 0; hour < 9 && (full < 0 || done < 0 || hour < done + .5); k++, hour += .1 / 3600) {
            i = done >= 0 ? 0 : b.charger(); if (done < 0 && i < 60) done = hour, at = p.pct; if (cv < 0 && i < 599) cv = hour; v = b.step(-i); tick(p, on ? 4700 : 4950, v, on ? 540 : 0, on ? 252 : 85, on);
            if (k > 600) wrong = std::max(wrong, fabs(p.pct - b.soc)); if (k > 10) down = std::max(down, last - p.pct); last = p.pct; if (full < 0 && p.pct >= 99.5) full = hour, left = i, check(b.soc > 90, "덜 찼는데 100%");
        }
        printf("충전 (트리 %s)  정전압까지 %.1f시간, 표시 100%%까지 %.1f시간(그때 충전 전류 %.0f mA), 충전 칩이 멈출 때까지 %.1f시간, 오차 최대 %.0f점, 뒷걸음 %.2f점\n", on ? "켬" : "끔", cv, full, left, done, wrong, down); check(full > cv && full < done && at > 99.5 && wrong < 12 && down < .3 && p.pct > 99.5, "충전");
    }
    for (int on = 0; on < 2; on++) {                                   // 50%에서 꽂고 뽑기
        Pack b(50); Supply p; double ma = on ? 540 : 0, other = on ? 252 : 85, v = b.step(ma + other); p.start(false, (float)v, (float)(ma + other)); for (int i = 0; i < 6000; i++) tick(p, 0, b.step(ma + other), ma, other, on);
        auto move = [&](bool in) { double from = p.pct, far = 0, fast = 0, end = 0; for (int i = 0; i < 1200; i++) { double c = p.pct; v = in ? b.step(-b.charger()) : b.step(ma + other); tick(p, in ? 4800 : 0, v, ma, other, on); far = std::max(far, fabs(p.pct - from)); fast = std::max(fast, fabs(p.pct - c)); if (i == 600) end = p.pct; } printf("50%%에서 %s (트리 %s)  %.1f -> 1분 뒤 %.1f -> 2분 뒤 %.1f%%, 0.1초에 최대 %.2f점\n", in ? "꽂기" : "뽑기", on ? "켬" : "끔", from, end, p.pct, fast); check(far < 5 && fast < .5, "꽂거나 뽑을 때 튐"); };
        move(true); for (int i = 0; i < 3000; i++) tick(p, 4800, b.step(-b.charger()), ma, other, on); move(false);
    }
    { Supply p; p.start(true, 3600, 85); p.pct = 90; Pack b(50); for (int i = 0; i < 600; i++) tick(p, 4800, b.step(-600), 0, 85, false); printf("90%%로 잘못 알고 있어도 1분 뒤 %.0f%% (실제 51%%)\n", p.pct); check(fabs(p.pct - 51) < 6, "1분 안에 제자리"); }
}
static void nocell() {                                                 // 배터리 없이 USB로만
    for (double hz : {3.1, 5., 10., 18., 40.}) {
        Supply p; p.start(true, 4120, 25); double f = 4120, ph = 0; int none = -1, back = -1, was = 0; auto saw = [&](int n) { for (int i = 0; i < n; i++) { float a = 9999, b = 0, sum = 0; for (int k = 0; k < 10; k++) { for (int q = 0; q < 10; q++) ph += hz * .001, ph -= (int)ph, f += (4200 - 150 * ph - f) / 1.65; float x = (float)f + rand() % 13 - 6; a = std::min(a, x); b = std::max(b, x); sum += x; } p.step(4900, sum / 10, a, b, 300, 252, true); check(p.cell != Supply::HAVE || was, "없는데 있다고 함"); if (none < 0 && p.cell == Supply::NONE) none = i; } };          // 핀의 330k와 10 nF이 톱니를 조금 깎는다
        saw(100); check(p.cell == Supply::NONE, "배터리 없음"); Pack b(60); for (int i = 0; i < 100; i++) { tick(p, 4800, b.step(-600), 300, 252, true); if (back < 0 && p.cell == Supply::HAVE) back = i; } was = none; saw(100); check(p.cell == Supply::NONE && back > 0 && back < 45, "끼우고 빼기");
        printf("배터리 없음 (톱니 %4.1f Hz)  %.1f초 만에 알고, 끼우면 %.1f초 만에 다시 안다\n", hz, was * .1 + .1, back * .1 + .1);
    }
    Supply p; Pack b(80); p.start(true, (float)b.step(-600), 25); int i = 0; for (; i < 100 && p.cell == Supply::MAYBE; i++) tick(p, 4800, b.step(-600), 90, 252, true); printf("USB로 켜면 %.1f초 만에 배터리가 있는 것을 안다\n", i * .1); check(p.cell == Supply::HAVE && i <= 12, "있는 배터리");
}
static void bar() {                                                    // 랜턴의 배터리 눈금
    static Rgb over[LAMPS];
    for (int pct : {100, 55, 30, 5, 0}) {
        for (Rgb& c : lamp) c = {.2, .2, .2};
        float ma = charge(pct, 1, 1, 1, lamp, over), sum = 0, want[6]; printf("눈금 %3d%%      ", pct); for (int j = 0; j < 6; j++) want[j] = std::max(j ? 0.f : 1.f, std::min(1.f, pct / 100.f * 6 - j)), printf("%3.0f", want[j] * 100);
        for (int i = 0; i < LAMPS; i++) { const Rgb& k = pct >= 50 ? GREEN : pct >= 20 ? AMBER : RED; float q = want[i % 6] * .35f; sum += ((float)over[i].r + (float)over[i].g + (float)over[i].b) * 12; check(fabsf((float)over[i].r - (float)k.r * q) < .001f && fabsf((float)over[i].g - (float)k.g * q) < .001f && lamp[i].g.v == 0, "눈금의 칸과 색"); }
        printf("  %s, %.0f mA\n", pct >= 50 ? "초록" : pct >= 20 ? "노랑" : "빨강", ma); check(fabsf(sum - ma) < .1f && ma < 45, "눈금 전류");
    }
    for (Rgb& c : lamp) c = {.2, .2, .2};
    charge(10, 0, 1, 1, lamp, over); for (int i = 0; i < LAMPS; i++) { bool mid = i == 2 || i == 3 || i == 8 || i == 9; check((over[i].r.v > 0) == mid && (lamp[i].r.v == 0) == mid, "부족할 때 가운데 창"); }
    Scene s; s.t = ticks(5); draw(BULBS, s); float own = charge(100, 1, 0, 0, lamp, over), ma = own + finish(1, 900, 90 - own, tree, lamp); for (int i = 0; i < LAMPS; i++) add(lamp[i], over[i], 1); check(amps() < 90.5f && fabsf(amps() - ma) < 1, "눈금까지 더한 전류 제한");
    draw(BULBS, s); charge(100, 1, 0, 0, lamp, over); finish(.05f, 900, 900, tree, lamp); check((float)over[0].g > .2f, "가장 어두워도 보이는 눈금");
}
static void power() {
    usb("USB 5V 2A, 충전 중", {5.1, .15, 2.2, .6, 3.8}, false, 549, 549, 4); usb("USB 5V 2A, 흔한 선, 충전 중", {5.1, .25, 2.2, .6, 3.8}, true, 549, 549, 60); usb("USB 5V 1.5A, 충전 중", {5.1, .15, 1.5, .6, 3.8}, false, 540, 540, 10); usb("USB 5V 2A, 거의 찬 배터리", {5.1, .15, 2.2, .6, 4.02}, false, 880, 890, 6); usb("USB 5V 2A, 흔한 선, 거의 찬 배터리", {5.1, .25, 2.2, .6, 4.02}, true, 800, 800, 60);
    usb("USB 5V 1A, 선 저항 0.4옴", {5.0, .4, 1, .6, 3.8}, true, 90, 90, 1); usb("PC 단자 0.5A로 켜기", {5.0, .2, .5, .6, 3.8}, true, 90, 90, 1, true); usb("켜 둔 채 PC 단자 0.5A에 꽂기", {5.0, .2, .5, .6, 3.5}, true, 90, 90, 1); usb("5V 1A, 충전이 끝난 배터리", {5.0, .2, 1, 0, 4.2}, false, 620, 620, 10);
    { Supply p; p.start(true, 4060, 25); Source s{5.1, .15, 1.3, .6, 3.9}; double first = 0; for (int i = 0; i < 60000; i++) { if (i > 20000) s.charge = std::max(0., .6 - (i - 20000) * 3e-5); if (i == 20000) first = p.cap; double ma = p.cap, v = vbus(s, (ma + 252) / 1000); tick(p, v * 1000, i < 10000 ? 4060 : 4190, ma, 252, true); } printf("충전이 끝나 가면 %.0f -> %.0f mA로 밝아진다\n", first, p.cap); check(p.cap > first + 300, "충전 끝난 뒤 늘리기"); }
    { Supply p; p.start(true, 3900, 25); float most = 0, up = 0, down = 900; for (int i = 0; i < 9000; i++) { double v = i < 3000 ? 3960 : i < 6000 ? 4180 : 4000; float was = p.cap; tick(p, 4900, v, p.cap, 252, true); if (i < 3000) most = std::max(most, p.cap); else if (i < 6000) up = std::max(up, p.cap); else down = std::min(down, p.cap), check(was - p.cap < 6, "충전 시작할 때 서서히 줄이기"); } printf("USB: 충전 중 %.0f, 거의 차면 %.0f, 다시 충전하면 %.0f mA\n", most, up, down); check(most <= 550 && up == 900 && down == 550, "충전 중 LED 줄이기"); }
    { Supply p; p.start(true, 2500, 25); int when = -1; for (int i = 0; i < 90000; i++) { tick(p, 4900, 2600, 90, 252, true); if (when < 0 && p.bad) when = i; } Supply q; q.start(true, 2500, 25); for (int i = 0; i < 90000; i++) tick(q, 4900, 2500 + i * .01, 90, 252, true); printf("안 차는 배터리는 %.1f시간 뒤에 안다\n", when / 36000.); check(when > 71000 && when < 73000 && !q.bad, "상한 배터리"); }
    {                                                                  // 꽂았다 뽑기
        Supply p; p.start(false, 3800, 60); int on = -1, off = -1; float least = 900; for (int i = 0; i < 50; i++) { tick(p, 0, 3800, 500, 252, true); check(!p.usb, "꽂지 않았는데 USB"); }
        for (int i = 0; i < 100; i++) { tick(p, 4900, 4060, std::min(500.f, p.cap), 252, true); if (on < 0 && p.usb) on = i; } for (int i = 0; i < 40; i++) { tick(p, i ? 0 : 3900, 3750, std::min(500.f, p.cap), 252, true); least = std::min(least, p.cap); if (off < 0 && !p.usb) off = i; }
        printf("꽂은 것을 %.1f초, 뽑은 것을 %.1f초 만에 안다. 뽑는 동안 제한은 최소 %.0f mA\n", on * .1 + .1, off * .1 + .1, least); check(on <= 2 && off > 0 && off <= 15 && least > 400, "꽂고 뽑기");
        for (int i = 0; i < 200; i++) { tick(p, 2700 + (i % 2 ? 200 : -200), 3700, 500, 252, true); check(!p.usb, "문턱 근처의 잡음"); }
    }
    discharge(); charging(); nocell(); bar();
}

static void wav(const char* dir) {                                     // 사각파로 2.7 kHz 공진기를 두드린 소리
    constexpr int FS = 44100, OVER = 8; static Buzzer b;
    for (int i = 0; i <= SONGS; i++) {
        b.load(SONG[i]); std::vector<float> x; double w = 6.283185307 * 2700 / (FS * OVER), al = sin(w) / (2 * 2.2), a0 = 1 + al, x1 = 0, x2 = 0, y1 = 0, y2 = 0, ph = 0, peak = 0; int cur = -1; Buzzer::Tone tone; float duty = 0;
        for (long n = 0; n < (long)(SONG[i].len * FS); n++) {
            if (n % (FS / 250) == 0) { int q = b.find((int)(n * 1000 / FS)); if (q != cur) cur = q, tone = Buzzer::tone(b.hit[q]); duty = cur < 0 ? 0 : std::min(1.f, tone.at(n / (float)FS - b.hit[cur].ms * .001f) * Buzzer::volume(100)) * Buzzer::DUTY; }          // 펌웨어처럼 4 ms마다 바꾼다
            double s = 0; for (int o = 0; o < OVER; o++) { ph += tone.hz / (FS * OVER); ph -= (int)ph; double in = ph < duty, y = (al * in - al * x2 + 2 * cos(w) * y1 - (1 - al) * y2) / a0; x2 = x1; x1 = in; y2 = y1; y1 = y; s += y; } x.push_back((float)(s / OVER)); peak = std::max(peak, fabs(s / OVER));
        }
        char f[300]; snprintf(f, sizeof f, "%s/buzzer%d.wav", dir, i + 1); FILE* o = fopen(f, "wb"); if (!o) { printf("못 씀: %s\n", f); bad++; return; }
        std::vector<int16_t> p; for (float v : x) p.push_back((int16_t)(v / peak * 24000)); uint32_t len = p.size() * 2, h[11] = {0x46464952, 36 + len, 0x45564157, 0x20746d66, 16, 0x00010001, FS, FS * 2, 0x00100002, 0x61746164, len}; fwrite(h, 4, 11, o); fwrite(p.data(), 2, p.size(), o); fclose(o); printf("%-40s %5.1f초\n", SONG[i].name, p.size() / (float)FS);
    }
}

int main(int n, char** v) {
    if (n > 1 && !strcmp(v[1], "dump")) {
        printf("["); const float T[] = {0.4f, 3.1f, 5.8f, 7.7f, 9.5f, 12.1f, 14.5f, 16.3f}; bool first = true;
        for (int f = 0; f < FX_COUNT; f++) for (float t : T) {
            Scene s; s.t = ticks(t); carol(s, SONG[f % SONGS], s.t); draw((Fx)f, s); printf("%s{\"fx\":%d,\"t\":%.2f,\"led\":[", first ? "" : ",", f, t); first = false;
            for (int j = 0; j < HALVES; j++) for (int sd = 0; sd < FACES; sd++) for (int i = 0; i < PER_HALF; i++) { Rgb& c = tree[j][i]; printf("%s[%d,%d,%d,%.4f,%.4f,%.4f]", j + sd + i ? "," : "", j, sd, i, (float)c.r, (float)c.g, (float)c.b); }
            printf("],\"lamp\":["); for (int i = 0; i < LAMPS; i++) printf("%s[%.4f,%.4f,%.4f]", i ? "," : "", (float)lamp[i].r, (float)lamp[i].g, (float)lamp[i].b); printf("]}");
        }
        printf("]\n"); return 0;
    }
    if (n > 2 && !strcmp(v[1], "wav")) { wav(v[2]); return bad != 0; }
    effects(); brightness(); alarm_clock(); signal(); buzzer(); power(); printf("틀린 것 %d개\n", bad); return bad != 0;
}
