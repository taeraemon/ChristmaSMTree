// ChristmaSMTree 펌웨어 (ESP32-C3-WROOM-02-N4, ESP-IDF 5.5)
//   pio run            컴파일
//   pio run -t upload  USB-C로 쓰기 (안 잡히면 EFFECT 버튼을 누른 채 전원을 켠다)
// 버튼: MODE 짧게 = 다음 효과, 길게 = 끄기/켜기. EFFECT 짧게 = 밝기 4단계, 길게 = 캐럴 한 곡. 꺼진 트리는 MODE로만 켠다
// 휴대폰: Wi-Fi "ChristmaSMTree"(비밀번호 merryxmas)에 붙으면 조종 페이지가 열린다 (http://192.168.4.1)
#include <cstring>
#include "buzzer.hpp"
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/spi_master.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_ota_ops.h"
#include "esp_random.h"
#include "esp_sleep.h"
#include "esp_task_wdt.h"
#include "pins.h"
#include "pixels.hpp"
#include "soc/gpio_reg.h"
#include "soc/gpio_sig_map.h"
#include "state.hpp"
#include "web.hpp"

static const char* TAG = "tree";
static_assert(PIN_BTN_MODE <= 5 && PIN_VBUS <= 5, "C3는 GPIO 0~5로만 깊은 잠에서 깨어난다"); static_assert(PIN_VSENSE <= 4 && PIN_VBUS <= 4, "ADC2는 Wi-Fi와 같이 못 쓴다");

// ---------- LED 출력: SPI 하나로 일곱 줄을 차례로 보낸다 (날개 1.1 ms씩, 랜턴 0.4 ms, 한 바퀴 7 ms = 146 Hz). 날개의 앞면과 뒷면은 같은 신호를 받는다
// 한 줄 안에서는 DMA가 혼자 보내므로 Wi-Fi 인터럽트나 플래시 쓰기가 끼어들어도 신호가 늘어지지 않는다. 줄과 줄 사이가 늦어지는 것은 LED에 아무 일도 아니다
static spi_device_handle_t spi; DMA_ATTR static uint32_t wave[WAVE_WORDS]; static uint8_t err[7][PER_HALF][3]; static TaskHandle_t drawer;
static uint16_t frame[2][7][PER_HALF][3]; static std::atomic<int> front{0}; static std::atomic<bool> g_want{false}, g_halt{false};          // 그림 두 장을 번갈아 쓴다. g_want: LED 전원이 있어야 하는지

// 고른 핀에만 SPI 출력을 잇고 나머지는 GPIO 0 V로 둔다. SPI도 쉴 때 0 V(D_POL = 0)라 바꾸는 순간에 튀지 않는다.
// esp_rom_gpio_connect_out_signal은 출력 허가를 SPI에 맡겨 쉬는 동안 선이 뜰 수 있으므로, 허가는 늘 GPIO가 쥐도록(OEN_SEL) 레지스터를 한 번에 쓴다
static void route(int pin, bool on) { REG_WRITE(GPIO_FUNC0_OUT_SEL_CFG_REG + pin * 4, (on ? FSPID_OUT_IDX : SIG_GPIO_OUT_IDX) | GPIO_FUNC0_OEN_SEL); }

static void pins_low(bool hold) {                                      // 데이터선과 LED 전원, 버저를 0 V로. 잠든 동안에도 붙잡아 둔다. 깰 때는 0 V로 맞춘 다음에 놓는다
    auto low = [&](int p) { gpio_num_t n = (gpio_num_t)p; gpio_set_level(n, 0); gpio_config_t g = {}; g.pin_bit_mask = 1ULL << p; g.mode = GPIO_MODE_OUTPUT; gpio_config(&g); if (hold) gpio_hold_en(n); else gpio_hold_dis(n); };
    low(PIN_LED_ON); low(PIN_BUZZ); for (int p : PIN_LED) low(p);
    if (hold) gpio_deep_sleep_hold_en(); else { gpio_deep_sleep_hold_dis(); gpio_force_unhold_all(); }
}

static void led_init() {
    esp_fill_random(err, sizeof err); for (auto& a : err) for (auto& b : a) for (uint8_t& e : b) e &= 3;                     // LED마다 깜빡임의 박자를 흩어 놓는다
    spi_bus_config_t b = {}; b.mosi_io_num = b.miso_io_num = b.sclk_io_num = b.quadwp_io_num = b.quadhd_io_num = b.data4_io_num = b.data5_io_num = b.data6_io_num = b.data7_io_num = -1;                   // 핀은 route가 직접 잇는다
    b.max_transfer_sz = sizeof wave; b.intr_flags = ESP_INTR_FLAG_IRAM; ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &b, SPI_DMA_CH_AUTO));
    spi_device_interface_config_t d = {}; d.clock_speed_hz = SPI_HZ; d.spics_io_num = -1; d.queue_size = 1; ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST, &d, &spi));
}
// 일곱 줄을 한 번씩 보낸다. 다 나갈 때까지 잠들어 기다리므로 CPU는 다른 일을 한다
static void led_send(bool black = false) {
    static const uint16_t zero[PER_HALF][3] = {}; static bool odd; int f = front; if (drawer && (odd = !odd)) xTaskNotifyGive(drawer);                        // 두 번 보내는 동안 다음 그림 한 장을 그리게 한다
    for (int ch = 0; ch < 7; ch++) {
        bool wing = ch < HALVES; int n = encode(black ? zero : frame[f][ch], err[ch], wing ? PER_HALF : LAMPS, wave);
        static spi_transaction_t t; t = {}; t.length = n * 32; t.tx_buffer = wave; route(PIN_LED[ch], true); esp_err_t e = spi_device_transmit(spi, &t); route(PIN_LED[ch], false); if (e != ESP_OK) vTaskDelay(1);
    }
}
// LED 전원. 까맣게 켜 두기만 해도 167 mA라 안 쓸 때는 끊는다. 전원이 없을 때 데이터선은 0 V여야 LED로 거꾸로 흘러들지 않는다
static void rail(bool on) {
    if (on) { gpio_set_level((gpio_num_t)PIN_LED_ON, 1); vTaskDelay(pdMS_TO_TICKS(20)); } else g_rail = false;                  // 전원은 10 ms에 걸쳐 올라온다
    led_send(true); led_send(true); if (!on) gpio_set_level((gpio_num_t)PIN_LED_ON, 0);
    g_rail = on;
}
static void led_task(void*) { esp_task_wdt_add(nullptr); for (;;) { esp_task_wdt_reset(); if (g_want != g_rail) rail(g_want); if (g_rail) led_send(); else vTaskDelay(pdMS_TO_TICKS(10)); } }

static void put_frame(const Rgb tree[HALVES][PER_HALF], const Rgb lamp[LAMPS]) {
    int b = front ^ 1; auto q = [](Q v) { return (uint16_t)std::max<int32_t>(0, std::min<int32_t>(FULL, (v.v * FULL + 32768) >> 16)); }; auto put = [&](uint16_t* o, const Rgb& c) { o[0] = q(c.r); o[1] = q(c.g); o[2] = q(c.b); };
    for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) put(frame[b][j][i], tree[j][i]);
    for (int i = 0; i < LAMPS; i++) put(frame[b][6][i], lamp[i]);
    front = b;
}

// ---------- 버저: 그리는 쪽이 곡과 시작 시각을 정하면 거기에 맞춰 연주한다
static std::atomic<int64_t> g_cue{0};                                  // 시작 시각(us) x 256 + 곡 번호 + 1. 0이면 멈춤
static int64_t cue(int song, int64_t t0, bool slow = false) { return t0 * 256 + song + 1 + (slow ? 128 : 0); }
static void sound_task(void*) {
    ledc_timer_config_t tc = {}; tc.speed_mode = LEDC_LOW_SPEED_MODE; tc.duty_resolution = LEDC_TIMER_13_BIT; tc.timer_num = LEDC_TIMER_0; tc.freq_hz = 2700; tc.clk_cfg = LEDC_USE_APB_CLK; ESP_ERROR_CHECK(ledc_timer_config(&tc));
    ledc_channel_config_t cc = {}; cc.gpio_num = PIN_BUZZ; cc.speed_mode = LEDC_LOW_SPEED_MODE; cc.channel = LEDC_CHANNEL_0; cc.timer_sel = LEDC_TIMER_0; ESP_ERROR_CHECK(ledc_channel_config(&cc));          // 듀티 0이면 늘 0 V라 코일에 전류가 흐르지 않는다
    static Buzzer b; Buzzer::Tone tone; int64_t seen = 0, t0 = 0; int cur = -1, last = 0, vol = 0; float gain = 0, loud = 0;
    for (;; vTaskDelay(pdMS_TO_TICKS(seen || last ? 4 : 10))) {
        if (int64_t q = g_cue; q != seen) { seen = q; if (q) { b.load(SONG[(q & 127) - 1]); t0 = q >> 8; cur = -1; gain = 1; } }
        int64_t elapsed = now_us() - t0; if (seen & 128) elapsed = elapsed * 5 / 6;
        if (!seen) gain *= .94f; else if (int i = b.find((int)(elapsed / 1000)); i != cur) { cur = i; if (i >= 0) { tone = Buzzer::tone(b.hit[i]); ledc_set_freq(LEDC_LOW_SPEED_MODE, LEDC_TIMER_0, (uint32_t)(tone.hz + .5f)); } }          // 멈추면 0.3초 동안 사그라든다
        if (int v = g_vol; v != vol) vol = v, loud = Buzzer::volume(v);
        float a = cur < 0 ? 0 : tone.at((elapsed - b.hit[cur].ms * 1000LL) * 1e-6f) * loud * gain; int duty = (int)(std::min(1.f, a) * Buzzer::DUTY * 8192);
        if (duty != last) { last = duty; ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, duty); ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0); }
    }
}

// ---------- 그리기: LED에 두 번 보낼 때마다 한 장 (1초에 73장)
static std::atomic<bool> g_hello{false};                               // 스위치로 켰을 때만 점등식으로 시작한다
static void draw_task(void*) {
    static Rgb tree[HALVES][PER_HALF], lamp[LAMPS], over[LAMPS]; int64_t start = now_us(), last = start, play0 = 0, cut = 0, zero0 = start; int shown = -1, playing = -1; float fade = 0, cap = g_cap, bar = 0, warn = 0; bool poor = false; Pick cur{LIGHTUP, SONGS, 0}, old = cur;
    auto slide = [](float& x, bool up, float step) { x = std::max(0.f, std::min(1.f, x + (up ? step : -step))); };
    esp_task_wdt_add(nullptr);                                         // 그리기, 보내기, 살피기 가운데 하나라도 30초 동안 멈추면 저절로 다시 켜진다
    for (;; ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(g_rail ? 100 : 20))) {
        esp_task_wdt_reset();
        int64_t t = now_us(); float dt = (t - last) * 1e-6f; last = t; int want = g_fx, play = g_play; int64_t zero = start;
        if (shown >= 0 && (want != shown || play >= 0)) g_hello = false;
        if (want != shown) { shown = want; zero = start = t; }
        if (play != playing) { playing = play; play0 = t; }
        if (playing >= 0 && (t - play0) * 1e-6f > SONG[playing].len) { int e = playing; g_play.compare_exchange_strong(e, -1); playing = -1; start = zero = t; }
        Pick p;
        if (playing >= 0) { p = {BELLS, playing, (t - play0) * 1e-6f}; zero = play0; }                          // 신청곡
        else if (g_hello) { p = {LIGHTUP, SONGS, (t - start) * 1e-6f}; if (p.t > 9.5f) { g_hello = false; start = t; } }
        else { p = pick(want, (t - start) * 1e-6); zero = t - (int64_t)(p.t * 1e6); }
        bool lit = g_on && !g_low && !g_halt; if (p.fx != cur.fx || (p.fx == BELLS && p.song != cur.song) || llabs(zero - zero0) > 200000) { old = cur; cut = t; zero0 = zero; } cur = p;          // 같은 효과라도 시간이 건너뛰면 새 장면으로 본다
        g_cue = playing >= 0 && lit && g_vol > 0 ? cue(playing, play0) : 0;                                                  // 직접 고른 곡과 알람의 곡만 소리를 낸다
        auto scene = [](const Pick& q) { Scene s; s.t = ticks(q.t); if (q.fx == BELLS) carol(s, SONG[q.song], s.t); return s; };
        memset((void*)tree, 0, sizeof tree); memset((void*)lamp, 0, sizeof lamp); slide(fade, lit, dt / .8f);                              // 부드럽게 켜고 끈다
        if (fade > 0) {
            Q w = fxm::smooth(0, .7, (double)std::min(1.f, (t - cut) * 1e-6f)); paint(p.fx, scene(p), w, tree, lamp);                             // 장면이 바뀔 때 0.7초 동안 겹친다
            if (w < 1) { Pick q = old; q.t += (t - cut) * 1e-6f; paint(q.fx, scene(q), Q(1) - w, tree, lamp); }
            float g = (t - g_gauge) * 1e-6f; if (g < 1.1f) gauge(g_level / 100., Q(1) - fxm::smooth(.7, 1.1, (double)g), tree);
        }
        bool show = t < g_bar && !g_halt; int pct = g_pct; poor = lit && (g_usb ? g_cell == Supply::BAD : pct < (poor ? 18 : 15)); slide(bar, show, dt / .3f); slide(warn, poor, dt / .3f);                        // 배터리 눈금과, 15% 아래에서 4초에 한 번 빨갛게 숨 쉬는 가운데 창
        brighten_lantern(lamp);
        float own = charge(pct, (double)bar, (double)(warn * fade), Q(.5) - Q(.5) * fxm::sn((Arc)((uint64_t)(t % 4000000) * 4294967296ULL / 4000000) + degrees(90)), lamp, over);
        cap += .15f * (g_cap - cap); g_ma = (int)(own + finish_window(fade * fade * g_level / 100.f, fade * fade * g_window / 100.f, std::max(0.f, LIMIT_MAX - own), std::max(0.f, cap - own), tree, lamp)); for (int i = 0; i < LAMPS; i++) add(lamp[i], over[i], 1);
        bool blink = g_low && !g_halt && fade <= 0 && (t / 1000) % 4000 < 250; if (blink) for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) if (LEDS[j][i].star) tree[j][i] = {.10, 0, 0};          // 배터리 부족: 별만 빨갛게 깜빡
        put_frame(tree, lamp); g_want = lit || fade > 0 || blink || show || bar > 0;
    }
}

// ---------- 전원: 전압 재기, 알람, 잠들기
enum Why : uint32_t { NORMAL, EMPTY, ALARM }; RTC_DATA_ATTR static uint32_t rtc_why = NORMAL, rtc_tries = 0; RTC_DATA_ATTR static int64_t rtc_due = 0, rtc_min = -1;          // 잠든 까닭, 빈 채로 깨어 본 횟수, 깨어날 시각(us), 알람을 마지막으로 살핀 분
static adc_oneshot_unit_handle_t adc; enum { VBAT, VBUS }; static adc_channel_t adc_ch[2]; static adc_cali_handle_t cal; static Supply supply;
static void volt_init() {
    adc_unit_t unit; adc_oneshot_unit_init_cfg_t uc = {}; uc.unit_id = ADC_UNIT_1; ESP_ERROR_CHECK(adc_oneshot_new_unit(&uc, &adc)); adc_oneshot_chan_cfg_t c = {}; c.atten = ADC_ATTEN_DB_12; c.bitwidth = ADC_BITWIDTH_DEFAULT;
    for (int i = 0; i < 2; i++) { ESP_ERROR_CHECK(adc_oneshot_io_to_channel(i == VBAT ? PIN_VSENSE : PIN_VBUS, &unit, &adc_ch[i])); ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, adc_ch[i], &c)); }
    adc_cali_curve_fitting_config_t k = {}; k.unit_id = ADC_UNIT_1; k.atten = ADC_ATTEN_DB_12; k.bitwidth = ADC_BITWIDTH_DEFAULT; if (adc_cali_create_scheme_curve_fitting(&k, &cal) != ESP_OK) cal = nullptr;
}
static float volt(int what, int n) {                                   // mV. 저항으로 나눈 전압을 잰다. ADC는 2.5 V(USB로는 4.77 V)까지만 정확하지만, 판단은 모두 4.6 V 아래에서 한다
    int sum = 0, ok = 0; for (int i = 0; i < n; i++) { int raw, v; if (adc_oneshot_read(adc, adc_ch[what], &raw) != ESP_OK) continue; if (!cal || adc_cali_raw_to_voltage(cal, raw, &v) != ESP_OK) v = raw * 2500 / 4095; sum += v, ok++; } return ok ? (what == VBAT ? 2.f : 21 / 11.f) * sum / ok : 0;          // 분압: 배터리 330k/330k, USB 100k/110k(5 V가 2.62 V라 잠든 C3도 확실히 높다고 읽는다)
}
constexpr gpio_num_t BTN[2] = {(gpio_num_t)PIN_BTN_MODE, (gpio_num_t)PIN_BTN_FX};

[[noreturn]] static void sleep_now(Why why, int64_t us) {              // 0.1 mA 아래로 잠든다. MODE 버튼이나 USB, 알람 시각에 처음부터 다시 켜진다
    rtc_why = why; rtc_due = wall() + us; g_halt = true; ESP_LOGI(TAG, "잠들기 (%d, %lld초)", (int)why, us / 1000000); web::power(false); for (int i = 0; i < 100 && g_rail; i++) vTaskDelay(pdMS_TO_TICKS(10));                // LED 전원이 꺼질 때까지 기다린다
    vTaskDelay(pdMS_TO_TICKS(50)); pins_low(true); gpio_config_t g = {}; g.pin_bit_mask = 1ULL << PIN_VBUS; g.mode = GPIO_MODE_INPUT; gpio_config(&g);                  // ADC로 쓰느라 꺼 둔 입력을 켠다. 안쪽 저항은 분압을 망가뜨리므로 쓰지 않는다(sdkconfig.defaults)
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_deep_sleep_enable_gpio_wakeup(1ULL << PIN_BTN_MODE, ESP_GPIO_WAKEUP_GPIO_LOW)); ESP_ERROR_CHECK_WITHOUT_ABORT(esp_deep_sleep_enable_gpio_wakeup(1ULL << PIN_VBUS, ESP_GPIO_WAKEUP_GPIO_HIGH)); if (us > 0) esp_sleep_enable_timer_wakeup(us);
    esp_deep_sleep_start();
}
[[noreturn]] static void sleep_empty() { sleep_now(EMPTY, (rtc_tries++ < 60 ? 60 : 600) * 1000000LL); }          // 1분마다 깨어 별을 깜빡여 비었음을 알린다. 한 시간이 지나면 10분마다 해서 남은 힘을 아낀다

// ---------- 버튼
struct Button {
    gpio_num_t pin; bool down, done; int64_t at = 0;
    Button(gpio_num_t p) : pin(p), down(gpio_get_level(p) == 0), done(down) {}                  // 잠을 깨운 누름은 세지 않는다
    int poll() {                                                       // 0 없음, 1 짧게, 2 길게
        bool d = gpio_get_level(pin) == 0; int r = 0; float t = since(at);
        if (d && !down) { at = now_us(); done = false; } else if (d && !done && t > .8f) { done = true; r = 2; } else if (!d && down && !done && t > .03f) r = 1;
        down = d; return r;
    }
};

// 지난 1분 동안 울릴 알람을 울린다. 같은 분에 겹치면 끄기, 켜기, 캐럴 차례로 한다
static void ring() {
    if (!clock_set()) return;
    each_minute(rtc_min, wall() / 60000000, [](int min) {
        uint32_t a[Alarm::MAX]; alarms(a);
        for (int turn_ = 0; turn_ < 3; turn_++) for (uint32_t v : a) {
            Alarm k = Alarm::unpack(v, SONGS); if (!k.used || !k.on || k.min != min || (k.what == Alarm::OFF ? 0 : k.what == Alarm::ON ? 1 : 2) != turn_) continue;
            ESP_LOGI(TAG, "알람 %02d:%02d (%d)", min / 60, min % 60, k.what); if (k.what < 0) { turn(k.what == Alarm::ON); continue; }
            bool was = g_on && !g_guest; turn(true); g_play = k.what; g_guest = !was;
        }
    });
    if (g_guest && g_play < 0) turn(false);                            // 꺼져 있던 트리는 곡이 끝나면 다시 끈다
}

static void ui_task(void*) {
    Button mode(BTN[0]), fx(BTN[1]); int tick = 0, dead = 0, tune = 0, n = 0; float sum = 0, lo = 9999, hi = 0, ma = 0; bool sure = false;
    esp_task_wdt_add(nullptr);
    for (;; vTaskDelay(pdMS_TO_TICKS(10))) {
        esp_task_wdt_reset(); int m = mode.poll(), f = fx.poll(); if (!g_on) f = 0;          // 잠들면 EFFECT로 깨울 수 없으니, 깨어 있을 때도 꺼진 트리는 MODE로만 켠다
        if (m || f) { seen_phone(); if (!web::live) web::power(true); }                    // 버튼을 누르면 꺼졌던 Wi-Fi도 다시 켜진다
        if (m == 2) turn(!g_on); else if (m && !g_on) turn(true);
        else if (m == 1) { if (g_play >= 0) g_play = -1; else { int fx = g_fx; g_fx = fx >= LIGHTUP && fx < FIREFLIES ? fx + 1 : LIGHTUP; } g_dirty = now_us(); }
        else if (f == 1) { int l = g_level; g_level = l < 20 ? 30 : l < 45 ? 60 : l < 80 ? 100 : 15; g_gauge = g_dirty = now_us(); g_ask = 3; }
        else if (f == 2) { if (g_play >= 0) g_play = -1; else { if (g_vol == 0) g_vol = 25; g_play = tune++ % SONGS; } }
        if (g_dirty && since(g_dirty) > 2) { g_dirty = 0; store(); }                                                         // 마지막으로 바꾼 지 2초 뒤에 저장
        if (float v = volt(VBAT, 4); v > 1000) sum += v, n++, lo = std::min(lo, v), hi = std::max(hi, v);                    // 배터리가 없을 때의 톱니를 놓치지 않게 자주 잰다
        ma += g_ma * .1f; if (++tick % 10) continue;

        // 0.1초마다: 전압과 배터리
        bool was = g_usb; if (n) supply.step(volt(VBUS, 16), sum / n, lo, hi, ma, other_ma(), g_rail);
        sum = ma = hi = 0; n = 0; lo = 9999;
        g_usb = supply.usb; g_low = supply.low; g_cap = (int)supply.cap; g_mv = (int)supply.vbat; g_pct = (int)(supply.pct + .5f); g_cell = supply.bad ? Supply::BAD : supply.cell; dead = g_low ? dead + 1 : 0;
        if (g_usb && !was) g_ask = g_on ? 3 : 10;                      // 꺼진 트리에 꽂으면 랜턴만 10초 켜서 보여 준다
        if (supply.cell != Supply::MAYBE) if (int s = g_ask.exchange(0)) g_bar = std::max<int64_t>(g_bar, now_us() + s * 1000000LL);
        if (supply.cell == Supply::NONE) g_bar = 0;
        // 알람과, 켜고 나서 저절로 끄기
        ring(); if (int h = g_timer; h && g_on && since(g_since) > h * 3600) turn(false);
        // Wi-Fi: 배터리로 쓸 때 10분 동안 아무도 없으면 끈다
        if (tick % 100 == 0) { if (web::phones()) seen_phone(); if (g_usb || web::has_saved()) web::power(true); else if (since(g_phone) > 600) web::power(false); }
        if (!sure && now_us() > 20000000 && web::live) { sure = true; esp_ota_mark_app_valid_cancel_rollback(); }                          // 예전 펌웨어의 휴대폰 업데이트로 올라왔어도, 20초 동안 잘 돌면 부트로더가 옛것으로 되돌리지 않게 한다
        // 잠들기
        if (g_usb || mode.down || fx.down || g_ask || now_us() < g_bar) continue;
        if (g_low && dead > 90) sleep_empty();
        if (!g_on && !g_low && since(g_since) > (web::phones() ? 600 : 20)) { uint32_t a[Alarm::MAX]; alarms(a); int64_t us = clock_set() ? until_alarm(a, SONGS, wall()) : 0; sleep_now(us ? ALARM : NORMAL, us); }
    }
}

extern "C" void app_main() {
    pins_low(false); volt_init(); gpio_config_t g = {}; g.pin_bit_mask = 1ULL << BTN[0] | 1ULL << BTN[1]; g.mode = GPIO_MODE_INPUT; g.pull_up_en = GPIO_PULLUP_ENABLE; gpio_config(&g);
    esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause(); bool timer = cause == ESP_SLEEP_WAKEUP_TIMER, woken = cause == ESP_SLEEP_WAKEUP_GPIO;
    led_init(); float bus = volt(VBUS, 64), v = volt(VBAT, 64), rest = v + other_ma() * CELL_OHM; bool usb = bus > 3000, plug = woken && (usb || (esp_sleep_get_gpio_wakeup_status() & (1ULL << PIN_BTN_MODE | 1ULL << PIN_VBUS)) == 1ULL << PIN_VBUS);                  // USB가 꽂힌 채로는 잠들지 않으니, 깨어 보니 USB가 있으면 꽂아서 깬 것이다
    uint32_t why = rtc_why; bool empty = (timer || woken) && why == EMPTY, alarm = timer && why == ALARM, dark = plug && !empty; rtc_why = NORMAL;                  // 꺼 둔 채 잠든 트리에 USB를 꽂았으면(dark) 불은 켜지 않고 배터리 눈금만 보여 준다
    if (!usb && !dark && rest < (empty ? REFILL_MV : START_MV)) {      // 불을 켜기 전에 쉬는 전압부터 본다. 비었으면 별만 한 번 깜빡이고 다시 잔다
        for (int j = 0; j < HALVES; j++) for (int i = 0; i < PER_HALF; i++) if (LEDS[j][i].star) frame[0][j][i][0] = FULL / 10;
        rail(true); for (int i = 0; i < 12; i++) led_send();
        rail(false); sleep_empty();
    }
    rtc_tries = 0; if (esp_reset_reason() == ESP_RST_BROWNOUT && !usb) supply.top = 250;                                                                          // 전압이 주저앉아 다시 켜졌으면 어둡게 시작한다
    supply.start(usb, v, other_ma()); g_mv = (int)v; g_usb = usb; g_pct = (int)(supply.pct + .5f); g_cap = (int)supply.cap; g_cell = supply.cell;
    esp_err_t e = nvs_flash_init(); if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) { nvs_flash_erase(); nvs_flash_init(); }
    load(); g_hello = !alarm && !dark; g_on = g_want = !alarm && !dark; g_ask = alarm ? 0 : !dark ? 3 : usb ? 10 : 0; g_since = now_us(); seen_phone();
    if (alarm) rtc_min = rtc_due / 60000000 - 1;                       // 알람에 깼으면 꺼진 채로 시작하고, 곧 ring이 그 분의 알람을 울린다
    xTaskCreate(draw_task, "draw", 6144, nullptr, 8, &drawer); xTaskCreate(led_task, "led", 4096, nullptr, 12, nullptr); xTaskCreate(sound_task, "sound", 4096, nullptr, 9, nullptr);
    web::power(true); xTaskCreate(ui_task, "ui", 6144, nullptr, 5, nullptr); ESP_LOGI(TAG, "LED %d개, VBAT %.2f V, USB %.2f V, 시작", FACES * HALVES * PER_HALF + LAMPS, v / 1000, bus / 1000);
}
