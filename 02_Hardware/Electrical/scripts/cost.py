"""5세트를 만드는 데 드는 돈을 주문 파일에서 계산한다. 부품 가격과 재고는 JLCPCB 부품 검색에서 지금 값을 받아 온다.

QUOTE는 주문 파일을 JLCPCB에 실제로 올려서 받은 견적이다. 부품표의 가격으로 다시 셈한 값과 5% 넘게 다르면 견적을 다시 받으라고 알린다.
결과는 02_Hardware/Electrical/cost.json에 적고 문서의 표는 이 파일로 만든다. 재고가 빠듯하거나 싼 조립(Economic)에 못 쓰는 부품이 섞이면 멈춘다.
"""
import csv, json, pathlib, sys, urllib.request
import fplib
from kisch import PROJECT, netlist

SETS, KRW, VAT = 5, 1350, .10
# 달러. 견적 화면(Quote & Order)에 나온 줄 그대로
QUOTE = {"date": "2026-12-05", "Tree": dict(pcb=23.95, setup=51.50, stencil=16.54, parts_sum=56.74, feeder=6.20, smt=21.81, confirm=.45, more=.55, total=177.74, bake=7.94), "Base": dict(pcb=6.35, setup=8.24, stencil=1.55, parts_sum=35.08, feeder=30.90, smt=3.03, confirm=.45, more=.91, total=86.52, bake=0)}          # bake(LED 굽기)는 total에 안 들어가고 주문 심사 뒤에 따로 낸다
KIND = {"Tree": "Standard", "Base": "Economic"}          # 날개는 양면이라 Standard, 받침은 한 면이라 Economic
FEEDER = {"Standard": 1.55, "Economic": 3.09}
SHIP = dict(UPS=9.8, SF=20.5, FedEx=28.5, DHL=63.0)                    # 두 주문을 한 상자에 담은 2.9 kg의 견적(2.73 kg과 3.60 kg의 견적 사이). 표에는 UPS를 쓴다
API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2"
# 따로 살 것: (물건, 5세트에 사는 수, 원, 근거)
BUY = json.loads((pathlib.Path(__file__).with_name("shopping.json")).read_text(encoding="utf8"))


def part(c):
    r = urllib.request.Request(API, json.dumps(dict(keyword=c, currentPage=1, pageSize=20, searchSource="search", componentAttributeList=[])).encode(), {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    return next(q for q in json.load(urllib.request.urlopen(r, timeout=40))["data"]["componentPageInfo"]["list"] if q["componentCode"] == c)


def board(name):
    kind = KIND[name]; q0 = QUOTE[name]; fps = {v[1].split(":")[1]: v[1] for v in netlist(name)[1].values()}; parts = []; joints = 0; load = 0
    for r in csv.DictReader((PROJECT / f"02_Hardware/Electrical/{name}/fab/{name}_BOM.csv").open(encoding="utf8")):
        c = r["JLCPCB Part #"]; n = len(r["Designator"].split(",")) * SETS; q = part(c); price = [t["productPrice"] for t in sorted(q["componentPrices"], key=lambda t: t["startNumber"]) if n >= t["startNumber"]][-1]; free = kind == "Economic" and (q["componentLibraryType"] == "base" or q["preferredComponentFlag"])
        if q["stockCount"] < 3 * n: sys.exit(f"재고가 빠듯함: {c} {q['componentModelEn']} {q['stockCount']}개")
        if kind == "Economic" and q["componentProductType"] != 0: sys.exit(f"Economic 조립에 못 쓰는 부품: {c} {q['componentModelEn']}")
        k = sum(1 for p in fplib.load(fps[r["Footprint"]])[0] if p["copper"] and p["n"]) // (2 if r["Footprint"].startswith("Socket") else 1); joints += k * n; load += 0 if free else FEEDER[kind]          # 소켓은 핀마다 패드가 둘이지만 납땜은 하나
        parts.append(dict(c=c, name=r["Comment"].split("/")[0], mpn=q["componentModelEn"], n=n, price=price, sum=round(n * price, 2), stock=q["stockCount"], free=bool(free)))
    now = sum(p["sum"] for p in parts); d = dict(kind=kind, types=len(parts), paid=sum(not p["free"] for p in parts), joints=joints, parts=sorted(parts, key=lambda p: -p["sum"]), **q0)
    if abs(now / q0["parts_sum"] - 1) > .05 or abs(load - q0["feeder"]) > .1: print(f"!! {name}: 지금 가격으로 부품 {now:.2f}, 걸기 {load:.2f}달러인데 견적은 {q0['parts_sum']:.2f}, {q0['feeder']:.2f}. 견적을 다시 받아 QUOTE를 고칠 것")
    return d


if __name__ == "__main__":
    out = {n: board(n) for n in ("Tree", "Base")}; sub = sum(out[n]["total"] + out[n]["bake"] for n in out); usd = (sub + SHIP["UPS"]) * (1 + VAT)
    out.update(date=QUOTE["date"], sub=round(sub, 2), ship=SHIP, vat=round((sub + SHIP["UPS"]) * VAT, 2), usd=round(usd, 1), krw=KRW, boards_won=round(usd * KRW, -3), buy=BUY, buy_won=sum(b["won"] for b in BUY if not b.get("optional")), sets=SETS); out["won"] = out["boards_won"] + out["buy_won"]
    (PROJECT / "02_Hardware/Electrical/cost.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    for n in ("Tree", "Base"):
        d = out[n]; print(f"{n} ({d['kind']}): PCB {d['pcb']}, 세팅 {d['setup']}, 스텐실 {d['stencil']}, 부품 걸기 {d['feeder']} ({d['paid']}/{d['types']}종), 납땜 {d['joints']}곳 {d['smt']}, 부품 {d['parts_sum']} -> {d['total']} 달러")
        for p in d["parts"][:8]: print(f"   {p['c']:10s} {p['mpn'][:26]:27s} {p['n']:5d}개 x {p['price']:.4f} = {p['sum']:6.2f}  재고 {p['stock']}{'  걸기 무료' if p['free'] else ''}")
    print(f"소계 {sub:.0f}, 배송 {SHIP['UPS']:.1f}, 부가세 {out['vat']:.0f} -> {usd:.0f} 달러 = {out['boards_won']:,.0f}원, 따로 살 것 {out['buy_won']:,}원, 모두 {out['won']:,.0f}원, 한 세트 {out['won'] / SETS:,.0f}원")
