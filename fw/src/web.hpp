// 휴대폰 조종: Wi-Fi 공유기 흉내, 저절로 열리는 페이지, 펌웨어 업데이트
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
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
static const char PAGE[] = R"HTML(<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ChristmaSMTree</title>
<style>:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#101512;color:#f4efe4;font:16px/1.5 system-ui,sans-serif}main{max-width:440px;margin:auto;padding:20px 18px 40px}
h1{font-size:24px;margin:0}h1 b{color:#f0525a}h1 i{color:#3fb970;font-style:normal}h2{font-size:15px;color:#d9a520;margin:26px 0 8px}#i{color:#b9c2b6;margin:4px 0 14px;min-height:24px}
button,select{font:inherit;word-break:keep-all;width:100%;padding:12px;border-radius:10px;border:1px solid #3a453d;background:#1b231e;color:inherit}button.on{background:#7a1f24;border-color:#d9a520}button:active{filter:brightness(1.3)}.g{display:grid;grid-template-columns:1fr 1fr;gap:8px}
label{display:flex;justify-content:space-between;margin:14px 0 4px;color:#b9c2b6}label span{color:#f4efe4}input[type=range]{width:100%;height:32px;accent-color:#d9a520;margin:0}input[type=text],input[type=password],input:not([type]){width:100%;padding:12px;border:1px solid #3a453d;border-radius:10px;background:#1b231e;color:#f4efe4;font:inherit}p{color:#b9c2b6;font-size:14px;margin:6px 0}</style>
<main><h1>Christma<b>S</b><i>MT</i>ree</h1><p id=i>연결하는 중</p><button id=on></button>
<h2>불빛</h2><div class=g id=fx></div><label>밝기<span id=levelv></span></label><input id=level type=range min=5 max=100>
<h2>오르골</h2><div class=g id=sg></div><label>소리 크기<span id=volv></span></label><input id=vol type=range min=0 max=100 step=1>
<p><button id=rot></button></p>
<h2>예약</h2><select id=timer><option value=0>꺼지지 않음<option value=1>1시간 뒤 끄기<option value=2>2시간 뒤 끄기<option value=3>3시간 뒤 끄기<option value=4>4시간 뒤 끄기<option value=6>6시간 뒤 끄기<option value=8>8시간 뒤 끄기</select><p><button id=daily></button></p>
<h2>집 Wi-Fi 연결</h2><p id=network>연결 상태 확인 중</p><form id=wifi><label for=ssid>공유기 이름 (2.4 GHz)</label><input id=ssid name=ssid maxlength=32 required autocomplete=off><label for=pass>Wi-Fi 비밀번호</label><input id=pass name=pass type=password maxlength=63 autocomplete=new-password><p><button type=submit>저장하고 연결하기</button></p></form><p id=wifiresult>연결에 실패하면 ChristmaSMTree Wi-Fi가 다시 나타납니다.</p>
<h2>설정</h2><label>LED 전류 제한<span id=limitv></span></label><input id=limit type=range min=200 max=900 step=50><p>낮추면 어두워지고 배터리가 오래간다.</p>
<p><button id=swap></button></p>
<p>펌웨어 업데이트: firmware.bin을 고르고, 다시 켜진 뒤 1분은 끄지 않는다. 파일 고르기가 안 되면 크롬이나 사파리에서 192.168.4.1을 연다. <input id=f type=file accept=.bin></p><p id=u></p></main><script>
const $=x=>document.getElementById(x),R={level:v=>v+"%",vol:v=>v>0?v:"끔",limit:v=>v+" mA"},hold={};let S,busy=0;
const put=(b,t,o)=>{if(b.textContent!==t)b.textContent=t;b.className=o?"on":""};
function row(box,names,cur,go){if(box.children.length!==names.length){box.innerHTML="";names.forEach((n,i)=>{const b=document.createElement("button");b.onclick=()=>go(i);box.append(b)})}names.forEach((n,i)=>put(box.children[i],n,i===cur))}
function show(){const t=S.left<0?"":S.left>=60?", "+Math.floor(S.left/60)+"시간 "+S.left%60+"분 뒤 꺼짐":", "+S.left+"분 뒤 꺼짐";$("i").textContent=(S.usb?"USB 전원"+(S.bat<0?"":S.bat>1?", 배터리가 상했어요. 빼서 버려 주세요":S.bat?S.pct>99?", 배터리 가득 참":", 배터리 "+S.pct+"% 충전 중":", 배터리가 없거나 +와 −가 반대"):"배터리 "+S.pct+"%"+(S.on&&S.run>0?" (약 "+(S.run/60).toFixed(1)+"시간)":""))+t+(S.low?", 충전해 주세요":"");$("network").textContent=S.ip?"공유기 연결됨 · 접속 주소 http://"+S.ip:S.configured?"공유기 연결 중 또는 연결 실패 · 필요하면 트리 Wi-Fi에 접속하세요":"트리 Wi-Fi로 연결됨 · 공유기를 설정할 수 있어요";
put($("on"),S.on?"불 끄기":"불 켜기",S.on);row($("fx"),S.fxn,S.fx,i=>q("fx="+i));row($("sg"),S.songs,S.play,i=>q("play="+(S.play===i?-1:i)));
for(const k in R){if(!hold[k])$(k).value=S[k];$(k+"v").textContent=R[k](+$(k).value)}
put($("swap"),"오너먼트 빨강과 초록이 바뀌어 보이면 누르기"+(S.swap?" (바꿈)":""),S.swap);put($("rot"),"차례로 볼 때 캐럴 소리 "+(S.rot?"켜짐":"꺼짐"),S.rot);put($("daily"),S.timer?"매일 같은 시각에 다시 켜기 "+(S.daily?"켜짐":"꺼짐"):"매일 켜기는 끄는 시간을 먼저 고르세요",S.daily&&S.timer>0);if(document.activeElement!==$("timer"))$("timer").value=S.timer}
async function q(a=""){if(busy&&!a)return;busy++;try{S=await(await fetch("/api"+(a?"?"+a:""),{signal:AbortSignal.timeout?.(4000)})).json();show()}catch(e){$("i").textContent="트리와 연결이 끊겼어요"}busy--}
for(const k in R){let w;const s=()=>{clearTimeout(w);w=0;q(k+"="+$(k).value)};$(k).oninput=()=>{hold[k]=1;$(k+"v").textContent=R[k](+$(k).value);w=w||setTimeout(s,150)};$(k).onchange=()=>{hold[k]=0;s()}}
$("on").onclick=()=>q("on="+(S.on?0:1));for(const k of["rot","daily","swap"])$(k).onclick=()=>q(k+"="+(S[k]?0:1));$("timer").onchange=e=>{q("timer="+e.target.value);e.target.blur()};
$("f").onchange=e=>{const f=e.target.files[0];if(!f)return;const x=new XMLHttpRequest;x.open("POST","/update");x.upload.onprogress=p=>$("u").textContent="보내는 중 "+Math.round(100*p.loaded/p.total)+"%";x.onload=()=>$("u").textContent=x.status===200?"끝. 트리가 다시 켜져요":"실패: "+x.responseText;x.onerror=()=>$("u").textContent="보내다가 끊겼어요";x.send(f)};
$("wifi").onsubmit=async e=>{e.preventDefault();const p=new URLSearchParams({ssid:$("ssid").value,pass:$("pass").value});try{const r=await fetch('/wifi',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:p});if(!r.ok)throw Error(await r.text());$("pass").value='';$("wifiresult").textContent='저장했어요. 트리가 다시 켜져 공유기에 연결합니다. 실패하면 트리 Wi-Fi가 다시 나타나요.'}catch(e){$("wifiresult").textContent='저장 실패: '+e.message}};
q();setInterval(q,3000)</script>)HTML";

static esp_err_t page(httpd_req_t* r) { httpd_resp_set_type(r, "text/html; charset=utf-8"); httpd_resp_set_hdr(r, "Cache-Control", "no-store"); return httpd_resp_send(r, PAGE, HTTPD_RESP_USE_STRLEN); }

static esp_err_t api(httpd_req_t* r) {
    char q[96], v[12]; seen_phone();
    if (httpd_req_get_url_query_str(r, q, sizeof q) == ESP_OK) {
        auto num = [&](const char* k, int lo, int hi, auto&& set) { if (httpd_query_key_value(q, k, v, sizeof v) != ESP_OK) return; char* e; long n = strtol(v, &e, 10); if (e != v && !*e && n >= lo && n <= hi) { set((int)n); g_dirty = now_us(); } };
        num("fx", 0, FX_COUNT, [](int n) { g_play = -1; g_fx = n; turn(true); }); num("level", 5, 100, [](int n) { g_level = n; }); num("limit", 200, LIMIT_MAX, [](int n) { g_limit = n; }); num("vol", 0, 100, [](int n) { g_vol = n; });
        num("rot", 0, 1, [](int n) { g_rot = n; }); num("daily", 0, 1, [](int n) { g_daily = n; }); num("swap", 0, 1, [](int n) { g_swap = n; }); num("timer", 0, 8, [](int n) { g_timer = n; g_since = now_us(); }); num("on", 0, 1, [](int n) { turn(n); }); num("play", -1, SONGS - 1, [](int n) { if (n >= 0) turn(true); g_play = n; });
    }
    static char o[1100]; int k = 0; auto put = [&](const char* f, auto... a) { if (k < (int)sizeof o - 1) k += snprintf(o + k, sizeof o - k, f, a...); };          // 요청은 한 태스크가 차례로 처리한다
    put("{\"swap\":%d,\"fx\":%d,\"level\":%d,\"limit\":%d,\"vol\":%d,\"rot\":%d,\"daily\":%d,\"timer\":%d,\"on\":%d,\"play\":%d,", (int)g_swap.load(), g_fx.load(), g_level.load(), g_limit.load(), g_vol.load(), (int)g_rot.load(), (int)g_daily.load(), g_timer.load(), (int)g_on.load(), g_play.load());
    char ip[16]; ip_text(ip, sizeof ip);
    put("\"usb\":%d,\"bat\":%d,\"mv\":%d,\"pct\":%d,\"run\":%d,\"ma\":%d,\"low\":%d,\"left\":%d,\"configured\":%d,\"ip\":\"%s\",\"fxn\":[", (int)g_usb.load(), g_cell.load(), g_mv.load(), g_pct.load(), run_minutes(), g_ma.load(), (int)g_low.load(), minutes_left(), (int)saved.load(), ip);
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

// 새 펌웨어를 받는다. 다 받은 뒤 검사에 통과해야만 바꾸고, 새 펌웨어가 제대로 못 켜지면 부트로더가 옛것으로 되돌린다
static esp_err_t update(httpd_req_t* r) {
    auto fail = [&](const char* m) { httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, m); return ESP_FAIL; };
    const esp_partition_t* p = esp_ota_get_next_update_partition(nullptr); esp_ota_handle_t h; if (!p || r->content_len < 100000 || r->content_len > p->size) return fail("not a firmware file");
    static char b[4096]; int left = r->content_len, idle = 0; bool open = false; struct Busy { Busy() { g_ota = true; } ~Busy() { g_ota = false; } } busy;          // 받는 동안 소리를 멈추고 잠들지 않는다
    while (left > 0) {
        int n = httpd_req_recv(r, b, left < (int)sizeof b ? left : sizeof b); if (n == HTTPD_SOCK_ERR_TIMEOUT && ++idle < 3) continue;
        if (n <= 0) { if (open) esp_ota_abort(h); return ESP_FAIL; }
        idle = 0;
        if (!open) { if ((uint8_t)b[0] != 0xE9) return fail("not a firmware file"); if (esp_ota_begin(p, OTA_WITH_SEQUENTIAL_WRITES, &h) != ESP_OK) return fail("flash error"); open = true; }
        if (esp_ota_write(h, b, n) != ESP_OK) { esp_ota_abort(h); return fail("flash error"); }
        left -= n; seen_phone();
    }
    if (esp_ota_end(h) != ESP_OK || esp_ota_set_boot_partition(p) != ESP_OK) return fail("broken file");
    httpd_resp_sendstr(r, "ok"); vTaskDelay(pdMS_TO_TICKS(800)); esp_restart(); return ESP_OK;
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
static void wifi_event(void*, esp_event_base_t base, int32_t id, void*) {
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) { sta_connected = true; char ip[16]; ip_text(ip, sizeof ip); ESP_LOGI("web", "공유기 연결: http://%s/", ip); }
    else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) sta_connected = false;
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
            if (!attempting && now >= next) { esp_wifi_disconnect(); esp_wifi_connect(); started = now; attempting = true; }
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
    TRY(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_event, nullptr)); TRY(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, wifi_event, nullptr));
    char ssid[33] = {}, pass[64] = {}; nvs_handle_t nv;
    if (nvs_open("treewifi", NVS_READONLY, &nv) == ESP_OK) { size_t a = sizeof ssid, b = sizeof pass; saved = nvs_get_str(nv, "ssid", ssid, &a) == ESP_OK && ssid[0] && nvs_get_str(nv, "pass", pass, &b) == ESP_OK; nvs_close(nv); }
    wifi_config_t w = {}; strcpy((char*)w.ap.ssid, "ChristmaSMTree"); strcpy((char*)w.ap.password, "merryxmas"); w.ap.channel = 6; w.ap.max_connection = 4; w.ap.authmode = WIFI_AUTH_WPA2_PSK; TRY(esp_wifi_set_mode(WIFI_MODE_APSTA)); TRY(esp_wifi_set_config(WIFI_IF_AP, &w));
    if (saved) { wifi_config_t st = {}; memcpy(st.sta.ssid, ssid, strlen(ssid)); memcpy(st.sta.password, pass, strlen(pass)); TRY(esp_wifi_set_config(WIFI_IF_STA, &st)); TRY(esp_wifi_set_mode(WIFI_MODE_STA)); memset(&st, 0, sizeof st); } memset(pass, 0, sizeof pass);
    static char uri[] = "http://192.168.4.1/"; esp_netif_dhcps_stop(ap); esp_netif_dhcps_option(ap, ESP_NETIF_OP_SET, ESP_NETIF_CAPTIVEPORTAL_URI, uri, strlen(uri)); esp_netif_dhcps_start(ap);
    httpd_handle_t s; httpd_config_t h = HTTPD_DEFAULT_CONFIG(); h.stack_size = 7168; h.lru_purge_enable = true; h.max_open_sockets = 5; h.keep_alive_enable = true; h.keep_alive_idle = 20; h.keep_alive_interval = 5; h.keep_alive_count = 3; h.recv_wait_timeout = 10; TRY(httpd_start(&s, &h));
    httpd_uri_t a = {}; a.uri = "/"; a.method = HTTP_GET; a.handler = page; httpd_register_uri_handler(s, &a); a.uri = "/api"; a.handler = api; httpd_register_uri_handler(s, &a); a.uri = "/update"; a.method = HTTP_POST; a.handler = update; httpd_register_uri_handler(s, &a); a.uri = "/wifi"; a.handler = wifi_save; httpd_register_uri_handler(s, &a); httpd_register_err_handler(s, HTTPD_404_NOT_FOUND, lost);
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
