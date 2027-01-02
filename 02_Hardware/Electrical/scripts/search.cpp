// route_base.py가 부르는 두 층 길찾기 (다익스트라). 꺾임, 비아, 다른 선을 밟는 값을 더한다.
#include <cstdint>
#include <queue>
#include <vector>
#include <algorithm>
using namespace std;
extern "C" __declspec(dllexport) int search(int N, const uint8_t* ok, const uint8_t* hit, const uint8_t* vok, const uint8_t* vhit, const float* hist, const float* tax, const int32_t* starts, int ns,
                                            const uint8_t* goal, int a0, int b0, int a1, int b1, float via, float soft, float drop, int32_t* out, int cap) {
    const int H = a1 - a0 + 1, W = b1 - b0 + 1, A = H * W, dy[8] = {-1, -1, 0, 1, 1, 1, 0, -1}, dx[8] = {0, 1, 1, 1, 0, -1, -1, -1};
    const float turn[5] = {0, .6f, 4, 9, 14}; const int64_t NN = (int64_t)N * N;
    // 상태 = (층 * A + 칸) * 9 + 방향(8 = 없음), 마지막 상태 = 채운 구리로 내려감
    const int S = 2 * A * 9, END = S; vector<float> dist(S + 1, 1e30f); vector<int> prev(S + 1, -1); typedef pair<float, int> P; priority_queue<P, vector<P>, greater<P>> pq;
    auto full = [&](int l, int c) { return l * NN + (int64_t)(c / W + a0) * N + c % W + b0; };
    auto push = [&](int s, float d, int from) { if (d < dist[s]) { dist[s] = d; prev[s] = from; pq.push({d, s}); } };
    for (int i = 0; i < ns; i++) { int l = starts[3 * i], y = starts[3 * i + 1] - a0, x = starts[3 * i + 2] - b0; if (y >= 0 && y < H && x >= 0 && x < W) push((l * A + y * W + x) * 9 + 8, 0, -1); }
    while (!pq.empty()) {
        auto [d, s] = pq.top(); pq.pop(); if (d > dist[s]) continue;
        int n = s / 9, di = s % 9, l = n / A, c = n % A;
        if (s == END || goal[full(l, c)]) {
            vector<int> p; for (int q = s; q >= 0; q = prev[q]) p.push_back(q); reverse(p.begin(), p.end()); int m = 0, last = -1;
            for (int q : p) { int L, C; if (q == END) { L = -1; C = last % A; } else { L = q / 9 / A; C = q / 9 % A; if (q / 9 == last) continue; last = q / 9; } if (m >= cap) return -2; out[3 * m] = L; out[3 * m + 1] = C / W + a0; out[3 * m + 2] = C % W + b0; m++; }
            return m;
        }
        int y = c / W, x = c % W; int64_t fc = full(0, c);
        if (drop >= 0 && vok[fc]) push(END, d + drop + (vhit[fc] ? soft * 3 : 0), s);
        for (int i = 0; i < 8; i++) {
            int yy = y + dy[i], xx = x + dx[i]; if (yy < 0 || yy >= H || xx < 0 || xx >= W) continue;
            int e = yy * W + xx; int64_t fe = full(l, e); if (!ok[fe]) continue;
            int w = di == 8 ? 0 : min((i - di + 8) % 8, (di - i + 8) % 8);
            push((l * A + e) * 9 + i, d + (dy[i] && dx[i] ? 1.414f : 1.f) + turn[w] + tax[fe] + (soft > 0 && hit[fe] ? soft + hist[fe] : 0), s);
        }
        if (vok[fc] && ok[full(1 - l, c)]) push(((1 - l) * A + c) * 9 + 8, d + via + (vhit[fc] ? soft * 3 : 0), s);
    }
    return 0;
}
