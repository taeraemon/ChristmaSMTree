// LED 신호를 SPI 데이터로 만든다. 하드웨어와 상관없는 계산이라 PC에서도 시험한다(test/host.cpp)
// SPI 한 칸이 312.5 ns이고 LED의 한 비트가 네 칸(1.25 us)이다: 0은 1000(높음 0.31 us), 1은 1110(높음 0.94 us)
#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include "leds.h"
#ifdef ESP_PLATFORM
#include "esp_attr.h"
#elif !defined(DRAM_ATTR)
#define DRAM_ATTR
#endif

constexpr int SPI_HZ = 3200000, FULL = 1020;                           // 80 MHz / 25. 그림은 8비트에 두 비트를 더한 0~1020이다
constexpr int WAVE_WORDS = 1 + PER_HALF * 3 + 1;                       // 앞뒤로 0을 10 us씩 붙인다. 첫 칸의 길이가 어긋나거나 줄을 옮기는 순간에도 선은 0 V다
static DRAM_ATTR constexpr auto WAVE = [] { std::array<uint32_t, 256> w{}; for (int v = 0; v < 256; v++) for (int b = 0; b < 8; b++) w[v] |= (v >> (7 - b) & 1 ? 0xEu : 0x8u) << ((b / 2) * 8 + (b % 2 ? 0 : 4)); return w; }();          // 밝기 한 바이트 -> 네 바이트(낮은 주소부터 나간다)

// 어두운 빛이 계단지지 않게, 8비트로 줄이며 남는 두 비트를 다음 번으로 넘긴다. 146 Hz로 새로 보내니 가장 느린 깜빡임도 37 Hz다
// rgb[i]가 참인 LED는 빨강-초록-파랑, 아니면 초록-빨강-파랑 순서로 보낸다
inline int encode(const uint16_t px[][3], uint8_t err[][3], const uint8_t* rgb, int n, uint32_t* out) {
    uint32_t* p = out; *p++ = 0;
    for (int i = 0; i < n; i++) {
        uint32_t b[3]; for (int k = 0; k < 3; k++) { int q = px[i][k]; if (q) q += err[i][k], err[i][k] = q & 3; b[k] = WAVE[std::min(255, q >> 2)]; }
        int swap = rgb && rgb[i]; p[0] = b[swap ? 0 : 1]; p[1] = b[swap ? 1 : 0]; p[2] = b[2]; p += 3;
    }
    *p++ = 0; return (int)(p - out);
}
