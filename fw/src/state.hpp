// 여러 태스크가 같이 보는 상태와 설정
#pragma once
#include <algorithm>
#include <atomic>
#include <cstdint>
#include "effects.hpp"
#include "esp_timer.h"
#include "nvs_flash.h"
#include "power.hpp"

// 시각은 늘 정수 마이크로초로 둔다. float 초로 두면 며칠 켜 놓았을 때 움직임이 끊긴다
static inline int64_t now_us() { return esp_timer_get_time(); }
static inline float since(int64_t t) { return (now_us() - t) * 1e-6f; }

static const char* NAMES[FX_COUNT + 1] = {"꼬마전구", "산타 썰매", "함박눈", "촛불", "캐럴", "따뜻한 점등식", "반짝이는 우주", "빨간 나선", "내리는 눈", "하얀 숨결", "황금빛 물결", "반딧불이", "차례로 보기"};
static std::atomic<int> g_fx{LIGHTUP}, g_level{40}, g_limit{LIMIT_MAX}, g_vol{25}, g_timer{0};
static std::atomic<bool> g_rot{false}, g_daily{false}, g_swap{true};                  // 차례로 볼 때 소리, 매일 켜기, 오너먼트 LED의 빨강과 초록 바꾸기
static std::atomic<int> g_play{-1}, g_mv{0}, g_ma{0}, g_pct{100}, g_cap{LIMIT_MAX}, g_cell{Supply::MAYBE};           // 연주할 곡, VBAT 전압, LED 전류, 배터리 %, 전원이 버티는 LED 전류, 배터리가 있는지
static std::atomic<bool> g_on{true}, g_usb{false}, g_low{false}, g_ota{false}, g_rail{false}, g_wifi{false};          // g_rail: LED 전원이 켜져 있는지
static std::atomic<int64_t> g_dirty{0}, g_since{0}, g_phone{0}, g_gauge{-10000000}, g_bar{0};             // 설정을 바꾼 때, 불을 켠(끈) 때, 휴대폰이 마지막으로 온 때, 밝기 눈금을 띄운 때, 배터리 눈금을 거둘 때
static std::atomic<int> g_ask{0};                                      // 띄워 달라고 한 배터리 눈금(초). 배터리가 있는지 안 다음에 띄운다

static inline void turn(bool on) { if (g_on != on) { g_on = on; g_since = now_us(); if (on) g_ask = 3; else g_play = -1, g_ask = 0, g_bar = 0; } }          // 켜면 배터리 눈금을 3초 보여 준다
static inline void seen_phone() { g_phone = now_us(); }
static int minutes_left() { int h = g_timer; return h && g_on ? std::max(0, (int)(h * 60 - since(g_since) / 60)) : -1; }
// LED 색 말고 쓰는 전류(mA). 까맣게 켜져만 있는 LED 칩이 167 mA, ESP는 Wi-Fi 공유기 노릇을 하는 동안 수신기를 끌 수 없어 85 mA(데이터시트 수신 84 mA), 무선을 끄면 25 mA 남짓
static float other_ma() { return (g_rail ? chip_ma() : 0) + (g_wifi ? 85 : 25); }
static int run_minutes() { return g_usb ? -1 : (int)(3000 * .85f * g_pct / 100 / (g_ma + other_ma()) * 60); }          // 3000 mAh로 본 남은 시간

static void load() {
    nvs_handle_t h; if (nvs_open("tree", NVS_READONLY, &h) != ESP_OK) return;
    int32_t v; auto get = [&](const char* k, int lo, int hi, auto& o) { if (nvs_get_i32(h, k, &v) == ESP_OK && v >= lo && v <= hi) o = v; };
    if (nvs_get_i32(h, "fx8", &v) == ESP_OK && v >= 0 && v <= FX_COUNT) g_fx = v;
    else if (nvs_get_i32(h, "fx7", &v) == ESP_OK && v >= 0 && v <= 10) g_fx = v == 10 ? (int)FX_COUNT : v;
    else if (nvs_get_i32(h, "fx6", &v) == ESP_OK && v >= 0 && v <= 8) g_fx = v == 8 ? (int)FX_COUNT : v;
    else if (nvs_get_i32(h, "fx5", &v) == ESP_OK && v >= 0 && v <= 7) g_fx = v == 7 ? (int)FX_COUNT : v;
    if (nvs_get_i32(h, "vol4", &v) == ESP_OK && v >= 0 && v <= 100) g_vol = v;
    else if (nvs_get_i32(h, "vol3", &v) == ESP_OK && v >= 0 && v <= 10) g_vol = v == 0 ? 0 : (int)roundf(100 * logf((.055f * powf(18, v / 10.f)) / .004f) / logf(250.f));
    get("level2", 5, 100, g_level); get("limit", 200, LIMIT_MAX, g_limit); get("timer", 0, 8, g_timer); get("rot", 0, 1, g_rot); get("daily", 0, 1, g_daily); get("swap2", 0, 1, g_swap); nvs_close(h);
}
static void store() {
    nvs_handle_t h; if (nvs_open("tree", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_i32(h, "fx8", g_fx); nvs_set_i32(h, "level2", g_level); nvs_set_i32(h, "limit", g_limit); nvs_set_i32(h, "vol4", g_vol); nvs_set_i32(h, "timer", g_timer); nvs_set_i32(h, "rot", g_rot); nvs_set_i32(h, "daily", g_daily); nvs_set_i32(h, "swap2", g_swap); nvs_commit(h); nvs_close(h);
}
