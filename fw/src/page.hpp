// 휴대폰 조종 페이지. 트리 없이 PC에서 보려면 python tools/web_preview.py
#pragma once
static const char PAGE[] = R"HTML(<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover"><title>ChristmaSMTree</title>
<style>
:root{color-scheme:dark;--line:#3a453d;--card:#1b231e;--dim:#b9c2b6;--gold:#d9a520;--red:#7a1f24}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{height:100%;margin:0}
body{display:flex;flex-direction:column;height:100dvh;max-width:440px;max-height:860px;margin:auto;padding:12px 14px max(10px,env(safe-area-inset-bottom));gap:10px;background:#101512;color:#f4efe4;font:16px/1.35 system-ui,sans-serif;word-break:keep-all}
h1{font-size:21px;margin:0}h1 b{color:#f0525a}h1 i{color:#3fb970;font-style:normal}
p{margin:0;color:var(--dim);font-size:14px}
header{display:flex;align-items:center;gap:12px}header div{flex:1;min-width:0}
button,select,input{font:inherit;color:inherit;border:1px solid var(--line);border-radius:10px;background:var(--card)}
button{padding:0 10px;min-height:44px}button:active{filter:brightness(1.35)}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--gold);outline-offset:1px}
.on{background:var(--red);border-color:var(--gold)}
#on{min-width:86px;font-weight:600}
section{flex:1;min-height:0;display:none;flex-direction:column;gap:10px;overflow:auto}section.show{display:flex}
nav{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}nav button{min-height:46px;padding:0;color:var(--dim)}nav .on{color:#f4efe4;font-weight:600}
#fx{flex:1;min-height:0;display:grid;grid-template:repeat(4,minmax(0,1fr)) 44px/repeat(3,minmax(0,1fr));gap:6px}
#fx button{display:flex;flex-direction:column;align-items:center;min-height:0;padding:3px 2px 5px;font-size:14px;overflow:hidden;background:#0b0f0d}
#fx .on{background:var(--red)}
#fx canvas{flex:1 1 0;min-height:0;width:100%;object-fit:contain}
#fx button:last-child{grid-column:1/-1;flex-direction:row;justify-content:center;gap:6px;padding:2px}#fx button:last-child canvas{flex:none;width:38px;height:38px}
.bar{display:grid;grid-template-columns:76px 1fr 44px;align-items:center;gap:8px;min-height:40px}.bar span{text-align:right}
input[type=range]{width:100%;height:40px;margin:0;padding:0;border:0;background:none;accent-color:var(--gold)}
#sg{flex:1;min-height:0;max-height:560px;display:grid;grid-template-columns:1fr 1fr;grid-auto-rows:minmax(0,1fr);gap:6px}#sg button{min-height:0;padding:0 6px;font-size:14px;line-height:1.15;overflow:hidden}
.row{display:flex;align-items:center;gap:8px;min-height:44px}.row>:first-child{flex:1}
.al{display:grid;grid-template-columns:50px 104px minmax(0,1fr) 36px;gap:6px;min-height:44px}
.al input,.al select{width:100%;min-width:0;height:44px;padding:0 8px}.al input{position:relative;text-align:center}.al input::-webkit-calendar-picker-indicator{position:absolute;inset:0;width:auto;height:auto;opacity:0}.al.off input,.al.off select{opacity:.5}
.sw{position:relative;min-height:28px;height:28px;width:48px;padding:0;align-self:center;border-radius:14px}.sw:after{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:var(--dim);transition:left .15s}.sw.on:after{left:23px;background:#fff}
.x{padding:0;border:0;background:none;color:var(--dim);font-size:20px}
#al{display:flex;flex-direction:column;gap:8px}#al:empty{display:none}
#clock{font-size:20px;color:#f4efe4}#timer{height:44px;padding:0 8px}
form{flex:1;min-height:0;display:flex;flex-direction:column;gap:8px}#ap{flex:1;min-height:92px;overflow:hidden auto;display:flex;flex-direction:column;gap:6px}#ap button{flex:none;display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:42px;text-align:left}#ap span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#ap small{color:var(--dim);white-space:nowrap}[hidden]{display:none!important}label{display:block;color:var(--dim);font-size:14px}label input{display:block;width:100%;height:46px;padding:0 12px;margin-top:4px;color:#f4efe4;font-size:16px}
@media(max-height:700px){body{padding-top:8px;gap:8px}section{gap:8px}nav button{min-height:42px}.bar{min-height:36px}input[type=range]{height:36px}
#fx button{padding:1px 2px 3px;font-size:13px}#fx span{text-shadow:0 0 3px #000,0 0 3px #000,0 0 5px #000}#fx button:not(:last-child) span{margin-top:-13px;z-index:1}
#al{gap:6px}.al{min-height:40px}.al input,.al select{height:40px}}
</style>
<header><div><h1>Christma<b>S</b><i>MT</i>ree</h1><p id=i>연결하는 중</p></div><button id=on></button></header>

<section id=t0><div id=fx></div>
<div><label class=bar>트리 밝기<input id=level type=range min=5 max=100><span id=levelv></span></label>
<label class=bar>창문 밝기<input id=window type=range min=0 max=100><span id=windowv></span></label></div></section>

<section id=t1><div id=sg></div>
<label class=bar>소리 크기<input id=vol type=range min=0 max=100><span id=volv></span></label></section>

<section id=t2><div class=row><div><p>트리 시계</p><span id=clock></span></div><button id=sync>휴대폰 시각으로 맞추기</button></div>
<p>알람은 매일 반복돼요</p><div id=al></div><button id=add>알람 추가</button>
<div class=row><span>켜고 나서 저절로 끄기</span><select id=timer aria-label="켜고 나서 저절로 끄기"><option value=0>안 함<option value=1>1시간 뒤<option value=2>2시간 뒤<option value=3>3시간 뒤<option value=4>4시간 뒤<option value=6>6시간 뒤<option value=8>8시간 뒤</select></div></section>

<section id=t3><p id=network></p><form id=wifi><div class=row><span>공유기 고르기</span><button type=button id=scan>다시 찾기</button></div><div id=ap></div><label id=other hidden>공유기 이름<input id=ssid maxlength=32 autocomplete=off autocapitalize=off></label><label>비밀번호<input id=pass type=password maxlength=63 autocomplete=new-password></label><button>연결하기</button></form><p id=result>연결해 두면 트리를 껐다 켜도 시계가 저절로 맞아요</p></section>

<nav id=tabs><button>불빛</button><button>캐럴</button><button>알람</button><button>Wi-Fi</button></nav>
<script>
const $=id=>document.getElementById(id),el=(tag,cls="")=>{const e=document.createElement(tag);e.className=cls;return e},put=(b,t,on)=>{if(b.textContent!==t)b.textContent=t;b.classList.toggle("on",!!on)};
let S,busy=0;

// ---------- 트리와 주고받기
async function q(a=""){if(busy&&!a)return;busy++;try{S=await(await fetch("/api"+(a?"?"+a:""),{signal:AbortSignal.timeout?.(4000)})).json();show()}catch(e){$("i").textContent="트리와 연결이 끊겼어요"}busy--}
function battery(){
  if(!S.usb)return"배터리 "+S.pct+"%"+(S.on&&S.run>0?", 약 "+(S.run/60).toFixed(1)+"시간":"")+(S.low?", 충전해 주세요":"");
  return"USB 전원"+(S.bat<0?"":S.bat>1?", 배터리가 상했어요. 빼서 버려 주세요":!S.bat?", 배터리가 없거나 +와 −가 반대":S.pct>99?", 배터리 가득 참":", 배터리 "+S.pct+"% 충전 중")}
function show(){
  $("i").textContent=battery()+(S.left<0?"":", "+(S.left<60?"":Math.floor(S.left/60)+"시간 ")+S.left%60+"분 뒤 꺼짐");
  put($("on"),S.on?"불 끄기":"불 켜기",S.on);
  if(!$("fx").children.length)tiles();[...$("fx").children].forEach((b,i)=>b.classList.toggle("on",i===S.fx));
  if(!$("sg").children.length)S.songs.forEach((n,i)=>{const b=el("button");b.onclick=()=>q("play="+(S.play===i?-1:i));$("sg").append(b)});
  S.songs.forEach((n,i)=>put($("sg").children[i],(i===S.play?"■ ":"")+n,i===S.play));
  for(const k in R)if(!hold[k]){$(k).value=S[k];$(k+"v").textContent=R[k](S[k])}
  $("clock").textContent=S.now?new Date(S.now*1000).toLocaleTimeString("ko-KR",{timeZone:"Asia/Seoul",hour:"numeric",minute:"2-digit"}):"모름";
  if(document.activeElement!==$("timer"))$("timer").value=S.timer;
  if(!wait&&!$("al").contains(document.activeElement)&&JSON.stringify(A)!==JSON.stringify(S.alarms)){A=S.alarms;rows()}
  $("network").textContent=S.ip?"공유기에 연결됐어요. 같은 Wi-Fi의 휴대폰에서는 http://"+S.name+".local, Windows에서는 http://"+S.name+" 로 열려요. 안 되면 http://"+S.ip:S.configured?"공유기에 연결하지 못했어요. 이름과 비밀번호를 다시 넣어 주세요":"집 공유기에 연결하면 집 Wi-Fi에서도 http://tree.local 로 열 수 있어요"}

// ---------- 밝기와 소리 크기
const pct=v=>v>0?v+"%":"끔",R={level:pct,window:pct,vol:pct},hold={};
for(const k in R){let w;const send=()=>{clearTimeout(w);w=0;q(k+"="+$(k).value)};$(k).oninput=()=>{hold[k]=1;$(k+"v").textContent=R[k](+$(k).value);w=w||setTimeout(send,150)};$(k).onchange=()=>{hold[k]=0;send()}}
$("on").onclick=()=>S&&q("on="+(S.on?0:1));$("timer").onchange=e=>{q("timer="+e.target.value);e.target.blur()};

// ---------- 알람: [0시부터 센 분, 할 일(-1 켜기, -2 끄기, 0부터 곡), 켜 두었는지]
let A=[],wait=0;
const MAX=6,hhmm=m=>String(Math.floor(m/60)).padStart(2,0)+":"+String(m%60).padStart(2,0);
function save(ms=0){clearTimeout(wait);wait=setTimeout(async()=>{await q("alarms="+(A.map(a=>a.join(".")).join()||"-"));wait=0},ms)}
function rows(){
  $("al").replaceChildren(...A.map((a,i)=>{
    const r=el("div","al"),s=el("button","sw"),t=el("input"),d=el("select"),x=el("button","x"),paint=()=>{s.classList.toggle("on",!!a[2]);s.setAttribute("aria-checked",!!a[2]);r.classList.toggle("off",!a[2])};
    s.setAttribute("role","switch");s.ariaLabel="알람 켜기";s.onclick=()=>{a[2]=a[2]?0:1;paint();save()};
    t.type="time";t.value=hhmm(a[0]);t.ariaLabel="시각";t.onchange=()=>{if(t.value){const[h,m]=t.value.split(":");a[0]=h*60+ +m;save(400)}};
    d.ariaLabel="할 일";[["불 켜기",-1],["불 끄기",-2],...S.songs.map((n,i)=>["♪ "+n,i])].forEach(([n,v])=>d.add(new Option(n,v)));d.value=a[1];d.onchange=()=>{a[1]=+d.value;save();d.blur()};
    x.textContent="✕";x.ariaLabel="알람 지우기";x.onclick=()=>{A=A.filter(b=>b!==a);rows();save()};
    paint();r.append(s,t,d,x);return r}));
  $("add").hidden=A.length>=MAX}
$("add").onclick=()=>{const has=w=>A.some(a=>a[1]===w);const n=A.filter(a=>a[1]>=0).length;A.push(!has(-1)?[1080,-1,1]:!has(-2)?[1380,-2,1]:[1140+60*n,n,1]);rows();save()};
const sync=()=>q("time="+Math.round(Date.now()/1000));$("sync").onclick=async()=>{await sync();$("sync").textContent="맞췄어요";setTimeout(()=>$("sync").textContent="휴대폰 시각으로 맞추기",1500)};

// ---------- 집 Wi-Fi
let net="",nets=[],seek=0;                                              // net: 고른 공유기. 트리가 %XX로 싸서 준 이름을 그대로 돌려준다. "?"는 직접 쓰기
const plain=n=>{try{return decodeURIComponent(n)}catch(e){const b=[];n.replace(/%(..)|(.)/g,(_,h,c)=>b.push(h?parseInt(h,16):c.charCodeAt()));return new TextDecoder("euc-kr").decode(new Uint8Array(b))}};
function aps(){$("ap").replaceChildren(...[...nets,["?"]].map(([n,db])=>{const b=el("button",n===net?"on":""),s=el("span"),w=el("small");b.type="button";s.textContent=n==="?"?"목록에 없어요, 직접 쓸게요":plain(n);w.textContent=n==="?"?"":db>-60?"신호 강함":db>-75?"신호 보통":"신호 약함";b.append(s,w);b.onclick=()=>{net=n;$("other").hidden=n!=="?";[...$("ap").children].forEach(x=>x.classList.toggle("on",x===b));$(n==="?"?"ssid":"pass").focus()};return b}))}
async function scan(){if(seek)return;seek=1;$("scan").textContent="찾는 중";for(let k=0;k<7;k++){try{const r=await fetch("/scan",{signal:AbortSignal.timeout?.(9000)});if(r.ok){nets=await r.json();break}}catch(e){}await new Promise(r=>setTimeout(r,2500))}seek=0;$("scan").textContent="다시 찾기";aps()}
$("scan").onclick=scan;
$("wifi").onsubmit=async e=>{e.preventDefault();const n=net==="?"?encodeURIComponent($("ssid").value):net;if(!n)return $("result").textContent="공유기를 먼저 골라 주세요";try{const r=await fetch("/wifi",{method:"POST",body:"ssid="+n+"&pass="+encodeURIComponent($("pass").value)});if(!r.ok)throw Error(await r.text());$("pass").value="";$("wifi").hidden=true;$("result").textContent="저장했어요. 트리가 다시 켜지면서 공유기에 연결해요. 잠시 뒤 휴대폰도 집 Wi-Fi로 바꾸고 http://tree.local 을 열어 보세요. 연결하지 못하면 ChristmaSMTree Wi-Fi가 다시 나타나요"}catch(e){$("result").textContent="저장하지 못했어요: "+e.message}};

// ---------- 불빛 미리보기: effects.hpp의 식으로 작은 트리를 그린다. LED가 적어서 나선의 꼬리는 길게, 밝고 어두운 차이는 크게 했다. l은 LED 하나(az 방위각, h 높이, k와 k2 난수, big 오너먼트, star 별)
const C={warm:[1,.5,.15],gold:[1,.43,.05],candle:[1,.3,.03],red:[1,.018,.012],green:[.03,.72,.06],snow:[.72,.84,1],deer:[1,.34,.05]},ORN=[C.red,C.gold,C.green];
const{sin,exp,max,min,floor,abs}=Math,sm=(a,b,x)=>{x=max(0,min(1,(x-a)/(b-a)));return x*x*(3-2*x)},gs=(x,w)=>exp(-x*x/w/w),turn=a=>((a+180)%360+360)%360-180,rnd=i=>abs(sin(i*12.9898)*43758.5)%1,beat=(x,p)=>max(0,sin(x))**p;
const mix=(...p)=>{const c=[0,0,0];for(const[a,k]of p)for(let i=0;i<3;i++)c[i]+=a[i]*k;return c};
const tw=(l,t,p=8)=>beat(.7*t+1.3*t*l.k+50*l.k2,p),warm=(l,t,g)=>mix(l.star?[C.gold,g*(.75+.25*sin(2*t))]:l.big?[ORN[l.hue],g*(.42+.22*sin(.8*t+6.3*l.k))]:[C.warm,g*(.13+.75*tw(l,t))]);
const FX=[
  (l,t)=>warm(l,t,1),
  (l,t)=>{const s=t%10.2,now=s*1050/9,e=s-9;if(e>0)return mix([warm(l,t,sm(0,.5,e)*(1-sm(.9,1.2,e))),1],[C.gold,l.star?1.6*exp(-1.4*e):0]);if(l.star)return mix([C.gold,.05+.95*sm(860,960,now)]);
    let best=9,lag=0;for(let k=0;k<4;k++){const a=l.az+360*k;if(a>960)break;const d=l.h-.16-.76*a/900;if(abs(d)<abs(best)){best=d;lag=now-a}}const b=gs(best,.085);
    return mix([C.snow,.1*tw(l,t,24)],[C.red,1.5*b*gs(lag-4,7)],[C.deer,.5*b*(gs(lag-24,9)+gs(lag-47,9))],[best>.02?C.snow:C.red,.95*b*gs(lag-76,10)],[C.gold,lag>88?b*exp(-(lag-88)/85)*(sin(300*l.k+9*t)>.1?.75:.12):0],[ORN[l.hue],l.big&&lag>80?.55+.9*exp(-.04*(lag-80)):0])},
  (l,t)=>{if(l.star)return mix([C.snow,.45+.15*sin(1.3*t)]);if(l.big)return mix([C.red,.2+.05*sin(t+6*l.k)]);let f=0;for(const m of[0,31]){const p=rnd(l.col+m+1),v=.07+.045*(p*7%1);f+=gs(l.h-1.15+(v*t+p)%1.25-.03*sin(1.1*t+20*p),.045)}return mix([C.snow,.85*f+.1*tw(l,.8*t,6)],[[.002,.005,.016],1])},
  (l,t)=>{const f=t=>.72+.16*sin(7.3*t+40*l.k)+.12*sin(12.7*t+60*l.k2)*sin(3.1*t+9*l.k);return mix(l.star?[C.gold,.3+.05*sin(t)]:[C.candle,l.big?.85*f(t):.035+.03*f(t/2)])},
  (l,t)=>{let s=0,top=0;for(let n=floor(t/.6),k=n;k>n-5;k--){const e=t-k*.6,h=.18+.72*rnd(k+3),d=Math.hypot((l.h-h)*3.2,turn(l.az-k*137.5)/75);s+=l.big?1.3*exp(-2.6*e-d*d/.5625):.9*exp(-2.2*e)*gs(d-1.6*e,.22);if(h>.8)top+=exp(-2*e)}return l.star?mix([C.gold,.4+top]):l.big?mix([ORN[l.hue],.1+s]):mix([C.warm,.05+.12*tw(l,t)],[C.gold,s])},
  (l,t)=>{const s=t%10;if(l.star)return mix([C.gold,.5+.35*sin(1.4*t)]);const d=.22*s-l.h;return d<-.12?mix([C.warm,.025*tw(l,t,20)]):mix([C.warm,(.13+.75*tw(l,t))*sm(0,.35,d)*(1-sm(8.5,10,s))+gs(d,.06)*(l.k>.35?1:.2)])},
  (l,t)=>{if(l.star)return[1,.39,.14];const r=floor(l.k*99)%8,w=r<3?1.7:r<6?2.3:r<7?3.1:4.6,b=.08+.68*beat(w*t+70*l.k,5)+.2*beat(6*t+90*l.k2,10),s=floor(l.k*997)%10;return mix([s<6?[1,.28,.07]:s<8?[1,.39,.14]:[1,.17,.025],l.big?b:min(1,1.4*b)])},
  (l,t)=>{if(l.star)return[1,.55,.05];const s=t%6,head=.21*s-.1,f=1-sm(5.25,6,s),a=turn(l.az-l.h*810),d=head-l.h;return mix([[1,.36,.07],.04],[[1,.005,.002],f*(.95*gs(a,42)*sm(-.03,.05,d)*(1-sm(.3,.6,d))+.4*gs(d,.06)*gs(a,45))])},
  (l,t)=>l.star?[.8,.69,.62]:mix([[1,.91,.88],.045+.85*gs(l.h-1.12+(t/7+l.col*337%1024/1024)%1.25,.07)]),
  (l,t)=>{const v=.38+.28*sin(.55*t),m=.5+.5*sin(.19*t);return[v,v*(.9+.04*m),v*(.83+.15*m)]},
  (l,t)=>mix([[1,.58,.28],.12+.7*(.5+.5*sin(t-l.h*3*Math.PI))**2]),
  (l,t)=>l.star?[.8,.54,.28]:mix([[1,.45,.15],.025+.85*beat([1.4,2.2,3.1][floor(l.k*99)%3]*t+80*l.k2,8)])];
const P=96,DOTS=[];
for(let w=0;w<6;w++)for(let i=0;i<14;i++){const n=w*14+i,big=i%4===1,h=.2+.72*(i+rnd(n+1)*.8)/14,az=w*60,a=(az+20)*Math.PI/180,out=(1.02-h)*(big?.95:.25+.7*rnd(n+50));DOTS.push({az,h,k:rnd(n+100),k2:rnd(n+200),big,hue:n%3,col:floor(az/24)+i%3*5,x:P/2+Math.cos(a)*out*46,y:P-6-h*80+sin(a)*out*5,r:big?2.7:1.5,dim:sin(a)<-.5?.5:1})}
DOTS.push({az:0,h:1.07,k:.1,k2:.3,star:1,hue:1,col:0,x:P/2,y:9,r:3.6,dim:1});
const PINE=new Path2D("M48 12L57 30H53L65 50H60L74 70H67L82 88H14L29 70H22L36 50H31L43 30H39Z");let pens=[];
function tiles(){S.fxn.forEach((n,i)=>{const b=el("button"),c=el("canvas"),s=el("span");c.width=c.height=P;s.textContent=n;b.append(c,s);b.onclick=()=>q("fx="+i);$("fx").append(b);pens.push(c.getContext("2d"))})}
function draw(c,f,t){
  c.globalCompositeOperation="source-over";c.clearRect(0,0,P,P);c.fillStyle="#12291c";c.fill(PINE);c.globalCompositeOperation="lighter";
  for(const l of DOTS){const v=f(l,t).map(x=>255*min(1,1.25*max(0,x))**.62*l.dim|0);if(v[0]+v[1]+v[2]<40)continue;c.fillStyle="rgb("+v+")";c.beginPath();c.arc(l.x,l.y,l.r,0,7);c.fill();c.globalAlpha=.16;c.beginPath();c.arc(l.x,l.y,l.r*2.3,0,7);c.fill();c.globalAlpha=1}}
let last=0;function frame(ms){requestAnimationFrame(frame);if(ms-last<70||!pens.length||!$("t0").classList.contains("show"))return;last=ms;const t=ms/1000+20;pens.forEach((c,i)=>draw(c,FX[i]||FX[floor(t/2.5)%FX.length],t))}requestAnimationFrame(frame);

// ---------- 시작
const tab=n=>{[...$("tabs").children].forEach((b,i)=>{b.classList.toggle("on",i===n);$("t"+i).classList.toggle("show",i===n)});if(n===3){$("wifi").hidden=false;if(!nets.length)scan()}};[...$("tabs").children].forEach((b,i)=>b.onclick=()=>tab(i));tab(0);
q().then(()=>{if(S&&abs(S.now-Date.now()/1000)>20)sync()});setInterval(q,3000)
</script>)HTML";
