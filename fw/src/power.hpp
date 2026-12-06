// 전원 살피기: USB가 버티는 만큼만, 배터리가 남은 만큼만 밝힌다. 하드웨어와 상관없는 계산이라 PC에서도 시험한다(test/host.cpp)
#pragma once
#include <algorithm>

constexpr int LIMIT_MAX = 900;                                         // LED 전류(mA). 배선과 부품이 견디는 값이니 올리지 말 것
constexpr float CELL_OHM = .27f, LED_OHM = .11f;                       // 배터리 속부터 재는 자리(VBAT)까지, 거기서 LED 전원(VLED)까지의 저항
constexpr int RISE_MV = 160;                                           // 0.6 A로 충전하는 동안 VBAT가 쉬는 전압보다 높은 만큼
constexpr int START_MV = 3500, REFILL_MV = 3620;                       // 불을 켜도 되는 쉬는 전압, 한 번 비었다가 다시 켜려면 넘어야 하는 전압

inline float percent(float rest) {                                     // 18650의 쉬는 전압 -> 남은 양. 쉬는 전압 3.45 V면 가장 어둡게 켜도 VLED가 3.30 V라 거기를 0%로 본다
    constexpr float V[] = {3450, 3540, 3620, 3690, 3730, 3770, 3830, 3900, 3970, 4050, 4150}; if (rest <= V[0]) return 0;
    for (int i = 1; i < 11; i++) if (rest < V[i]) return (i - 1 + (rest - V[i - 1]) / (V[i] - V[i - 1])) * 10;
    return 100;
}

// 0.1초마다 step을 부른다. 전압은 mV, 전류는 mA
struct Supply {
    static constexpr float FLOOR = 90, SAG = 4450, FINE = 4550;        // USB에 꽂은 직후의 LED 전류, 이 아래면 줄이고 이 위면 늘려 보는 USB 전압
    static constexpr float WARM = 550, DONE = 4140, MORE = 4030;       // 배터리를 채우는 동안 허락하는 LED 전류(충전 칩의 열과 겹쳐 PLA가 물러지지 않게, 약한 충전기도 덜 힘들게). VBAT가 DONE을 넘으면 거의 찬 것이고 MORE 아래로 내려오면 다시 채우는 중
    static constexpr int SICK = 72000;                                 // USB에 두 시간을 꽂아 두어도 2.9 V를 못 넘으면 상한 배터리
    static constexpr float SWING = 60;                                 // 1초 동안 VBAT가 이보다 크게 오가면 톱니. 핀에서 보면 80~140 mV이고(330k와 10 nF이 조금 깎는다), 배터리가 있으면 20 mV 안쪽이다. 배터리를 거꾸로 끼워도 전기가 안 흘러서 똑같이 톱니가 된다
    enum Cell { MAYBE = -1, NONE, HAVE, BAD };                         // 배터리: 아직 모름, 없음, 있음, 상함(화면에 알릴 때만 쓴다)
    bool usb = false, low = false, full = false, bad = false; int cell = HAVE; float pct = 100;          // USB가 꽂혔는지, 배터리가 비었는지, 거의 찼는지, 상했는지, 남은 양(%)
    float cap = LIMIT_MAX, top = LIMIT_MAX, vbat = 3900, vled = 3900;  // 지금 허락하는 LED 전류, 배터리에서 허락하는 최댓값, 다듬은 VBAT, 어림한 VLED
    float roof = LIMIT_MAX, hit = 0, lo = 9999, hi = 0;                // 찾아낸 USB의 한계, 마지막으로 처진 전류, 1초 동안 VBAT의 최소와 최대
    int sick = 0, seen = 0, wait = 0, hold = 300, empty = 0, age = 0, edge = 0, win = 0, shake = 0, calm = 0; bool weak = false, fresh = true, plug = false;

    static float dim(float led) { return 150 + (led - 3300) * (LIMIT_MAX - 150) / 300; }                                       // VLED 3.60 V부터 서서히 어두워지다가 3.30 V에서 끝낸다
    float budget(float rest) const { float g = (LIMIT_MAX - 150) / 300.f, r = CELL_OHM + LED_OHM; return std::max(150.f, std::min(top, dim(rest - 252 * r) / (1 + g * r))); }          // 불을 켜면 자리 잡을 전류. 빈 배터리에 갑자기 크게 켜지 않게 미리 셈한다(252는 LED 칩과 ESP)
    void start(bool in, float v, float ma) { usb = plug = in; seen = in ? 10 : 0; vbat = vled = v; cell = in ? MAYBE : HAVE; float rest = in ? v - RISE_MV : v + ma * CELL_OHM; pct = percent(rest); cap = in ? FLOOR : budget(rest); }
    // a~b: 0.1초 동안 VBAT의 최소와 최대, ma: 지금 LED가 쓰는 전류, other: 나머지 전부, rail: LED 전원이 켜져 있는지
    void step(float vbus, float v, float a, float b, float ma, float other, bool rail) {
        bool in = vbus > (usb ? 2500 : 3000), was = usb;               // 뽑으면 R3(1k)가 곧바로 0 V로 내리므로, 힘이 달려 배터리 전압까지 처진 충전기도 꽂힌 것으로 본다
        if (usb) { seen = in ? 10 : seen - 1; if (seen <= 0) usb = false; } else { seen = in ? seen + 1 : 0; if (in) cap = std::min(cap, FLOOR); if (seen >= 2) usb = true, seen = 10; }          // 꽂으면 0.2초, 뽑으면 1초 만에 안다. 꽂는 순간 배터리는 빠지므로 전류부터 낮춘다
        if (usb && !was) { cap = FLOOR; roof = LIMIT_MAX; top = LIMIT_MAX; hit = 0; wait = 0; hold = 300; low = full = bad = false; empty = age = sick = 0; }
        if (in != plug) plug = in, edge = 3, age = 0;
        vbat = edge ? v : vbat + .15f * (v - vbat); battery(vbus, v, a, b, ma + other, in);
        if (usb && in) {
            fresh = true; full = vbat > (full ? MORE : DONE); sick = cell == HAVE && vbat < 2900 ? sick + 1 : 0; bad = cell != NONE && (bad || sick > SICK); float most = cell == NONE || full ? LIMIT_MAX : WARM;
            if (vbus < SAG) {                                          // 처지면 실제로 흐르던 전류에서 바로 줄이고 그 값을 기억한다. 천천히 올리다 닿은 것이면 조금만 줄여 눈에 띄지 않는다
                cap = std::max(FLOOR, std::min(cap, ma + 20) * (cap >= roof - 1 && roof < LIMIT_MAX ? .96f : .88f)); if (wait <= 0) hold = cap > hit * 1.15f ? 300 : std::min(6000, hold * 2); roof = hit = cap; wait = hold;
            } else {
                if (wait > 0) wait--;
                if (cap > most) cap = std::max(most, cap - 5); else if (vbus > FINE && ma > cap * .9f - 35) { if (cap < std::min(roof, most)) cap = std::min({roof, most, cap + 30}); else if (wait <= 0 && roof <= most) cap = roof = std::min<float>(LIMIT_MAX, roof + .4f); }          // 제한에 걸려 있을 때만 올려 본다. 처음은 1초에 300 mA, 한계를 안 뒤에는 1~10분 쉬었다가 1초에 4 mA
            }
        } else if (!usb) {
            float led = v - (ma + other) * LED_OHM; if (fresh) vled = led, fresh = false; else vled += .15f * (led - vled);
            float aim = rail ? std::max(150.f, std::min(top, dim(vled))) : budget(v + (ma + other) * CELL_OHM); cap += .05f * (aim - cap);
            empty = rail && vled < 3300 ? empty + 1 : 0; if (empty > 30) low = true;
        }
    }
    // 남은 양과 배터리가 있는지
    void battery(float vbus, float v, float a, float b, float load, bool in) {
        if (!usb) cell = HAVE, shake = calm = win = 0, lo = 9999, hi = 0, weak = false;
        else {                                                         // 배터리가 없으면 충전 칩이 10 uF만 채웠다 말았다 해서 VBAT가 4.05~4.2 V를 톱니처럼 오간다
            lo = std::min(lo, a); hi = std::max(hi, b); weak |= vbus < SAG; if (++win >= 10) { bool saw = hi - lo > SWING; if (!saw) shake = 0, calm++; else { calm = 0; if (!weak) shake++; } win = 0; lo = 9999; hi = 0; weak = false; }          // USB가 처지는 동안은 충전 전류가 흔들려 배터리가 있어도 출렁이므로 세지 않는다
            if (shake >= 3) cell = NONE; else if (calm >= (cell == NONE ? 3 : 1)) cell = HAVE;
        }
        if (edge) { edge--; return; }                                  // 꽂거나 뽑은 직후 0.3초는 전압이 바뀌는 중이라 믿지 않는다
        if (cell != HAVE) return;
        if (!in) { pct += .007f * (percent(v + load * CELL_OHM) - pct); return; }                                          // 15초에 걸쳐 따라가므로 꽂거나 뽑아도 튀지 않는다
        float aim = percent(vbat - (vbus < SAG ? RISE_MV / 2 : RISE_MV)); if (age < 600) age++; if (aim > pct || (age < 600 && vbat < 4100)) pct += .007f * (aim - pct);                  // 꽂고 1분 동안은 자리를 잡고, 그 뒤로는 충전 중이니 늘기만 한다
        if (vbat > 4100) pct = std::min(100.f, pct + .0005f);          // 거의 다 차면 전압으로는 알 수 없다. 여기부터는 남은 양이 1분에 0.3%씩 차는 것이 CC에서도 CV에서도 실제와 비슷하다
    }
};
