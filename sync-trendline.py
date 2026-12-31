#!/usr/bin/env python3
"""Sync dashboard trendline 4h -> trendline.json + payload dashboard ruang.
SUMBER KEBENARAN MENUNGGU (Andri 26 Des 2026 23:50 WIB): MENUNGGU HANYA
kandidat baseline lolos filter lawan, tanpa setup aktif — daftar yang sama
di alert monitor, dashboard ruang, dan website. Kandidat watchlist gugur
lawan bukan MENUNGGU (hanya pantau breakout->pattern 15m, diringkas di
field pantau_breakout). BERJALAN = setup rejection aktif dari state,
SELESAI = riwayat HIT TP/SL. Payload syncdashboard ditulis ke
hidden_files/dashboard-trendline-payload.json supaya worker hook menyync
dashboard ruang dari sumber yang persis sama, bukan menyusun manual."""
import json, math, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HF = Path.home() / "workspace/goals/btcusdt-daily-analysis/hidden_files"
WIB = timezone(timedelta(hours=7))


CHART_BASE = "https://andriseptiansss.github.io/live-signal/charts/"
def chart_url(src_name, gen_symbol=None):
    """Salin gambar analisa ke charts/ website, return URL publiknya.
    Bila file belum ada dan gen_symbol diberi, generate chart trendline dulu."""
    src_name = Path(src_name).name
    src = Path.home() / "workspace/your_files" / src_name
    if not src.exists() and gen_symbol:
        try:
            subprocess.run([sys.executable, str(HF / "trendline_1h_chart.py"), gen_symbol],
                           timeout=120, capture_output=True)
        except Exception:
            pass
    if not src.exists():
        return None
    dst = HERE / "charts" / src_name
    dst.parent.mkdir(exist_ok=True)
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        shutil.copy2(src, dst)
    return CHART_BASE + src_name

LEV={}
try: LEV=json.load(open(HF/"leverage-max.json"))
except Exception: pass
LEV.setdefault("SUIUSDT",75); LEV.setdefault("JOEUSDT",10); LEV.setdefault("TNSRUSDT",10)
METHOD={"trendline_rejection":("trendline","Trendline Rejection"),
        "trendline_menunggu":("trendline","Trendline Rejection"),
        "tembus":("tembus","Trendline Tembus"),"qm":("qm","QM"),
        "golden_zone":("golden","Golden Zone Sniper"),
        "pattern":("pattern","Pattern 15m"),"pantau":("pantau","Pantau Breakout"),
        "smc":("smc","SMC m15")}
def enrich(r, prices, source, category):
    r=dict(r); r["category"]=category; r["data_source"]=source
    r["method"]={"trendline_rejection":"Triple Touch Sniper — trendline 4h sentuhan ke-3 rejection","trendline_menunggu":"Triple Touch Sniper — kandidat trendline 4h menunggu sentuhan ke-3","tembus":"Tembus trendline 4h terkonfirmasi close, entry OB 1h","qm":"QM Quasimodo mayor, entry bahu kanan SL bahu kiri","golden_zone":"Golden Zone Sniper — fib 0,618-0,786 searah impulsive","pattern":"Pattern 15m breakout trendline 4h","xau_smc":"SMC XAU m15 OB/FVG"}.get(category,category)
    kind,method=METHOD.get(category,(category,category))
    r.setdefault("kind",kind); r.setdefault("method",method)
    price=prices.get(r.get("symbol")) or r.get("price")
    if price: r["price"]=price
    bull=r.get("direction") in ("bullish","long","Long") or r.get("side")=="Long"
    if price and r.get("entry"):
        pnl=(price-r["entry"])/r["entry"]*100
        if not bull: pnl=-pnl
        r["pnl_pct"]=round(pnl,4)
        lev=r.get("max_leverage") or LEV.get(r.get("symbol"))
        r["max_leverage"]=lev
        r["roi_pct"]=round(pnl*lev,2) if lev else None
    r.setdefault("roi_pct",None)
    return r

def tembus_setups(state, prices, source):
    out=[]
    for sym,st in state.items():
        x=st.get("setup_tembus")
        if not x: continue
        # direction state = arah trendline; trade searah tembus = lawan
        trade="bearish" if x["direction"]=="bullish" else "bullish"
        price=prices.get(sym)
        status="BERJALAN" if x.get("berjalan") else "MENUNGGU"
        out.append(enrich(dict(symbol=sym,direction=trade,setup=("Buy" if trade=="bullish" else "Sell")+" — tembus trendline 4h terkonfirmasi, entry OB 1h",entry=x["entry"],sl=x["sl"],tp=x["tp"],tp_max=x["tp"],zone_lo=x.get("ob_lo"),zone_hi=x.get("ob_hi"),line=x.get("line"),status=status,posted=x.get("posted"),                          chart_url=chart_url(f"{sym.lower()}-4h-trendline-creator.png") or chart_url(f"{sym.lower()}-4h-trendline-log.png",sym)),prices,source,"tembus"))
    for sym,st in state.items():
        c=st.get("calon_tembus")
        if not c or st.get("setup_tembus"): continue
        trade="bearish" if c["direction"]=="bullish" else "bullish"
        out.append(enrich(dict(symbol=sym,direction=trade,setup=("Buy" if trade=="bullish" else "Sell")+" — calon tembus trendline 4h, menunggu close candle 4h",entry=None,sl=None,tp=c.get("tp_max"),tp_max=c.get("tp_max"),line=c.get("line"),status="CALON TEMBUS",posted=None,chart_url=chart_url(f"{sym.lower()}-4h-trendline-creator.png") or chart_url(f"{sym.lower()}-4h-trendline-log.png",sym)),prices,source,"tembus"))
    hp=HF/"tembus-history.json"
    if hp.exists():
        try:
            for r in json.load(open(hp))[-50:]: out.append(enrich(r,prices,source,"tembus"))
        except Exception: pass
    rank={"BERJALAN":0,"MENUNGGU":1,"CALON TEMBUS":2}
    return sorted(out,key=lambda r:rank.get(r.get("status"),3))

def pattern_setups(prices, source):
    fp=HF/"pattern-setup-state.json"; out=[]
    if not fp.exists(): return out
    for r in json.load(open(fp)).get("setups",{}).values():
        trade="bullish" if r.get("side")=="Long" else "bearish"
        out.append(enrich(dict(symbol=r["symbol"],tf=r.get("tf","15m"),direction=trade,setup=f"{r.get('side')} — pattern {r.get('type','')} {r.get('kind','')} TF {r.get('tf','15m')}",entry=r.get("entry"),sl=r.get("sl"),tp=r.get("tp"),status=r.get("status"),created=r.get("breakout_candle"),posted=r.get("posted"),chart_url=chart_url(f"{r['symbol'].lower()}-15m-setup-log.png") or chart_url(f"{r['symbol'].lower()}-15m-pattern.png") or chart_url(f"{r['symbol'].lower()}-15m-short-linear.png"),hit_time=r.get("last_checked")),prices,source,"pattern"))
    return sorted(out,key=lambda x:x["symbol"])

def smc_history(source):
    sp=HERE/"signals.json"; out=[]
    if not sp.exists(): return out
    try: rows=json.load(open(sp)).get("signals",[])
    except Exception: return out
    for r in rows:
        bull=r.get("direction")=="LONG"; tp=(r.get("tp_zone") or [None])[0]
        exit_=tp if r.get("status")=="HIT TP" else r.get("sl")
        pnl=None
        if exit_ and r.get("entry"):
            pnl=(exit_-r["entry"])/r["entry"]*100
            if not bull: pnl=-pnl
        out.append(enrich(dict(symbol=(r.get("pair") or "").replace(".P",""),tf="15m",
            direction="bullish" if bull else "bearish",
            setup=f"{'Buy' if bull else 'Sell'} — SMC m15 #{r.get('id')} {r.get('name','')}",
            entry=r.get("entry"),sl=r.get("sl"),tp=tp,pnl_pct=round(pnl,2) if pnl is not None else None,
            risk_pct=r.get("risk_pct"),status=r.get("status"),
            status_note=r.get("note") or None,created=r.get("created"),
            chart_url=None),{},source,"smc"))
    return out

def qm_setups(prices):
    """Setup QM untuk dashboard: setup terposting/terpantau (qm-setups.json)
    + kandidat scan QM 1h/15m terakhir yang belum ada di daftar itu."""
    out, seen = [], set()
    sp = HF / "qm-setups.json"
    rows = json.load(open(sp)) if sp.exists() else []
    known = {(r["symbol"], r.get("tf")) for r in rows}
    for tf in ("1h", "15m"):
        fp = HF / f"qm-{tf}-scan.json"
        if fp.exists():
            for c in json.load(open(fp)).get("candidates", []):
                if (c["symbol"], tf) in known:
                    continue  # sudah tercatat di qm-setups.json, jangan dobel
                c = dict(c); c.setdefault("tf", tf)
                # aturan agresif: entry bahu kanan, SL bahu kiri
                if c.get("entry_aggressive"):
                    c["entry"] = c["entry_aggressive"]
                if c.get("sl_aggressive"):
                    c["sl"] = c["sl_aggressive"]
                if c.get("zone"):
                    c.setdefault("zone_lo", c["zone"][0])
                    c.setdefault("zone_hi", c["zone"][1])
                c.setdefault("tp", c.get("tp1"))
                if c.get("chart"):
                    c["chart"] = Path(c["chart"]).name
                c.setdefault("chart", f"{c['symbol'].lower()}-{tf}-qm-scan.png")
                c.setdefault("status", "REJECTION" if c.get("rejection") else "MENUNGGU")
                rows.append(c)
    for r in rows:
        key = (r["symbol"], r.get("tf"), r.get("entry"))
        if key in seen:
            continue
        seen.add(key)
        price = prices.get(r["symbol"]) or r.get("price")
        bull = r.get("direction") == "bullish"
        pnl = None
        if price and r.get("entry"):
            pnl = (price - r["entry"]) / r["entry"] * 100
            if not bull: pnl = -pnl
        out.append(dict(symbol=r["symbol"], tf=r.get("tf"), direction=r.get("direction"),
                        setup=r.get("setup") or (("Buy" if bull else "Sell") +
                            f" — QM {r.get('direction','').title()} mayor TF {r.get('tf')}"),
                        zone_lo=r.get("zone_lo"), zone_hi=r.get("zone_hi"),
                        entry=r.get("entry"), sl=r.get("sl"), tp=r.get("tp"), tp2=r.get("tp2"),
                        price=price, pnl_pct=round(pnl, 2) if pnl is not None else None,
                        status=r.get("status", "MENUNGGU"), posted=r.get("posted"),
                        chart_url=chart_url(r["chart"]) if r.get("chart") else None))
    return out

def golden_zone_sniper(prices):
    """Setup Golden Zone Sniper (nama publik; internal tap2 agresif) untuk
    tab tersendiri dashboard, tidak dicampur statistik trendline/QM."""
    sp = HF / "tap2-agresif-live.json"
    if not sp.exists():
        return []
    data = json.load(open(sp))
    out = []
    for r in data.get("setups", []):
        price = prices.get(r["symbol"]) or r.get("price_born")
        bull = r.get("direction") == "bullish"
        pnl = None
        if price and r.get("entry"):
            pnl = (price - r["entry"]) / r["entry"] * 100
            if not bull: pnl = -pnl
        chart = Path(r["chart"]).name if r.get("chart") else None
        out.append(dict(symbol=r["symbol"], direction=r.get("direction"),
                        setup=("Buy" if bull else "Sell") + " — Golden Zone Sniper TF 4h",
                        entry=r.get("entry"), sl=r.get("sl"),
                        tp1=r.get("tp1", r.get("tp")), tp_max=r.get("tp_max"),
                        rr_max=r.get("rr_max"), risk_pct=r.get("risk_pct"),
                        price=price, pnl_pct=round(pnl, 2) if pnl is not None else None,
                        status=r.get("status", "MENUNGGU"), posted=r.get("posted"), hit_time=r.get("last_candle_t") or r.get("hit_t"), created_time=r.get("born_t"),
                        chart_url=chart_url(chart) if chart else None))
    return out


def main():
    base = json.load(open(HF / "trendline-1h-baseline.json"))
    state = json.load(open(HF / "trendline-1h-state.json")) if (HF / "trendline-1h-state.json").exists() else {}
    hist = json.load(open(HF / "trendline-history.json")) if (HF / "trendline-history.json").exists() else []
    try:
        import sys; sys.path.insert(0, str(HF))
        from market_data import get as binance_get, source_label
        prices = {t["symbol"]: float(t["price"]) for t in binance_get("/ticker/price")}
        data_source = source_label()  # Binance utama, fallback OKX saat cooldown
    except Exception:
        prices = {}  # kedua sumber gagal: pakai harga kandidat baseline
        data_source = "cache baseline (Binance+OKX gagal)"
    now_ms = int(time.time() * 1000)
    menunggu, berjalan = [], []
    for cand in base["candidates"]:
        if not cand.get("lolos_lawan"):
            continue  # gugur lawan = watchlist breakout, bukan MENUNGGU
        sym = cand["symbol"]
        price = prices.get(sym) or cand.get("price")
        if not price:
            continue
        a = cand.get("line_anchors") or cand["anchors"]
        (t0, y0), (t1, y1) = (a[0]["t"], a[0]["price"]), (a[-1]["t"], a[-1]["price"])
        lv = y0 + (y1 - y0) * (now_ms - t0) / (t1 - t0)  # linear seperti Binance
        bull = cand["direction"] == "bullish"
        dist = (price - lv) / lv * 100 if bull else (lv - price) / lv * 100
        st = state.get(sym, {})
        if st.get("setup_aktif"):
            continue  # setup BERJALAN tidak tampil sebagai MENUNGGU (SNX/SOL/ALICE dobel)
        else:
            menunggu.append(dict(symbol=sym, direction=cand["direction"],
                                 setup=("Buy" if bull else "Sell") +
                                       f" — incar sentuhan ke-{cand['touches']+1} rejection candle 4h",
                                 entry=round(lv, 8), sl=None, tp=None,
                                 price=price, line=round(lv, 8),
                                 dist_pct=round(dist, 2), touches=cand["touches"],
                                 slope_pct_day=cand["slope_pct_day"], status="MENUNGGU",
                                 chart_url=chart_url(f"{sym.lower()}-4h-trendline-log.png", sym)))
    # BERJALAN dari state setup_aktif, walau pair keluar baseline (kasus SPELL)
    cand_price = {c["symbol"]: c.get("price") for c in base["candidates"]}
    for sym, st in state.items():
        aktif = st.get("setup_aktif")
        if not aktif:
            continue
        price = prices.get(sym) or cand_price.get(sym) or aktif["entry"]
        pnl = (price - aktif["entry"]) / aktif["entry"] * 100
        if aktif["direction"] == "bearish":
            pnl = -pnl
        berjalan.append(dict(symbol=sym, direction=aktif["direction"],
                             setup=("Buy" if aktif["direction"] == "bullish" else "Sell") +
                                   " — sentuhan ke-3 rejection candle 4h",
                             entry=aktif["entry"], sl=aktif["sl"], tp=aktif["tp"],
                             margin=7, max_leverage=aktif.get("max_leverage"),
                             price=price, pnl_pct=round(pnl, 2), status="BERJALAN",
                             chart_url=chart_url(f"{sym.lower()}-4h-trendline-log.png", sym)))
    menunggu.sort(key=lambda r: r["dist_pct"])
    bt = {}
    btp = HF / "trendline-sentuhan-backtest.json"
    if btp.exists():
        bt = json.load(open(btp)).get("backtest_sentuhan3_sebulan", {})
    # progres live dari riwayat selesai
    tp_n = sum(1 for r in hist if r.get("status") == "HIT TP")
    sl_n = sum(1 for r in hist if r.get("status") == "HIT SL")
    live = dict(setup=len(hist), hit_tp=tp_n, hit_sl=sl_n,
                winrate_pct=round(tp_n/(tp_n+sl_n)*100, 2) if tp_n+sl_n else None,
                profit_r=tp_n-sl_n)
    # Watchlist gugur lawan: ringkasan saja, BUKAN MENUNGGU.
    pantau = []
    wp = HF / "trendline-breakout-watchlist.json"
    if wp.exists():
        for cand in json.load(open(wp)).get("candidates", []):
            if state.get(cand["symbol"], {}).get("setup_aktif"):
                continue
            pantau.append(enrich(dict(symbol=cand["symbol"], direction=cand["direction"],
                               setup="Pantau breakout — gugur filter trendline lawan",
                               dist_pct=cand.get("dist_pct"), line=cand.get("line_now"),
                               lawan_touches=cand.get("lawan_touches"),
                               status="PANTAU BREAKOUT",
                               chart_url=chart_url(f"{cand['symbol'].lower()}-4h-trendline-log.png")),prices,data_source,"pantau"))
        pantau.sort(key=lambda r: abs(r["dist_pct"] or 99))
    now = datetime.now(WIB)
    out = dict(updated=now.isoformat(timespec="seconds"), data_source=data_source,
               menunggu=menunggu, berjalan=berjalan, selesai=hist[-30:][::-1],
               pantau_breakout=pantau, tembus=tembus_setups(state,prices,data_source), pattern=pattern_setups(prices,data_source), smc=smc_history(data_source), qm=[enrich(r,prices,data_source,"qm") for r in qm_setups(prices)], golden_zone_sniper=[enrich(r,prices,data_source,"golden_zone") for r in golden_zone_sniper(prices)], backtest=bt, live=live)
    out["tap2_agresif"]=out["golden_zone_sniper"]
    menunggu=[enrich(r,prices,data_source,"trendline_menunggu") for r in menunggu]
    berjalan=[enrich(r,prices,data_source,"trendline_rejection") for r in berjalan]
    out["menunggu"]=menunggu; out["berjalan"]=berjalan
    out["selesai"]=[enrich(dict(r, chart_url=r.get("chart_url") or chart_url(f"{r['symbol'].lower()}-4h-trendline-log.png")),prices,data_source,"trendline_rejection") for r in out["selesai"]]
    out["all_setups"]=berjalan+menunggu+out["tembus"]+out["qm"]+out["golden_zone_sniper"]+out["pattern"]
    out["updated_epoch_ms"]=now_ms
    selesai=[enrich(dict(r,chart_url=chart_url(f"{r['symbol'].lower()}-4h-trendline-log.png",r['symbol']),hit_time=r.get("t")),prices,data_source,"trendline_rejection") for r in out["selesai"]]
    out["selesai"]=selesai
    hist=list(selesai)
    for r in out["all_setups"]:
        if any(k in str(r.get("status","")).upper() for k in ("HIT","TP2","TIDAK_VALID","INVALID","BATAL","EXPIRED")): hist.append(r)
    try:
        sig=json.load(open(HERE/"signals.json")).get("signals",[])
        for r in sig:
            if r.get("pair")=="XAUUSDT.P" and "HIT" in str(r.get("status","")):
                hist.append(enrich(dict(symbol="XAUUSDT",direction="bullish" if r.get("direction")=="LONG" else "bearish",setup=r.get("name"),entry=r.get("entry"),sl=r.get("sl"),tp=(r.get("tp_zone") or [None])[0],tp_zone=r.get("tp_zone"),status=r.get("status"),created_time=r.get("created"),hit_time=r.get("hit_time"),chart_url=None),prices,data_source,"xau_smc"))
    except Exception: pass
    out["history"]=hist; out["history_hit"]=hist
    json.dump(out, open(HERE / "trendline.json", "w"))
    # Payload dashboard ruang dari sumber yang sama persis.
    live_dash = dict(daftar=berjalan, all_setups=out["all_setups"], setup=len(berjalan) + len(hist),
                     hit_tp=tp_n, hit_sl=sl_n, profit_r=tp_n - sl_n,
                     winrate_pct=live["winrate_pct"], modal_awal=100,
                     margin_per_entry=7, mode="cross", leverage="maksimum",
                     mulai="2026-12-26")
    payload = dict(updated=now.strftime("%Y-%m-%d %H:%M WIB"), updated_epoch_ms=now_ms, data_source=data_source,
                   menunggu=menunggu, berjalan=berjalan, tembus=out["tembus"], pattern=out["pattern"], smc=out["smc"], pantau_breakout=pantau, all_setups=out["all_setups"],
                   selesai=out["selesai"], history=out["history"], history_hit=out["history"], qm=out["qm"], golden_zone_sniper=out["golden_zone_sniper"], tap2_agresif=out["tap2_agresif"], backtest=bt, live=live_dash)
    json.dump(payload, open(HF / "dashboard-trendline-payload.json", "w"))
    print(f"trendline.json [{data_source}]: menunggu {len(menunggu)} {[r['symbol'] for r in menunggu]}, "
          f"berjalan {len(berjalan)}, pantau_breakout {len(pantau)}, selesai {len(out['selesai'])}")

if __name__ == "__main__":
    main()
