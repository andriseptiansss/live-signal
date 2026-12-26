#!/usr/bin/env python3
"""Sync dashboard trendline 4h -> trendline.json.
Sumber: baseline + state monitor trendline di hidden_files goal
btcusdt-daily-analysis. MENUNGGU = kandidat mendekati garis (incar
sentuhan ke-3/4), BERJALAN = setup rejection aktif, SELESAI = riwayat
HIT TP/SL dari trendline-history.json."""
import json, math, time, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HF = Path.home() / "workspace/goals/btcusdt-daily-analysis/hidden_files"
WIB = timezone(timedelta(hours=7))

def main():
    base = json.load(open(HF / "trendline-1h-baseline.json"))
    state = json.load(open(HF / "trendline-1h-state.json")) if (HF / "trendline-1h-state.json").exists() else {}
    hist = json.load(open(HF / "trendline-history.json")) if (HF / "trendline-history.json").exists() else []
    try:
        import sys; sys.path.insert(0, str(HF))
        from api_guard import binance_get
        prices = {t["symbol"]: float(t["price"]) for t in binance_get("/ticker/price")}
    except Exception:
        prices = {}  # cooldown/rate limit: pakai harga kandidat baseline
    now_ms = int(time.time() * 1000)
    menunggu, berjalan = [], []
    for cand in base["candidates"]:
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
                                 slope_pct_day=cand["slope_pct_day"], status="MENUNGGU"))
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
                             price=price, pnl_pct=round(pnl, 2), status="BERJALAN"))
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
    out = dict(updated=datetime.now(WIB).isoformat(timespec="seconds"),
               menunggu=menunggu, berjalan=berjalan, selesai=hist[-30:][::-1],
               backtest=bt, live=live)
    json.dump(out, open(HERE / "trendline.json", "w"))
    print(f"trendline.json: menunggu {len(menunggu)}, berjalan {len(berjalan)}, selesai {len(out['selesai'])}")

if __name__ == "__main__":
    main()
