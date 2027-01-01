// 휴대폰 조종: Wi-Fi 공유기 흉내, 저절로 열리는 페이지(page.hpp), 집 공유기 연결과 시계 맞추기
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_netif_net_stack.h"
#include "esp_netif_sntp.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/apps/mdns.h"
#include "lwip/sockets.h"
#include "page.hpp"
#include "state.hpp"

namespace web {
static std::atomic<bool> saved{false}, sta_connected{false};
static esp_netif_t* sta_netif = nullptr;
static bool has_saved() { return saved; }
static void ip_text(char* out, size_t size) {
    esp_netif_ip_info_t info{};
    if (sta_connected && sta_netif && esp_netif_get_ip_info(sta_netif, &info) == ESP_OK)
        snprintf(out, size, IPSTR, IP2STR(&info.ip));
    else if (size) out[0] = 0;
}

// 이름: 공유기에 연결되면 같은 Wi-Fi에서 http://tree.local 로 열린다(Windows에서는 http://tree. 통신사 DNS가 모르는 .local에 가짜 주소를 주면 Windows는 그쪽을 믿는다). 그 이름을 다른 트리가 쓰고 있으면 tree-2, tree-3이 된다
static_assert(CONFIG_LWIP_NUM_NETIF_CLIENT_DATA >= 1, "fw/sdkconfig.tree를 지우고 다시 컴파일할 것");
static std::atomic<int> name_no{1};
static void name_text(char* out, size_t size) { int n = name_no; if (n > 1) snprintf(out, size, "tree-%d", n); else snprintf(out, size, "tree"); }
static esp_err_t name_start(void*) {                                   // lwIP 태스크에서 돈다. 한 번 켠 뒤에는 빼지 않는다: 빼도 lwIP의 타이머가 남아서 죽는다. 연결이 끊겼다 붙으면 lwIP가 다시 알린다
    static bool on = false; auto* n = (netif*)esp_netif_get_netif_impl(sta_netif); if (on || !n) return ESP_OK;
    on = true; mdns_resp_init();
    mdns_resp_register_name_result_cb([](netif* n, u8_t result, s8_t slot) {
        if (slot) return;
        if (result == MDNS_PROBING_CONFLICT) name_no++;
        char s[16]; name_text(s, sizeof s); if (result == MDNS_PROBING_CONFLICT) mdns_resp_rename_netif(n, s); else ESP_LOGI("web", "이름: http://%s.local/", s);
    });
    char s[16]; name_text(s, sizeof s); return mdns_resp_add_netif(n, s) == ERR_OK ? ESP_OK : ESP_FAIL;
}

static esp_err_t page(httpd_req_t* r) { httpd_resp_set_type(r, "text/html; charset=utf-8"); httpd_resp_set_hdr(r, "Cache-Control", "no-store"); return httpd_resp_send(r, PAGE, HTTPD_RESP_USE_STRLEN); }

static esp_err_t api(httpd_req_t* r) {
    char q[160], v[12], list[96]; seen_phone();
    if (httpd_req_get_url_query_str(r, q, sizeof q) == ESP_OK) {
        auto num = [&](const char* k, int lo, int hi, auto&& set) { if (httpd_query_key_value(q, k, v, sizeof v) != ESP_OK) return; char* e; long n = strtol(v, &e, 10); if (e != v && !*e && n >= lo && n <= hi) { set((int)n); g_dirty = now_us(); } };
        num("fx", 0, FX_COUNT, [](int n) { g_play = -1; g_fx = n; turn(true); }); num("level", 5, 100, [](int n) { g_level = n; }); num("window", 0, 100, [](int n) { g_window = n; }); num("vol", 0, 100, [](int n) { g_vol = n; });
        num("timer", 0, 8, [](int n) { g_timer = n; g_since = now_us(); }); num("on", 0, 1, [](int n) { turn(n); }); num("play", -1, SONGS - 1, [](int n) { if (n >= 0) turn(true); g_play = n; });
        uint32_t a[Alarm::MAX]; if (httpd_query_key_value(q, "alarms", list, sizeof list) == ESP_OK && parse_alarms(list, SONGS, a)) { for (int i = 0; i < Alarm::MAX; i++) g_alarm[i] = a[i]; g_dirty = now_us(); }
        if (httpd_query_key_value(q, "time", v, sizeof v) == ESP_OK) if (long s = strtol(v, nullptr, 10); s > 1767225600) { timeval now = {}; now.tv_sec = s; settimeofday(&now, nullptr); }          // 휴대폰의 시계(1970년부터 센 초)
    }
    static char o[1400]; int k = 0; auto put = [&](const char* f, auto... a) { if (k < (int)sizeof o - 1) k += snprintf(o + k, sizeof o - k, f, a...); };          // 요청은 한 태스크가 차례로 처리한다
    put("{\"fx\":%d,\"level\":%d,\"window\":%d,\"vol\":%d,\"timer\":%d,\"on\":%d,\"play\":%d,\"now\":%lld,\"alarms\":[", g_fx.load(), g_level.load(), g_window.load(), g_vol.load(), g_timer.load(), (int)g_on.load(), g_play.load(), clock_set() ? wall() / 1000000 : 0LL);
    bool comma = false; for (auto& a : g_alarm) if (Alarm k = Alarm::unpack(a, SONGS); k.used) { put("%s[%d,%d,%d]", comma ? "," : "", k.min, k.what, (int)k.on); comma = true; }
    char ip[16], name[16]; ip_text(ip, sizeof ip); name_text(name, sizeof name);
    put("],\"usb\":%d,\"bat\":%d,\"mv\":%d,\"pct\":%d,\"run\":%d,\"ma\":%d,\"low\":%d,\"left\":%d,\"configured\":%d,\"ip\":\"%s\",\"name\":\"%s\",\"fxn\":[", (int)g_usb.load(), g_cell.load(), g_mv.load(), g_pct.load(), run_minutes(), g_ma.load(), (int)g_low.load(), minutes_left(), (int)saved.load(), ip, name);
    for (int i = 0; i <= FX_COUNT; i++) put("%s\"%s\"", i ? "," : "", NAMES[i]);
    put("],\"songs\":["); for (int i = 0; i < SONGS; i++) put("%s\"%s\"", i ? "," : "", SONG[i].name);
    put("]}"); httpd_resp_set_type(r, "application/json; charset=utf-8"); httpd_resp_set_hdr(r, "Cache-Control", "no-store"); return httpd_resp_send(r, o, HTTPD_RESP_USE_STRLEN);
}

static bool form_decode(const char* src, char* out, size_t cap) {
    size_t n = 0;
    while (*src) {
        unsigned char c = *src++;
        if (c == '+') c = ' ';
        else if (c == '%') {
            if (!src[0] || !src[1]) return false;
            auto hex = [](char x) { return x >= '0' && x <= '9' ? x - '0' : x >= 'a' && x <= 'f' ? x - 'a' + 10 : x >= 'A' && x <= 'F' ? x - 'A' + 10 : -1; };
            int a = hex(src[0]), b = hex(src[1]); if (a < 0 || b < 0) return false;
            c = a * 16 + b; src += 2;
        }
        if (!c || n + 1 >= cap) return false;
        out[n++] = c;
    }
    out[n] = 0; return true;
}
// 트리에 보이는 공유기를 센 것부터 ["이름",신호(dBm)]으로 준다. 이름은 바이트 그대로 %XX로 싸서, 페이지가 그대로 /wifi에 되돌려 주면 한글이나 대소문자도 틀릴 일이 없다
static esp_err_t scan(httpd_req_t* r) {
    seen_phone(); httpd_resp_set_hdr(r, "Cache-Control", "no-store"); wifi_scan_config_t c = {}; c.home_chan_dwell_time = 30;                  // 채널 사이마다 잠깐 돌아와 휴대폰과의 연결을 지킨다
    if (esp_wifi_scan_start(&c, true) != ESP_OK) { httpd_resp_set_status(r, "503 Service Unavailable"); return httpd_resp_sendstr(r, "busy"); }          // 공유기에 붙어 보는 중이면 못 찾는다. 페이지가 다시 부른다
    static wifi_ap_record_t a[24]; uint16_t n = 24; if (esp_wifi_scan_get_ap_records(&n, a) != ESP_OK) n = 0;
    httpd_resp_set_type(r, "application/json"); httpd_resp_send_chunk(r, "[", 1); bool comma = false;
    for (int i = 0; i < n; i++) {
        const char* s = (const char*)a[i].ssid; auto m = a[i].authmode; bool skip = !*s || !strcmp(s, "ChristmaSMTree") || m == WIFI_AUTH_WPA_ENTERPRISE || m == WIFI_AUTH_WPA2_ENTERPRISE || m == WIFI_AUTH_WPA3_ENTERPRISE || m == WIFI_AUTH_WPA2_WPA3_ENTERPRISE || m == WIFI_AUTH_WPA3_ENT_192;          // 숨긴 것, 트리, 아이디까지 묻는 것
        for (int j = 0; j < i && !skip; j++) skip = !strcmp(s, (const char*)a[j].ssid);
        if (skip) continue;
        char o[120]; int k = snprintf(o, sizeof o, "%s[\"", comma ? "," : ""); comma = true;
        for (; *s; s++) k += snprintf(o + k, sizeof o - k, (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'Z') || (*s >= 'a' && *s <= 'z') ? "%c" : "%%%02X", (unsigned char)*s);
        k += snprintf(o + k, sizeof o - k, "\",%d]", a[i].rssi); httpd_resp_send_chunk(r, o, k);
    }
    httpd_resp_send_chunk(r, "]", 1); return httpd_resp_send_chunk(r, nullptr, 0);
}
static esp_err_t wifi_save(httpd_req_t* r) {
    char body[420], raw_ssid[100], raw_pass[193], ssid[33], pass[64];
    if (r->content_len <= 0 || r->content_len >= (int)sizeof body) return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "입력이 너무 깁니다");
    int n = 0; while (n < r->content_len) { int k = httpd_req_recv(r, body + n, r->content_len - n); if (k <= 0) return ESP_FAIL; n += k; } body[n] = 0;
    if (httpd_query_key_value(body, "ssid", raw_ssid, sizeof raw_ssid) != ESP_OK || httpd_query_key_value(body, "pass", raw_pass, sizeof raw_pass) != ESP_OK || !form_decode(raw_ssid, ssid, sizeof ssid) || !form_decode(raw_pass, pass, sizeof pass) || !ssid[0] || (pass[0] && strlen(pass) < 8))
        return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "Wi-Fi 이름 또는 비밀번호를 확인해 주세요");
    nvs_handle_t h; if (nvs_open("treewifi", NVS_READWRITE, &h) != ESP_OK) return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "저장 실패");
    esp_err_t e = nvs_set_str(h, "ssid", ssid); if (e == ESP_OK) e = nvs_set_str(h, "pass", pass); if (e == ESP_OK) e = nvs_commit(h); nvs_close(h);
    memset(pass, 0, sizeof pass); memset(raw_pass, 0, sizeof raw_pass); memset(body, 0, sizeof body);
    if (e != ESP_OK) return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "저장 실패");
    httpd_resp_sendstr(r, "ok");
    xTaskCreate([](void*) { vTaskDelay(pdMS_TO_TICKS(1500)); esp_restart(); }, "wifi-restart", 2048, nullptr, 3, nullptr);
    return ESP_OK;
}

// 어떤 주소를 열어도 트리 페이지로. 휴대폰이 "로그인이 필요한 Wi-Fi"로 알고 페이지를 저절로 띄운다
static esp_err_t lost(httpd_req_t* r, httpd_err_code_t) { httpd_resp_set_status(r, "302 Found"); httpd_resp_set_hdr(r, "Location", "http://192.168.4.1/"); httpd_resp_set_hdr(r, "Connection", "close"); httpd_resp_set_hdr(r, "Cache-Control", "no-store"); httpd_resp_send(r, "ChristmaSMTree", HTTPD_RESP_USE_STRLEN); return ESP_FAIL; }          // ESP_FAIL은 연결을 닫으라는 뜻
static void dns_task(void*) {                                          // AP에서만 캡티브 DNS를 제공한다
    int s = -1; sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_port = htons(53); a.sin_addr.s_addr = htonl(0xc0a80401);
    while (s < 0) { int fd = socket(AF_INET, SOCK_DGRAM, 0); if (fd >= 0 && bind(fd, (sockaddr*)&a, sizeof a) == 0) s = fd; else { if (fd >= 0) close(fd); vTaskDelay(pdMS_TO_TICKS(2000)); } }
    static uint8_t b[512];
    for (;;) {
        sockaddr_in c; socklen_t cl = sizeof c; int n = recvfrom(s, b, sizeof b - 16, 0, (sockaddr*)&c, &cl); if (n < 17 || (b[2] & 0x80) || b[4] || b[5] != 1) { if (n < 0) vTaskDelay(pdMS_TO_TICKS(200)); continue; }
        int q = 12; while (q < n && b[q]) q += b[q] + 1;
        q += 5; if (q > n) continue;
        bool v4 = b[q - 4] == 0 && b[q - 3] == 1; b[2] = 0x84; b[3] = 0; b[6] = 0; b[7] = v4; b[8] = b[9] = b[10] = b[11] = 0; n = q;
        if (v4) { const uint8_t ans[16] = {0xC0, 12, 0, 1, 0, 1, 0, 0, 0, 30, 0, 4, 192, 168, 4, 1}; memcpy(b + n, ans, 16); n += 16; }
        sendto(s, b, n, 0, (sockaddr*)&c, cl);
    }
}

static bool ready = false, live = false;
static std::atomic<bool> dropped{false};                               // 붙으려다 끊겼는지
static void wifi_event(void*, esp_event_base_t base, int32_t id, void* data) {
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) { sta_connected = true; esp_netif_sntp_start(); if (esp_netif_tcpip_exec(name_start, nullptr) != ESP_OK) ESP_LOGW("web", "이름을 알리지 못함"); char ip[16]; ip_text(ip, sizeof ip); ESP_LOGI("web", "공유기 연결: http://%s/", ip); }
    else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) { sta_connected = false; dropped = true; auto* d = (wifi_event_sta_disconnected_t*)data; ESP_LOGW("web", "공유기와 끊김: 이유 %d, 신호 %d dBm", d->reason, d->rssi); }
}
static void wifi_manager(void*) {
    bool fallback = !saved, was_connected = false, attempting = false;
    int64_t started = 0, next = 0;
    for (;;) {
        if (!live || !saved) { vTaskDelay(pdMS_TO_TICKS(1000)); continue; }
        int64_t now = now_us();
        if (sta_connected) {
            if (!was_connected || fallback) { esp_wifi_set_mode(WIFI_MODE_STA); fallback = false; ESP_LOGI("web", "공유기 모드로 전환"); }
            was_connected = true; attempting = false;
        } else {
            if (was_connected) { was_connected = false; fallback = true; esp_wifi_set_mode(WIFI_MODE_APSTA); next = 0; }
            if (attempting && now - started >= 15000000) { if (!fallback) { esp_wifi_set_mode(WIFI_MODE_APSTA); fallback = true; } attempting = false; next = now + 60000000; ESP_LOGW("web", "공유기 연결 실패, 트리 Wi-Fi 사용"); }
            if (!attempting && now >= next) { esp_wifi_disconnect(); vTaskDelay(pdMS_TO_TICKS(50)); dropped = false; esp_wifi_connect(); started = now; attempting = true; }
            else if (attempting && dropped.exchange(false)) esp_wifi_connect();          // 첫 시도를 거절하는 공유기가 있다(트리가 갑자기 다시 켜졌을 때 등). 15초 동안은 1초마다 다시 붙어 본다
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
// USB로만 한 번 공유기 정보를 전달한다. 입력 내용은 로그에 남기지 않는다.
static void serial_setup(void*) {
    char line[128] = {}; size_t len = 0; bool overflow = false;
    for (;;) {
        char ch; int n = read(STDIN_FILENO, &ch, 1);
        if (n != 1) { vTaskDelay(pdMS_TO_TICKS(5)); continue; }
        if (ch == '\r') continue;
        if (ch != '\n') { if (len + 1 < sizeof line) line[len++] = ch; else overflow = true; continue; }
        line[len] = 0;
        if (!overflow && strncmp(line, "TREEWIFI\t", 9) == 0) {
            char* ssid = line + 9; char* pass = strchr(ssid, '\t');
            if (pass) { *pass++ = 0; size_t a = strlen(ssid), b = strlen(pass);
                if (a && a <= 32 && (b == 0 || (b >= 8 && b <= 63))) {
                    nvs_handle_t h;
                    if (nvs_open("treewifi", NVS_READWRITE, &h) == ESP_OK) {
                        esp_err_t e = nvs_set_str(h, "ssid", ssid); if (e == ESP_OK) e = nvs_set_str(h, "pass", pass); if (e == ESP_OK) e = nvs_commit(h); nvs_close(h);
                        memset(line, 0, sizeof line);
                        if (e == ESP_OK) { ESP_LOGI("web", "USB Wi-Fi 설정 저장 완료"); vTaskDelay(pdMS_TO_TICKS(500)); esp_restart(); }
                    }
                }
            }
            ESP_LOGW("web", "USB Wi-Fi 설정 실패");
        }
        memset(line, 0, sizeof line); len = 0; overflow = false;
    }
}
static bool init() {                                                   // 무선이 안 되더라도 트리는 켜져 있어야 하므로 다시 시작하지 않는다
#define TRY(x) if (esp_err_t e = (x); e != ESP_OK) { ESP_LOGE("web", "%s: %s", #x, esp_err_to_name(e)); return false; }
    TRY(esp_netif_init()); if (esp_err_t e = esp_event_loop_create_default(); e != ESP_OK && e != ESP_ERR_INVALID_STATE) return false; static esp_netif_t* ap = nullptr; if (!ap) ap = esp_netif_create_default_wifi_ap(); if (!sta_netif) sta_netif = esp_netif_create_default_wifi_sta(); TRY(esp_netif_set_hostname(sta_netif, "christmasmtree")); wifi_init_config_t ic = WIFI_INIT_CONFIG_DEFAULT(); TRY(esp_wifi_init(&ic)); TRY(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    esp_sntp_config_t sntp = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org"); sntp.start = false; sntp.wait_for_sync = false; TRY(esp_netif_sntp_init(&sntp));          // 공유기에 연결되면 인터넷으로 시계를 맞춘다
    TRY(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_event, nullptr)); TRY(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, wifi_event, nullptr));
    char ssid[33] = {}, pass[64] = {}; nvs_handle_t nv;
    if (nvs_open("treewifi", NVS_READONLY, &nv) == ESP_OK) { size_t a = sizeof ssid, b = sizeof pass; saved = nvs_get_str(nv, "ssid", ssid, &a) == ESP_OK && ssid[0] && nvs_get_str(nv, "pass", pass, &b) == ESP_OK; nvs_close(nv); }
    wifi_config_t w = {}; strcpy((char*)w.ap.ssid, "ChristmaSMTree"); strcpy((char*)w.ap.password, "merryxmas"); w.ap.channel = 6; w.ap.max_connection = 4; w.ap.authmode = WIFI_AUTH_WPA2_PSK; TRY(esp_wifi_set_mode(WIFI_MODE_APSTA)); TRY(esp_wifi_set_config(WIFI_IF_AP, &w));
    if (saved) { wifi_config_t st = {}; st.sta.scan_method = WIFI_ALL_CHANNEL_SCAN; st.sta.sort_method = WIFI_CONNECT_AP_BY_SIGNAL; memcpy(st.sta.ssid, ssid, strlen(ssid)); memcpy(st.sta.password, pass, strlen(pass)); TRY(esp_wifi_set_config(WIFI_IF_STA, &st)); TRY(esp_wifi_set_mode(WIFI_MODE_STA)); memset(&st, 0, sizeof st); } memset(pass, 0, sizeof pass);
    static char uri[] = "http://192.168.4.1/"; esp_netif_dhcps_stop(ap); esp_netif_dhcps_option(ap, ESP_NETIF_OP_SET, ESP_NETIF_CAPTIVEPORTAL_URI, uri, strlen(uri)); esp_netif_dhcps_start(ap);
    httpd_handle_t s; httpd_config_t h = HTTPD_DEFAULT_CONFIG(); h.stack_size = 7168; h.lru_purge_enable = true; h.max_open_sockets = 5; h.keep_alive_enable = true; h.keep_alive_idle = 20; h.keep_alive_interval = 5; h.keep_alive_count = 3; h.recv_wait_timeout = 10; TRY(httpd_start(&s, &h));
    httpd_uri_t a = {}; a.uri = "/"; a.method = HTTP_GET; a.handler = page; httpd_register_uri_handler(s, &a); a.uri = "/api"; a.handler = api; httpd_register_uri_handler(s, &a); a.uri = "/scan"; a.handler = scan; httpd_register_uri_handler(s, &a); a.uri = "/wifi"; a.method = HTTP_POST; a.handler = wifi_save; httpd_register_uri_handler(s, &a); httpd_register_err_handler(s, HTTPD_404_NOT_FOUND, lost);
    xTaskCreate(dns_task, "dns", 3072, nullptr, 3, nullptr); xTaskCreate(wifi_manager, "wifi-manager", 3072, nullptr, 3, nullptr); xTaskCreate(serial_setup, "wifi-usb", 3072, nullptr, 3, nullptr); return true;
#undef TRY
}
// 켜고 끄기
static void power(bool on) {
    if (on == live) return;
    if (!ready && !(ready = init())) return;
    if (on) { if (esp_wifi_start() != ESP_OK) return; esp_wifi_set_max_tx_power(44); seen_phone(); } else esp_wifi_stop();          // 11 dBm이면 방 안에서 충분하고 순간 전류가 작다
    live = on; g_wifi = on;
}
static int phones() { wifi_sta_list_t l; return live && esp_wifi_ap_get_sta_list(&l) == ESP_OK ? l.num : 0; }
}  // namespace web
