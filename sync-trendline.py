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
import json, math, re, shutil, subprocess, sys, time, urllib.request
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
# Max leverage WAJIB semua sinyal semua metode/status (Andri 1 Jan 2027):
# sumber bracket resmi Binance via api_guard (leverage_max_refresh.py,
# cache 24 jam). Bila file basi >24 jam / kosong, refresh sekali di sini;
# gagal refresh -> pakai file lama apa adanya, jangan karang angka.
try:
    _lev_p=HF/"leverage-max.json"
    if not LEV or time.time()-_lev_p.stat().st_mtime>86400:
        sys.path.insert(0,str(HF))
        from leverage_max_refresh import refresh as _lev_refresh
        LEV,_=_lev_refresh()
except Exception:
    pass
ROI100_STATE={}
try: ROI100_STATE=json.load(open(HF/"roi100-state.json"))
except Exception: pass
METHOD={"trendline_rejection":("trendline","Trendline Rejection"),
        "trendline_menunggu":("trendline","Trendline Rejection"),
        "tembus":("tembus","Trendline Tembus"),"qm":("qm","QM"),
        "golden_zone":("golden","Golden Zone Sniper"),
        "pattern":("pattern","Pattern 15m"),"pantau":("pantau","Pantau Breakout"),
        "smc":("smc","SMC m15"),"xau_smc":("smc","SMC m15")}
METHOD_DETAIL={"trendline_rejection":"Triple Touch Sniper — trendline 4h sentuhan ke-3 rejection","trendline_menunggu":"Triple Touch Sniper — kandidat trendline 4h menunggu sentuhan ke-3","tembus":"Tembus trendline 4h terkonfirmasi close, entry OB 1h","qm":"QM Quasimodo mayor, entry bahu kanan SL bahu kiri","golden_zone":"Golden Zone Sniper — fib 0,618-0,786 searah impulsive","pattern":"Pattern 15m breakout trendline 4h","smc":"SMC m15 OB/FVG","xau_smc":"SMC XAU m15 OB/FVG","pantau":"Pantau breakout trendline 4h"}
POSTED={}
try: POSTED=json.load(open(HF/"posted-registry.json"))
except Exception: pass
def canon_status(raw):
    u=str(raw or "").upper()
    if u.startswith("BERJALAN"): return "BERJALAN"
    if u.startswith("MENUNGGU_AREA") or u.startswith("MENUNGGU AREA"): return "MENUNGGU_AREA"
    if u.startswith("MENUNGGU"): return "MENUNGGU"
    if u.startswith("CALON"): return "CALON_TEMBUS"
    if "TP2" in u and "TERCAPAI" in u: return "TP2_TERCAPAI"
    if "TP1" in u and "TERCAPAI" in u: return "TP1_TERCAPAI"
    if u.startswith("HIT_TP") or u.startswith("HIT TP"): return "HIT_TP"
    if u.startswith("HIT_SL") or u.startswith("HIT SL"): return "HIT_SL"
    if u.startswith("EXIT"): return "EXIT_DINI"
    if "TIDAK_VALID" in u or "TIDAK VALID" in u: return "TIDAK_VALID"
    if "INVALID" in u: return "INVALID"
    if u.startswith("BATAL"): return "BATAL"
    if "EXPIRED" in u: return "EXPIRED"
    if u.startswith("PANTAU"): return "PANTAU_BREAKOUT"
    return u.replace(" ","_") or "UNKNOWN"
FINAL={"HIT_TP","HIT_SL","TP1_TERCAPAI","TP2_TERCAPAI","EXIT_DINI"}
_MONTHS={"jan":1,"feb":2,"mar":3,"apr":4,"mei":5,"may":5,"jun":6,"jul":7,
         "agu":8,"aug":8,"sep":9,"okt":10,"oct":10,"nov":11,"des":12,"dec":12}
_MONTH_LABEL=["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"]
def parse_time_ms(value):
    """Normalisasi waktu sumber (epoch, ISO, teks Indonesia) ke epoch ms.
    Return None bila tidak ada tanggal yang bisa dibuktikan dari sumber."""
    if value is None or value=="": return None
    if isinstance(value,(int,float)):
        v=float(value)
        if v>1e12: return int(v)
        if v>1e9: return int(v*1000)
        return None
    s=str(value).strip()
    if re.fullmatch(r"\d{10,13}",s): return parse_time_ms(int(s))
    try:
        dt=datetime.fromisoformat(s.replace("Z","+00:00"))
        if dt.tzinfo is None: dt=dt.replace(tzinfo=WIB)
        return int(dt.timestamp()*1000)
    except Exception: pass
    hits=re.findall(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|Mei|May|Jun|Jul|Agu|Aug|Sep|Okt|Oct|Nov|Des|Dec)[a-z]*\s*,?\s*(\d{4})?(?:,?\s*(\d{1,2}):(\d{2}))?",s,re.I)
    if not hits: return None
    day,mon,year,hh,mm=hits[-1]
    now=datetime.now(WIB)
    year=int(year) if year else now.year
    try: dt=datetime(year,_MONTHS[mon.lower()[:3]],int(day),int(hh or 0),int(mm or 0),tzinfo=WIB)
    except Exception: return None
    # Teks tanpa tahun (mis. pattern "29 Dec 22:00") yang terbaca di masa
    # depan sesudah pergantian tahun berarti tahun sebelumnya.
    if not hits[-1][2] and dt>now+timedelta(days=1):
        dt=dt.replace(year=year-1)
    return int(dt.timestamp()*1000)
def time_label(ms):
    if not ms: return None
    dt=datetime.fromtimestamp(ms/1000,WIB)
    return f"{dt.day} {_MONTH_LABEL[dt.month-1]} {dt.year} {dt:%H:%M} WIB"
def money_label(v):
    if v is None: return None
    return f"{'+' if v>=0 else '-' }${abs(v):.2f}".replace(".",",")
def enrich(r, prices, source, category):
    r=dict(r); r["category"]=category; r["data_source"]=source
    kind,method=METHOD.get(category,(category,category))
    r["kind"]=kind; r["method"]=method; r["method_detail"]=METHOD_DETAIL.get(category,method)
    r["status_raw"]=r.get("status"); st=canon_status(r.get("status")); r["status_canonical"]=st
    r["status"]={"HIT_TP":"HIT TP","HIT_SL":"HIT SL","TP1_TERCAPAI":"TP1 TERCAPAI","TP2_TERCAPAI":"TP2 TERCAPAI","MENUNGGU_AREA":"MENUNGGU AREA","CALON_TEMBUS":"CALON TEMBUS","TIDAK_VALID":"TIDAK VALID","EXIT_DINI":"EXIT DINI","PANTAU_BREAKOUT":"PANTAU BREAKOUT"}.get(st,st)
    # Waktu ternormalisasi untuk urutan History terbaru. hit_time hanya dari
    # field hit/last_checked atau tanggal eksplisit di status final; jangan
    # memakai last_candle_t sebagai waktu hit karena itu bukan buktinya.
    created_ms=parse_time_ms(r.get("created_time") or r.get("created") or r.get("born_t"))
    hit_ms=parse_time_ms(r.get("hit_time") or r.get("hit_t") or r.get("last_checked"))
    if hit_ms is None and st in FINAL:
        hit_ms=parse_time_ms(r.get("status_raw")) or parse_time_ms(r.get("setup"))
    r["created_time_ms"]=created_ms; r["created_time_label"]=time_label(created_ms)
    r["hit_time_ms"]=hit_ms; r["hit_time"]=hit_ms
    r["hit_time_label"]=time_label(hit_ms) or ("waktu hit belum tercatat" if st in FINAL else None)
    r["history_sort_ms"]=hit_ms or created_ms or 0
    r["history_time_basis"]="hit_time" if hit_ms else ("created_time" if created_ms else "belum_tercatat")
    if not r.get("posted"):
        r["posted"]=POSTED.get(f"{r.get('symbol')}|{kind}") or POSTED.get(str(r.get("symbol")))
    bull=r.get("direction") in ("bullish","long","Long") or r.get("side")=="Long"
    entry=r.get("entry")
    # Filter tren 4h dilepas 2 Jan 2027 20:10 WIB: tren hanya info kualitas,
    # bukan gerbang MENUNGGU/BERJALAN/posting.
    r["trend_filter_pass"]=True
    _tl=str(r.get("trend_filter_label") or "")
    if _tl.startswith("GUGUR"):
        r["trend_filter_label"]="Tren 4h info saja (filter dilepas) — "+_tl
    elif _tl.startswith("Lolos filter tren 4h"):
        r["trend_filter_label"]=_tl.replace("Lolos filter tren 4h","Tren 4h info saja (filter dilepas)",1)
    # bracket resmi Binance terkini mengalahkan nilai lama di state setup
    # (mis. JOE 10x lama -> 25x, USTC 10x lama -> 50x per 1 Jan 2027)
    lev=LEV.get(r.get("symbol")) or r.get("max_leverage"); r["max_leverage"]=lev
    r["max_leverage_label"]=f"{lev}x" if lev else None
    r["leverage_source"]="Binance bracket resmi" if LEV.get(r.get("symbol")) else None
    # margin sizing aturan rugi maks $7: margin=min(7, 7/(risk%*lev))
    margin=7.0
    if entry and r.get("sl") and lev:
        risk=abs(entry-r["sl"])/entry
        if risk>0: margin=min(7.0, 7.0/(risk*lev))
    r["margin_usd"]=round(margin,4); r["margin"]=r["margin_usd"]; r["max_loss_usd"]=7.0
    # ROI100 semua metode: bukti max ROI dari state/setup; setup lama tanpa
    # bukti tidak diubah. BERJALAN diperbarui dari harga live tiap sync.
    _rk=f"{kind}|{r.get('symbol')}|{entry}"
    _saved=ROI100_STATE.get(_rk,{})
    for _f in ("max_roi_pct","max_roi","roi100_locked","roi100","roi100_locked_price","roi100_locked_t"):
        if r.get(_f) is None and _saved.get(_f) is not None: r[_f]=_saved[_f]
    price0=prices.get(r.get("symbol")) or r.get("price")
    _was_armed=bool(r.get("roi100_locked") or r.get("roi100") or (r.get("max_roi_pct") or r.get("max_roi") or 0)>=100
                    or r.get("hit_tp1") or r.get("tp1_locked") or "BERJALAN_TP1" in str(r.get("status_raw") or "").upper()
                    or "TP1 TERCAPAI" in str(r.get("status_raw") or "").upper())
    if st=="BERJALAN" and price0 and entry and lev:
        _pnl=(price0-entry)/entry*100; _pnl=_pnl if bull else -_pnl; _roi=_pnl*lev
        r["max_roi_pct"]=round(max(r.get("max_roi_pct") or r.get("max_roi") or 0,_roi),2); r["max_roi"]=r["max_roi_pct"]
        if _roi>=100 and not r.get("roi100_locked"):
            r["roi100_locked"]=True; r["roi100_locked_price"]=price0
        ROI100_STATE[_rk]={k:r.get(k) for k in ("max_roi_pct","max_roi","roi100_locked","roi100_locked_price","roi100_locked_t")}
    r["roi100_locked"]=bool(r.get("roi100_locked") or r.get("roi100") or (r.get("max_roi_pct") or r.get("max_roi") or 0)>=100)
    r["roi100"]=r["roi100_locked"]
    # Kuncian ROI100 = lantai profit, BUKAN penutup setup: setup tetap
    # BERJALAN; HIT TP asli dihitung sampai TP asli (bisa >ROI100);
    # kuncian hanya dipakai bila akhirnya HIT SL / exit dini di bawah 100%.
    # Kuncian bertingkat: ROI100 = lantai 100%; TP1 tercapai -> kuncian
    # naik ke profit TP1, setup lanjut TP MAX/TP2; balik SL = HIT TP
    # profit terkunci (max ROI100 vs ROI TP1); TP MAX = profit penuh.
    _raw_up=str(r.get("status_raw") or "").upper()
    r["hit_tp1"]=bool(r.get("hit_tp1") or r.get("tp1_locked")
                      or "BERJALAN_TP1" in _raw_up or "TP1 TERCAPAI" in _raw_up
                      or st in ("TP1_TERCAPAI","TP2_TERCAPAI")
                      or (st=="HIT_TP" and "TP_MAX" in _raw_up))
    r["tp1_locked"]=r["hit_tp1"]
    _tp1=r.get("tp1") or r.get("tp")
    _lock_vals=[]
    if r["roi100_locked"]: _lock_vals.append(100.0)
    if r["hit_tp1"] and entry and _tp1 and lev:
        _p=(_tp1-entry)/entry*100; _lock_vals.append(round((_p if bull else -_p)*lev,2))
    r["locked_roi_pct"]=max(_lock_vals) if _lock_vals else None
    r["locked_basis"]=(None if not _lock_vals else
                       "tp1" if r["locked_roi_pct"]>100 or (r["hit_tp1"] and not r["roi100_locked"]) else "roi100")
    r["roi100_label"]=(f"Profit terkunci ROI {r['locked_roi_pct']:.2f}% — lantai SL+, berbalik menyentuh lantai = selesai HIT TP; lanjut TP1/TP MAX bila naik".replace(".",",")
                       if r["locked_roi_pct"] is not None else None)
    r["roi100_profit"]=False
    r["floor_exit"]=False
    # Lantai kuncian ROI100/TP1 (2 Jan 2027 20:10 WIB): kuncian yang sudah
    # terpasang sebelumnya lalu harga live berbalik menyentuh lantai sebelum
    # TP MAX = selesai HIT TP di lantai itu (bukan menunggu SL).
    _tp_max=r.get("tp_max") or r.get("tp2")
    _tp_max_hit=bool(_tp_max and price0 and ((price0>=_tp_max) if bull else (price0<=_tp_max)))
    if st=="BERJALAN" and _was_armed and r["locked_roi_pct"] is not None and price0 and entry and lev and not _tp_max_hit:
        _floor=entry*(1+r["locked_roi_pct"]/100.0/lev) if bull else entry*(1-r["locked_roi_pct"]/100.0/lev)
        r["locked_floor_price"]=_floor
        if (price0<=_floor) if bull else (price0>=_floor):
            st="HIT_TP"; r["status_canonical"]=st; r["status"]="HIT TP"
            r["roi100_profit"]=True; r["floor_exit"]=True
            if not r.get("hit_time_ms"):
                import time as _t; r["hit_time_ms"]=int(_t.time()*1000); r["hit_time"]=r["hit_time_ms"]
                r["hit_time_label"]=time_label(r["hit_time_ms"]); r["history_sort_ms"]=r["hit_time_ms"]
    if st=="HIT_SL" and r["locked_roi_pct"] is not None:
        st="HIT_TP"; r["status_canonical"]=st; r["status"]="HIT TP"; r["roi100_profit"]=True
    elif st=="EXIT_DINI" and r["locked_roi_pct"] is not None:
        _ex=r.get("exit_price") or r.get("exit")
        _ex_roi=None
        if _ex and entry and lev:
            _p=(_ex-entry)/entry*100; _ex_roi=(_p if bull else -_p)*lev
        if _ex_roi is None or _ex_roi<r["locked_roi_pct"]:
            st="HIT_TP"; r["status_canonical"]=st; r["status"]="HIT TP"; r["roi100_profit"]=True
    exit_price=None; basis=None
    if r.get("roi100_profit"): exit_price=None; basis="roi100"
    elif st=="HIT_TP" and "TP_MAX" in str(r.get("status_raw") or "").upper():
        exit_price=r.get("tp_max") or r.get("tp") or r.get("tp1"); basis="tp_max"
    elif st=="HIT_TP": exit_price=r.get("tp") or r.get("tp1"); basis="tp"
    elif st=="HIT_SL": exit_price=r.get("sl"); basis="sl"
    elif st=="TP1_TERCAPAI": exit_price=r.get("tp1") or r.get("tp"); basis="tp1"
    elif st=="TP2_TERCAPAI": exit_price=r.get("tp2") or r.get("tp"); basis="tp2"
    elif st=="EXIT_DINI": exit_price=r.get("exit_price") or r.get("exit"); basis="exit"
    price=prices.get(r.get("symbol")) or r.get("price")
    if price: r["price"]=price
    # Jarak harga live ke area entry untuk setup MENUNGGU semua metode.
    # Bertanda dari sisi harga: + = harga harus naik ke target terdekat,
    # - = harga harus turun ke target terdekat, 0 = sudah di dalam area.
    # Zona hanya dipakai bila entry memang di dalam zona (Golden Zone/OB);
    # bila zona adalah struktur lain (mis. bahu kiri QM), targetnya entry.
    area=r.get("area") or r.get("entry_zone") or r.get("zone")
    zlo=r.get("zone_lo"); zhi=r.get("zone_hi")
    if (zlo is None or zhi is None) and isinstance(area,(list,tuple)) and len(area)>=2:
        zlo,zhi=area[0],area[1]
    if zlo is not None and zhi is not None:
        zlo,zhi=min(zlo,zhi),max(zlo,zhi); r["zone_lo"],r["zone_hi"]=zlo,zhi
    r["entry_distance_pct"]=None; r["entry_distance_abs_pct"]=None
    r["entry_distance_target"]=None; r["entry_distance_basis"]=None
    r["entry_distance_label"]=None; r["entry_distance_side"]=None
    if st in ("MENUNGGU","MENUNGGU_AREA","CALON_TEMBUS") and price:
        target=None; basis=None
        if zlo is not None and zhi is not None and (entry is None or zlo<=entry<=zhi):
            basis="zone"
            target=zlo if price<zlo else (zhi if price>zhi else price)
        elif entry:
            target=entry; basis="entry"
        elif r.get("line"):
            target=r["line"]; basis="line"
        if target:
            dist=(target-price)/price*100
            r["entry_distance_pct"]=round(dist,4)
            r["entry_distance_abs_pct"]=round(abs(dist),4)
            r["entry_distance_target"]=target; r["entry_distance_basis"]=basis
            if basis=="zone" and zlo<=price<=zhi:
                r["entry_distance_side"]="inside"
                r["entry_distance_label"]="0,00% — harga di dalam area entry"
            elif dist>0:
                r["entry_distance_side"]="below"
                r["entry_distance_label"]=f"{abs(dist):.2f}% di bawah area entry — naik {abs(dist):.2f}% ke tepi terdekat".replace(".",",")
            else:
                r["entry_distance_side"]="above"
                r["entry_distance_label"]=f"{abs(dist):.2f}% di atas area entry — turun {abs(dist):.2f}% ke tepi terdekat".replace(".",",")
    calc_price=exit_price if st in FINAL else price
    r["exit_price"]=exit_price; r["pnl_basis"]=basis or ("live" if calc_price else None)
    if r.get("roi100_profit"):
        _lr=r.get("locked_roi_pct") or 100.0
        r["pnl_pct"]=round(_lr/lev,4) if lev else None; r["roi_pct"]=_lr
        r["pnl_usd"]=round(margin*_lr/100,4); r["roi_on_7usd_pct"]=round(r["pnl_usd"]/7*100,2); r["liquidation_warning"]=False
    elif calc_price and entry:
        pnl=(calc_price-entry)/entry*100
        if not bull: pnl=-pnl
        r["pnl_pct"]=round(pnl,4)
        if lev:
            roi=pnl*lev; usd=margin*roi/100
            r["roi_pct"]=round(roi,2)
            r["pnl_usd"]=round(max(-7.0,usd),4)  # batas rugi margin/risk $7
            r["roi_on_7usd_pct"]=round(r["pnl_usd"]/7*100,2)
            r["liquidation_warning"]=bool(roi<=-100)
        elif entry and r.get("sl") and abs(entry-r["sl"])>0:
            # leverage tak tercatat: notional dari risk sizing rugi maks $7
            notional=7.0/(abs(entry-r["sl"])/entry); usd=pnl/100*notional
            r["roi_pct"]=None; r["pnl_usd"]=round(max(-7.0,usd),4)
            r["roi_on_7usd_pct"]=round(r["pnl_usd"]/7*100,2); r["liquidation_warning"]=False
        else:
            r["roi_pct"]=None; r["pnl_usd"]=None; r["roi_on_7usd_pct"]=None; r["liquidation_warning"]=False
    else:
        r["pnl_pct"]=None; r["roi_pct"]=None; r["pnl_usd"]=None; r["roi_on_7usd_pct"]=None
    # Alias profit eksplisit: dashboard membaca profit_usd/profit_label,
    # bukan menebak dari pnl_*; nilainya persis pnl_usd/pnl_pct hasil hitung.
    r["profit_usd"]=r.get("pnl_usd"); r["profit_pct"]=r.get("pnl_pct")
    r["profit_label"]=money_label(r.get("pnl_usd"))
    r["profit_readable"]=r.get("pnl_usd") is not None
    cu=r.get("chart_url")
    r["chart_status"]="ok" if cu and (HERE/"charts"/Path(cu).name).exists() else ("missing_file" if cu else "missing")
    r["chart_key"]=f"{r.get('symbol')}|{kind}|{entry}"
    return r

def tembus_setups(state, prices, source, baseline_asof=None):
    out=[]
    for sym,st in state.items():
        x=st.get("setup_tembus")
        if not x: continue
        # direction state = arah trendline; trade searah tembus = lawan
        trade="bearish" if x["direction"]=="bullish" else "bullish"
        price=prices.get(sym)
        status="BERJALAN" if x.get("berjalan") else "MENUNGGU"
        out.append(enrich(dict(symbol=sym,direction=trade,setup=("Buy" if trade=="bullish" else "Sell")+" — tembus trendline 4h terkonfirmasi, entry OB 1h",entry=x["entry"],sl=x["sl"],tp=x["tp"],tp_max=x["tp"],zone_lo=x.get("ob_lo"),zone_hi=x.get("ob_hi"),line=x.get("line"),status=status,posted=x.get("posted"),trend_4h=x.get("trend_4h"),trend_filter_pass=x.get("trend_filter_pass"),trend_filter_label=x.get("trend_filter_label"),roi100_locked=x.get("roi100_locked"),max_roi_pct=x.get("max_roi_pct"),max_leverage=x.get("max_leverage"),created_time=x.get("t"),hit_time=x.get("hit_t"),chart_url=chart_url(f"{sym.lower()}-4h-trendline-creator.png") or chart_url(f"{sym.lower()}-4h-trendline-log.png",sym)),prices,source,"tembus"))
    for sym,st in state.items():
        c=st.get("calon_tembus")
        if not c or st.get("setup_tembus"): continue
        # Calon tembus berlawanan tidak tampil bersama setup rejection
        # BERJALAN / episode scan yang sama yang sudah HIT (龙虾 2 Jan:
        # MENUNGGU rejection + CALON TEMBUS Buy tampil bersamaan).
        if st.get("setup_aktif"): continue
        _sel=st.get("setup_selesai")
        if _sel and baseline_asof and _sel.get("baseline_asof")==baseline_asof: continue
        trade="bearish" if c["direction"]=="bullish" else "bullish"
        out.append(enrich(dict(symbol=sym,direction=trade,setup=("Buy" if trade=="bullish" else "Sell")+" — calon tembus trendline 4h, menunggu close candle 4h",entry=None,sl=None,tp=c.get("tp_max"),tp_max=c.get("tp_max"),line=c.get("line"),status="CALON TEMBUS",posted=None,trend_4h=c.get("trend_4h"),trend_filter_pass=c.get("trend_filter_pass"),trend_filter_label=c.get("trend_filter_label"),created_time=c.get("t"),chart_url=chart_url(f"{sym.lower()}-4h-trendline-creator.png") or chart_url(f"{sym.lower()}-4h-trendline-log.png",sym)),prices,source,"tembus"))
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
        out.append(enrich(dict(symbol=r["symbol"],tf=r.get("tf","15m"),direction=trade,setup=f"{r.get('side')} — pattern {r.get('type','')} {r.get('kind','')} TF {r.get('tf','15m')}",entry=r.get("entry"),sl=r.get("sl"),tp=r.get("tp"),status=r.get("status"),trend_4h=r.get("trend_4h"),trend_filter_pass=r.get("trend_filter_pass"),trend_filter_label=r.get("trend_filter_label"),created_time=r.get("start_ms"),created=r.get("breakout_candle"),posted=r.get("posted"),roi100_locked=r.get("roi100_locked"),max_roi_pct=r.get("max_roi_pct"),max_leverage=r.get("max_leverage"),chart_url=chart_url(f"{r['symbol'].lower()}-15m-setup-log.png") or chart_url(f"{r['symbol'].lower()}-15m-pattern.png") or chart_url(f"{r['symbol'].lower()}-15m-short-linear.png"),hit_time=r.get("hit_t") or r.get("last_checked")),prices,source,"pattern"))
    return sorted(out,key=lambda x:x["symbol"])

def smc_history(prices, source):
    sp=HERE/"signals.json"; out=[]
    if not sp.exists(): return out
    try: rows=json.load(open(sp)).get("signals",[])
    except Exception: return out
    for r in rows:
        bull=r.get("direction")=="LONG"; tp=(r.get("tp_zone") or [None])[0]
        _m=re.search(r"exit ([0-9.]+(?:,[0-9]+)?)",r.get("note") or "")
        _exit=float(_m.group(1).replace(".","").replace(",",".")) if _m else None
        exit_=tp if r.get("status")=="HIT TP" else r.get("sl")
        pnl=None
        if exit_ and r.get("entry"):
            pnl=(exit_-r["entry"])/r["entry"]*100
            if not bull: pnl=-pnl
        # Waktu hit SMC dari bukti note ("HIT SL 21:05 WIB — ... candle
        # 5m 31 Des 21:05 WIB") digabung tanggal created; tanpa bukti jam
        # di note, hit_time dibiarkan kosong, tidak dikarang.
        _note=r.get("note") or ""; _hit=None
        _full=re.search(r"(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|Mei|May|Jun|Jul|Agu|Aug|Sep|Okt|Oct|Nov|Des|Dec)[a-z]*\s+\d{4},?\s*\d{1,2}:\d{2})",_note,re.I)
        _tm=re.search(r"(?:HIT TP|HIT SL|EXIT DINI(?:\s*\(A5\))?|TIDAK VALID)\s+(\d{1,2}:\d{2})\s*WIB",_note,re.I)
        if _full: _hit=_full.group(1)
        elif _tm and r.get("created"):
            _hit=re.sub(r"\d{1,2}:\d{2}",_tm.group(1),str(r["created"]),count=1)
        out.append(enrich(dict(symbol=(r.get("pair") or "").replace(".P",""),tf="15m",
            direction="bullish" if bull else "bearish",
            setup=f"{'Buy' if bull else 'Sell'} — SMC m15 #{r.get('id')} {r.get('name','')}",
            entry=r.get("entry"),sl=r.get("sl"),tp=tp,tp_zone=r.get("tp_zone"),zone_lo=(r.get("entry_zone") or [None,None])[0],zone_hi=(r.get("entry_zone") or [None,None])[1],price=prices.get((r.get("pair") or "").replace(".P","")),pnl_pct=round(pnl,2) if pnl is not None else None,
            risk_pct=r.get("risk_pct"),exit_price=_exit,status=r.get("status"),hit_time=_hit,
            status_note=r.get("note") or None,created=r.get("created"),roi100_locked=r.get("roi100_locked"),max_roi_pct=r.get("max_roi_pct"),max_leverage=r.get("max_leverage"),
            chart_url=None),prices,source,"smc"))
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
            _scan=json.load(open(fp))
            for c in _scan.get("candidates", []):
                c=dict(c); c.setdefault("created_time", _scan.get("updated"))
                if (c["symbol"], tf) in known:
                    continue  # sudah tercatat di qm-setups.json, jangan dobel
                c.setdefault("tf", tf)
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
                        created_time=r.get("created_time") or r.get("created") or r.get("born_t"),
                        hit_time=r.get("hit_t") or r.get("hit_time"),
                        status=r.get("status", "MENUNGGU"), posted=r.get("posted"), trend_4h=r.get("trend_4h"), trend_filter_pass=r.get("trend_filter_pass"), trend_filter_label=r.get("trend_filter_label"), roi100_locked=r.get("roi100_locked"), max_roi_pct=r.get("max_roi_pct"), max_leverage=r.get("max_leverage"), hit_tp1=r.get("hit_tp1"), tp1_locked=r.get("tp1_locked"), tp1=r.get("tp1") or r.get("tp"),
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
        if r.get("status") == "BATAL_FILTER_TREN_4H": continue
        price = prices.get(r["symbol"]) or r.get("price_born")
        bull = r.get("direction") == "bullish"
        pnl = None
        if price and r.get("entry"):
            pnl = (price - r["entry"]) / r["entry"] * 100
            if not bull: pnl = -pnl
        chart = Path(r["chart"]).name if r.get("chart") else None
        area=r.get("area") or []
        out.append(dict(symbol=r["symbol"], direction=r.get("direction"),
                        setup=("Buy" if bull else "Sell") + " — Golden Zone Sniper TF 4h",
                        zone_lo=min(area) if len(area)>=2 else None,
                        zone_hi=max(area) if len(area)>=2 else None,
                        entry=r.get("entry"), sl=r.get("sl"),
                        tp1=r.get("tp1", r.get("tp")), tp_max=r.get("tp_max"),
                        rr_max=r.get("rr_max"), risk_pct=r.get("risk_pct"),
                        price=price, pnl_pct=round(pnl, 2) if pnl is not None else None,
                        created_time=r.get("created_time") or r.get("created") or r.get("born_t"),
                        hit_time=r.get("hit_t") or r.get("hit_time"),
                        status=r.get("status", "MENUNGGU"), posted=r.get("posted"), trend_4h=r.get("trend_4h"), trend_filter_pass=r.get("trend_filter_pass"), trend_filter_label=r.get("trend_filter_label"), roi100_locked=r.get("roi100_locked"), max_roi_pct=r.get("max_roi_pct"), max_leverage=r.get("max_leverage"), hit_tp1=r.get("hit_tp1"), tp1_locked=r.get("tp1_locked"),
                        chart_url=chart_url(chart) if chart else None))
    return out


# --- Backtest bertahap (Andri 1 Jan 2027) ---
# Tahap 1: 30 Nov-31 Des 2026, dibekukan sekali; sinyal BERJALAN ditutup
# simulasi apa adanya dan masuk hitungan final. Tahap 2: 1-31 Jan 2027,
# equity awal meneruskan equity akhir tahap 1 $227,68; margin simulasi
# naik menjadi $10/setup (rugi maks $10). Tahap 1 tidak dihitung ulang.
STAGE1_PATH=HF/"backtest-stage1-final.json"
STAGE2_START_MS=int(datetime(2027,1,1,tzinfo=WIB).timestamp()*1000)
STAGE2_END_MS=int(datetime(2027,2,1,tzinfo=WIB).timestamp()*1000)
STAGE2_EQUITY_AWAL_USD=227.68
STAGE2_MARGIN_CAP_USD=10.0
def apply_stage2_margin(rows):
    """Hitung ulang margin/profit setup tahap 2 dengan cap $10.

    enrich() memakai cap tahap 1 ($7) agar riwayat lama tidak berubah;
    fungsi ini hanya dipanggil sesudah baris tahap 2 dipisahkan. ROI%
    (PnL% x max leverage) tidak berubah oleh ukuran margin, sedangkan
    margin, PnL dolar, lantai ROI100, dan batas rugi memakai $10.
    """
    seen=set()
    for r in rows:
        if id(r) in seen: continue
        seen.add(id(r))
        cap=STAGE2_MARGIN_CAP_USD
        entry=r.get("entry"); sl=r.get("sl"); lev=r.get("max_leverage")
        margin=cap
        if entry and sl and lev:
            risk=abs(entry-sl)/entry
            if risk>0: margin=min(cap,cap/(risk*lev))
        r["margin_usd"]=round(margin,4); r["margin"]=r["margin_usd"]
        r["max_loss_usd"]=cap; r["margin_cap_usd"]=cap
        r["margin_formula"]="min($10, $10/(risk% x max_leverage))"
        pnl_pct=r.get("pnl_pct")
        if r.get("roi100_profit"):
            _lr=r.get("locked_roi_pct") or 100.0
            r["roi_pct"]=_lr; r["pnl_usd"]=round(margin*_lr/100,4)
            r["liquidation_warning"]=False
        elif pnl_pct is not None and lev:
            roi=pnl_pct*lev
            r["roi_pct"]=round(roi,2)
            r["pnl_usd"]=round(max(-cap,margin*roi/100),4)
            r["liquidation_warning"]=bool(roi<=-100)
        elif pnl_pct is not None and entry and sl and abs(entry-sl)>0:
            notional=cap/(abs(entry-sl)/entry)
            r["roi_pct"]=None
            r["pnl_usd"]=round(max(-cap,pnl_pct/100*notional),4)
            r["liquidation_warning"]=False
        else:
            r["pnl_usd"]=None
        roi_on_cap=round(r["pnl_usd"]/cap*100,2) if r.get("pnl_usd") is not None else None
        r["roi_on_10usd_pct"]=roi_on_cap
        r["roi_on_margin_cap_pct"]=roi_on_cap
        # Alias lama untuk konsumen dashboard yang belum membaca field baru;
        # nilainya kini terhadap cap tahap 2 ($10), bukan lagi $7.
        r["roi_on_7usd_pct"]=roi_on_cap
        r["profit_usd"]=r.get("pnl_usd"); r["profit_pct"]=pnl_pct
        r["profit_label"]=money_label(r.get("pnl_usd"))
        r["profit_readable"]=r.get("pnl_usd") is not None
def stage_key(r):
    return f"{r.get('kind')}|{r.get('symbol')}|{r.get('entry')}"
def _stage_summary(rows, modal=100.0):
    def agg(rs):
        tp=sum(1 for r in rs if r.get("status_canonical")=="HIT_TP")
        sl=sum(1 for r in rs if r.get("status_canonical")=="HIT_SL")
        tp1=sum(1 for r in rs if r.get("status_canonical")=="TP1_TERCAPAI")
        tp2=sum(1 for r in rs if r.get("status_canonical")=="TP2_TERCAPAI")
        ex=sum(1 for r in rs if r.get("status_canonical")=="EXIT_DINI")
        closed=[r for r in rs if r.get("status_canonical")=="DITUTUP_AKHIR_PERIODE"]
        wins=tp+tp1+tp2+sum(1 for r in closed if (r.get("profit_usd") or 0)>0)
        losses=sl+sum(1 for r in closed if (r.get("profit_usd") or 0)<0)
        gross=round(sum(r.get("profit_usd") or 0 for r in rs if (r.get("profit_usd") or 0)>0),4)
        lose=round(sum(r.get("profit_usd") or 0 for r in rs if (r.get("profit_usd") or 0)<0),4)
        net=round(gross+lose,4)
        return dict(total_setup=len(rs),hit_tp=tp,hit_sl=sl,tp1_tercapai=tp1,tp2_tercapai=tp2,
          exit_dini=ex,ditutup_akhir_periode=len(closed),menang=wins,kalah=losses,
          winrate_pct=round(wins/(wins+losses)*100,2) if wins+losses else None,
          profit_kotor_usd=gross,lose_usd=lose,profit_bersih_usd=net,
          roi100_terkunci=sum(1 for r in rs if r.get("roi100_locked")),
          max_leverage_tercatat=sum(1 for r in rs if r.get("max_leverage")),
          margin_total_usd=round(sum(r.get("margin_usd") or 0 for r in rs),4))
    total=agg(rows); total.update(modal_awal_usd=modal,equity_akhir_usd=round(modal+total["profit_bersih_usd"],4))
    methods={}
    for kind in ("trendline","tembus","qm","golden","pattern","smc"):
        rs=[r for r in rows if r.get("kind")==kind]
        if rs: methods[kind]=dict(method=rs[0].get("method"),**agg(rs))
    total["per_metode"]=methods
    return total
def build_stage1(hist, running, waiting, now):
    if STAGE1_PATH.exists():
        try: return json.load(open(STAGE1_PATH))
        except Exception: pass
    waiting=[r for r in waiting if not (r.get("created_time_ms") and r["created_time_ms"]>=STAGE2_START_MS)]
    closed=[]
    for r in running:
        x=dict(r)
        if x.get("profit_usd") is None:
            # AIOT tidak ada di OKX selama cooldown; harga terakhir
            # terkonfirmasi Binance 31 Des 22:48 WIB dari status QM.
            last=0.05527 if x.get("symbol")=="AIOTUSDT" else x.get("entry")
            bull=x.get("direction") in ("bullish","long","Long")
            pnl=(last-x["entry"])/x["entry"]*100; pnl=pnl if bull else -pnl
            lev=x.get("max_leverage") or 1; roi=pnl*lev
            x.update(price=last,exit_price=last,pnl_pct=round(pnl,4),roi_pct=round(roi,2),
                     pnl_usd=round(max(-7.0,(x.get("margin_usd") or 7)*roi/100),4),
                     profit_pct=round(pnl,4),price_basis="harga terakhir terkonfirmasi 31 Des 2026 22:48 WIB (pair tidak ada di OKX selama Binance cooldown)")
            x["profit_usd"]=x["pnl_usd"]; x["profit_label"]=money_label(x["pnl_usd"]); x["profit_readable"]=True
        else:
            x["exit_price"]=x.get("price"); x["price_basis"]="harga live saat penutupan tahap 1"
        if x.get("roi100_locked") and (x.get("profit_usd") or 0)<(x.get("margin_usd") or 0):
            x["profit_usd"]=x["margin_usd"]; x["pnl_usd"]=x["margin_usd"]; x["roi_pct"]=100.0
            x["profit_label"]=money_label(x["profit_usd"]); x["pnl_basis"]="roi100_lantai"
        x.update(status_raw=x.get("status"),status="DITUTUP AKHIR PERIODE",
                 status_canonical="DITUTUP_AKHIR_PERIODE",backtest_stage=1,
                 closed_reason="Ditutup simulasi akhir periode tahap 1 atas perintah Andri 1 Jan 2027; dimasukkan hitungan final",
                 hit_time_ms=int(datetime(2026,12,31,23,59,tzinfo=WIB).timestamp()*1000),
                 hit_time_label="31 Des 2026 23:59 WIB (penutupan tahap 1)")
        closed.append(x)
    rows=[]
    for r in hist:
        x=dict(r); x["backtest_stage"]=1; rows.append(x)
    rows.extend(closed)
    rows.sort(key=lambda r:(r.get("history_sort_ms") or r.get("hit_time_ms") or 0),reverse=True)
    report=dict(stage=1,label="Backtest Tahap 1",periode="30 Nov 2026–31 Des 2026",
      mulai="2026-11-30",selesai="2026-12-31",dibekukan_pada=now.isoformat(timespec="seconds"),
      catatan="Sinyal BERJALAN ditutup simulasi apa adanya dan masuk hitungan final; sinyal MENUNGGU/area/calon akhir periode tidak dihitung sebagai setup final dan tidak dibawa ke tahap 2.",
      summary=_stage_summary(rows),history=rows,closed_running=closed,
      waiting_excluded=[dict(symbol=r.get("symbol"),method=r.get("method"),status=r.get("status"),entry=r.get("entry"),created_time_label=r.get("created_time_label")) for r in waiting],
      frozen_keys=sorted({stage_key(r) for r in rows+waiting}))
    json.dump(report,open(STAGE1_PATH,"w"))
    # Laporan panel yang bisa dibaca manusia.
    sm=report["summary"]
    lines=["# Panel Histori Backtest Golden Sniper — Tahap 1","",
      f"Periode: **{report['periode']}** · Modal awal **$100** · Equity akhir **${sm['equity_akhir_usd']:.2f}**","",
      f"- Total setup final: **{sm['total_setup']}** (HIT TP {sm['hit_tp']}, HIT SL {sm['hit_sl']}, TP1 tercapai {sm['tp1_tercapai']}, TP2 tercapai {sm['tp2_tercapai']}, EXIT DINI {sm['exit_dini']}, ditutup akhir periode {sm['ditutup_akhir_periode']})",
      f"- Menang/kalah: **{sm['menang']}/{sm['kalah']}** · Winrate **{sm['winrate_pct']}%**",
      f"- Profit kotor **${sm['profit_kotor_usd']:.2f}** · Lose **${sm['lose_usd']:.2f}** · Profit bersih **${sm['profit_bersih_usd']:.2f}**",
      f"- ROI100 terkunci: **{sm['roi100_terkunci']} setup** · Max leverage tercatat: **{sm['max_leverage_tercatat']}/{sm['total_setup']}** · Margin simulasi total **${sm['margin_total_usd']:.2f}**","",
      "## Rincian per metode","",
      "| Metode | Setup | HIT TP | HIT SL | TP tercapai | Exit dini | Ditutup akhir | Winrate | Profit bersih |",
      "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for v in sm["per_metode"].values():
        lines.append(f"| {v['method']} | {v['total_setup']} | {v['hit_tp']} | {v['hit_sl']} | {v['tp1_tercapai']+v['tp2_tercapai']} | {v['exit_dini']} | {v['ditutup_akhir_periode']} | {v['winrate_pct']}% | ${v['profit_bersih_usd']:.2f} |")
    lines += ["","## Sinyal berjalan yang ditutup akhir periode",""]
    for r in closed:
        lines.append(f"- {r.get('symbol')} · {r.get('method')} · entry {r.get('entry')} · tutup {r.get('exit_price')} · max leverage {r.get('max_leverage')}x · margin ${r.get('margin_usd')} · ROI {r.get('roi_pct')}% · profit {r.get('profit_label')} · ROI100 {'terkunci' if r.get('roi100_locked') else 'tidak'} · {r.get('price_basis')}")
    lines += ["","## History lengkap","",
      "| Tanggal kejadian | Pair | Metode | Status | Entry | SL | TP | Max lev | Margin | ROI | Profit | ROI100 |",
      "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        lines.append(f"| {r.get('hit_time_label') or r.get('created_time_label') or 'belum tercatat'} | {r.get('symbol')} | {r.get('method')} | {r.get('status')} | {r.get('entry')} | {r.get('sl')} | {r.get('tp') or r.get('tp1') or r.get('tp_max')} | {r.get('max_leverage')}x | ${r.get('margin_usd')} | {r.get('roi_pct')}% | {r.get('profit_label')} | {'terkunci' if r.get('roi100_locked') else '-'} |")
    (HF/"backtest-stage1-panel.md").write_text("\n".join(lines)+"\n")
    return report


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
        _sel = st.get("setup_selesai")
        if st.get("setup_aktif") or st.get("setup_tembus") or st.get("calon_tembus"):
            continue  # pair punya setup/calon aktif: bukan MENUNGGU rejection
        if _sel and _sel.get("baseline_asof") and _sel.get("baseline_asof") == base.get("asof"):
            continue  # episode scan ini sudah HIT; sentuhan ke-3 sudah terjadi
        else:
            menunggu.append(dict(symbol=sym, direction=cand["direction"],
                                 setup=("Buy" if bull else "Sell") +
                                       f" — incar sentuhan ke-{cand['touches']+1} rejection candle 4h",
                                 entry=round(lv, 8), sl=None, tp=None,
                                 price=price, line=round(lv, 8),
                                 dist_pct=round(dist, 2), touches=cand["touches"], trend_4h=cand.get("trend_4h"), trend_filter_pass=cand.get("lolos_trend_4h"), trend_filter_label=cand.get("trend_filter_label"),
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
                             created_time=aktif.get("born_t") or st.get("setup_candle"),
                             setup_candle=aktif.get("setup_candle") or st.get("setup_candle"),
                             margin=7, max_leverage=aktif.get("max_leverage"), roi100_locked=aktif.get("roi100_locked") or aktif.get("roi100"), max_roi_pct=aktif.get("max_roi_pct") or aktif.get("max_roi"),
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
               pantau_breakout=pantau, tembus=tembus_setups(state,prices,data_source,base.get("asof")), pattern=pattern_setups(prices,data_source), smc=smc_history(prices,data_source), qm=[enrich(r,prices,data_source,"qm") for r in qm_setups(prices)], golden_zone_sniper=[enrich(r,prices,data_source,"golden_zone") for r in golden_zone_sniper(prices)], backtest=bt, live=live)
    out["tap2_agresif"]=out["golden_zone_sniper"]
    menunggu=[enrich(r,prices,data_source,"trendline_menunggu") for r in menunggu]
    berjalan=[enrich(r,prices,data_source,"trendline_rejection") for r in berjalan]
    out["menunggu"]=menunggu; out["berjalan"]=berjalan
    out["selesai"]=[enrich(dict(r, chart_url=r.get("chart_url") or chart_url(f"{r['symbol'].lower()}-4h-trendline-log.png")),prices,data_source,"trendline_rejection") for r in out["selesai"]]
    out["all_setups"]=berjalan+menunggu+out["tembus"]+out["qm"]+out["golden_zone_sniper"]+out["pattern"]+[r for r in out["smc"] if r.get("status_canonical") in ("BERJALAN","MENUNGGU")]  # XAU SMC aktif tahap 2 masuk gabungan/equity
    out["updated_epoch_ms"]=now_ms
    # chart audit: URL sama dipakai entry berbeda = tandai jujur
    from collections import Counter, defaultdict
    chart_entries=defaultdict(set)
    for r in out["all_setups"]+out["selesai"]+out["smc"]:
        if r.get("chart_url"): chart_entries[r["chart_url"]].add(r.get("chart_key"))
    for r in out["all_setups"]+out["selesai"]+out["smc"]:
        r["chart_shared"]=len(chart_entries.get(r.get("chart_url"),[]))>1
    # History final semua metode (HIT TP/SL, TP1/TP2 terpisah, EXIT DINI), dedupe
    hist=[]; seen=set()
    for r in out["selesai"]+out["all_setups"]+out["smc"]:
        if r.get("status_canonical") not in FINAL: continue
        _ep=r.get("setup_candle") or ((r.get("created_time_ms") or 0)//86400000)
        key=(r.get("kind"),r.get("symbol"),r.get("entry"),r.get("sl"),r.get("tp") or r.get("tp1"),r.get("status_canonical"),_ep)
        if key in seen: continue
        seen.add(key); hist.append(r)
    # History terbaru dulu: hit_time terbukti, fallback waktu setup dibuat;
    # baris tanpa waktu sama sekali di akhir dan ditandai jujur di labelnya.
    hist.sort(key=lambda r:(r.get("history_sort_ms") or 0),reverse=True)
    out["history"]=hist; out["history_hit"]=hist
    out["history_all"]=sorted([r for r in out["all_setups"]+out["smc"] if r.get("status_canonical") in FINAL|{"TIDAK_VALID","INVALID","BATAL","EXPIRED"}],key=lambda r:(r.get("history_sort_ms") or 0),reverse=True)
    # BERJALAN/MENUNGGU gabungan semua metode (valid saja; area/calon terpisah)
    out["berjalan_all"]=[r for r in out["all_setups"] if r.get("status_canonical")=="BERJALAN"]
    out["menunggu_all"]=[r for r in out["all_setups"] if r.get("status_canonical")=="MENUNGGU"]
    out["menunggu_area"]=[r for r in out["all_setups"] if r.get("status_canonical")=="MENUNGGU_AREA"]
    out["calon"]=[r for r in out["all_setups"] if r.get("status_canonical")=="CALON_TEMBUS"]
    # Bekukan tahap 1 sekali, lalu dashboard/equity berjalan = tahap 2 saja.
    stage1=build_stage1(hist,out["berjalan_all"],out["menunggu_all"]+out["menunggu_area"]+out["calon"],now)
    frozen=set(stage1.get("frozen_keys") or [])
    def is_stage2(r):
        if stage_key(r) in frozen: return False
        hms=r.get("hit_time_ms")
        if r.get("status_canonical") in FINAL and hms is not None:
            return STAGE2_START_MS<=hms<STAGE2_END_MS
        cms=r.get("created_time_ms")
        if cms is not None:
            return STAGE2_START_MS<=cms<STAGE2_END_MS
        # Tanpa tanggal lahir terbukti hanya snapshot kandidat saat ini
        # (MENUNGGU trendline / pantau breakout) yang boleh tampil tahap 2;
        # setup aktif/final lama tanpa tanggal tidak boleh bocor ke tahap 2.
        return r.get("category") in ("trendline_menunggu","pantau")
    for r in out["all_setups"]+out["smc"]+out["selesai"]:
        r["backtest_stage"]=2 if is_stage2(r) else 1
    out["all_setups"]=[r for r in out["all_setups"] if is_stage2(r)]
    out["smc"]=[r for r in out["smc"] if is_stage2(r)]
    out["selesai"]=[r for r in out["selesai"] if is_stage2(r)]
    for key in ("tembus","qm","golden_zone_sniper","pattern","pantau_breakout"):
        out[key]=[r for r in out[key] if is_stage2(r)]
    out["tap2_agresif"]=out["golden_zone_sniper"]
    menunggu=[r for r in menunggu if is_stage2(r)]; berjalan=[r for r in berjalan if is_stage2(r)]
    out["menunggu"]=menunggu; out["berjalan"]=berjalan
    hist=[r for r in hist if is_stage2(r)]
    out["history"]=hist; out["history_hit"]=hist
    out["history_all"]=[r for r in out["history_all"] if is_stage2(r)]
    out["berjalan_all"]=[r for r in out["all_setups"] if r.get("status_canonical")=="BERJALAN"]
    out["menunggu_all"]=[r for r in out["all_setups"] if r.get("status_canonical")=="MENUNGGU"]
    out["menunggu_area"]=[r for r in out["all_setups"] if r.get("status_canonical")=="MENUNGGU_AREA"]
    out["calon"]=[r for r in out["all_setups"] if r.get("status_canonical")=="CALON_TEMBUS"]
    # Margin tahap 2 $10/setup hanya untuk baris tahap 2 yang sudah
    # dipisahkan; history final tahap 1 yang dibekukan tidak disentuh.
    apply_stage2_margin(out["all_setups"]+out["smc"]+out["selesai"]+
        out["tembus"]+out["qm"]+out["golden_zone_sniper"]+out["pattern"]+
        out["pantau_breakout"]+menunggu+berjalan+hist+out["history_all"])
    stage2_summary=_stage_summary(hist,modal=STAGE2_EQUITY_AWAL_USD)
    stage2=dict(stage=2,label="Backtest Tahap 2",periode="1 Jan 2027–31 Jan 2027",
      mulai="2027-01-01",selesai="2027-01-31",modal_awal_usd=STAGE2_EQUITY_AWAL_USD,
      equity_awal_usd=STAGE2_EQUITY_AWAL_USD,
      equity_awal_source="Equity akhir backtest tahap 1",
      margin_per_entry_usd=STAGE2_MARGIN_CAP_USD,max_loss_usd=STAGE2_MARGIN_CAP_USD,
      summary=stage2_summary,history=hist,berjalan=out["berjalan_all"],menunggu=out["menunggu_all"],xau=dict(symbol="XAUUSDT",max_leverage=LEV.get("XAUUSDT"),max_leverage_label=(f"{LEV.get('XAUUSDT')}x" if LEV.get("XAUUSDT") else None),leverage_source="Binance bracket resmi",margin_formula="min($10, $10/(risk% x max_leverage))",roi_formula="PnL% x max_leverage"))
    out["backtest_stage1"]=stage1; out["backtest_stage2"]=stage2
    out["backtest_stages"]=dict(active_stage=2,stage1=stage1,stage2=stage2)
    # hitungan konsisten satu definisi
    def cnt(rows): return dict(total=len(rows),aktif=sum(1 for r in rows if r.get("status_canonical") in ("BERJALAN","MENUNGGU")),berjalan=sum(1 for r in rows if r.get("status_canonical")=="BERJALAN"),menunggu=sum(1 for r in rows if r.get("status_canonical")=="MENUNGGU"),final=sum(1 for r in rows if r.get("status_canonical") in FINAL))
    out["counts"]={"trendline":cnt(berjalan+menunggu+out["selesai"]),"tembus":cnt(out["tembus"]),"qm":cnt(out["qm"]),"golden":cnt(out["golden_zone_sniper"]),"pattern":cnt(out["pattern"]),"smc":cnt(out["smc"]),"berjalan_all":len(out["berjalan_all"]),"menunggu_all":len(out["menunggu_all"]),"history":len(hist),
      "history_by_method":dict(Counter(r.get("method") for r in hist)),
      "history_by_status":dict(Counter(r.get("status_canonical") for r in hist))}
    # SATU equity gabungan semua metode tahap 2, equity awal $227,68
    # meneruskan equity akhir tahap 1 (bukan modal baru $100).
    # Per metode hanya kontribusi realized/floating/winrate; equity hanya di total.
    eq={}
    for kind in ("trendline","tembus","qm","golden","pattern","smc"):
        fin=[r for r in hist if r.get("kind")==kind]; run=[r for r in out["berjalan_all"] if r.get("kind")==kind]
        tp=sum(1 for r in fin if r.get("status_canonical")=="HIT_TP"); sl=sum(1 for r in fin if r.get("status_canonical")=="HIT_SL")
        realized=round(sum(r.get("pnl_usd") or 0 for r in fin),4); floating=round(sum(r.get("pnl_usd") or 0 for r in run),4)
        eq[kind]=dict(hit_tp=tp,hit_sl=sl,tp1=sum(1 for r in fin if r.get("status_canonical")=="TP1_TERCAPAI"),tp2=sum(1 for r in fin if r.get("status_canonical")=="TP2_TERCAPAI"),winrate_pct=round(tp/(tp+sl)*100,2) if tp+sl else None,realized_usd=realized,floating_usd=floating,kontribusi_usd=round(realized+floating,4))
    tot_real=round(sum(v["realized_usd"] for v in eq.values()),4); tot_float=round(sum(v["floating_usd"] for v in eq.values()),4)
    # Profit bersih terealisasi (history final) dipisah tegas dari profit
    # bersih total yang masih memuat floating BERJALAN, supaya angka ±$123
    # (realized+floating live) tidak terbaca sebagai realized history.
    eq["total"]=dict(realized_usd=tot_real,floating_usd=tot_float,kontribusi_usd=round(tot_real+tot_float,4),equity_usd=round(STAGE2_EQUITY_AWAL_USD+tot_real+tot_float,4),modal_awal=STAGE2_EQUITY_AWAL_USD,equity_awal_usd=STAGE2_EQUITY_AWAL_USD,margin_per_entry_usd=STAGE2_MARGIN_CAP_USD,max_loss_usd=STAGE2_MARGIN_CAP_USD,
                     profit_bersih_realized_usd=tot_real,
                     profit_bersih_total_usd=round(tot_real+tot_float,4),
                     profit_bersih_label="Profit bersih terealisasi (history final)",
                     profit_total_label="Profit bersih total (realized + floating berjalan)")
    out["equity"]=eq
    out["reconciliation"]=dict(posted_total=sum(1 for r in out["all_setups"] if r.get("posted")),
      posted_missing_active=[dict(symbol=r.get("symbol"),kind=r.get("kind"),status=r.get("status")) for r in out["all_setups"] if r.get("status_canonical") in ("BERJALAN","MENUNGGU") and not r.get("posted")],
      leverage_missing=[dict(symbol=r.get("symbol"),kind=r.get("kind"),status=r.get("status")) for r in out["all_setups"]+hist if not r.get("max_leverage")],
      chart_missing=sum(1 for r in out["all_setups"]+hist if r.get("chart_status")!="ok"),
      chart_shared=sum(1 for r in out["all_setups"]+hist if r.get("chart_shared")),
      history_rows=len(hist),
      history_profit_sum_usd=round(sum(r.get("profit_usd") or 0 for r in hist),4),
      history_profit_unreadable=sum(1 for r in hist if not r.get("profit_readable")),
      history_hit_time_missing=sum(1 for r in hist if not r.get("hit_time_ms")),
      history_hit_time_missing_by_method=dict(Counter(r.get("method") for r in hist if not r.get("hit_time_ms"))),
      history_latest=(dict(symbol=hist[0].get("symbol"),method=hist[0].get("method"),status=hist[0].get("status"),profit_usd=hist[0].get("profit_usd"),profit_label=hist[0].get("profit_label"),hit_time_label=hist[0].get("hit_time_label")) if hist else None),
      generated_at=now.isoformat(timespec="seconds"),snapshot_age_sec=0)
    json.dump(ROI100_STATE, open(HF / "roi100-state.json", "w"))
    json.dump(out, open(HERE / "trendline.json", "w"))
    # Payload dashboard ruang dari sumber yang sama persis.
    live_dash = dict(daftar=out["berjalan_all"], all_setups=out["all_setups"], equity=out["equity"], counts=out["counts"], setup=len(out["berjalan_all"]) + len(hist),
                     hit_tp=tp_n, hit_sl=sl_n, profit_r=tp_n - sl_n,
                     winrate_pct=live["winrate_pct"], modal_awal=STAGE2_EQUITY_AWAL_USD,
                     equity_awal_usd=STAGE2_EQUITY_AWAL_USD,
                     margin_per_entry=STAGE2_MARGIN_CAP_USD,
                     max_loss_usd=STAGE2_MARGIN_CAP_USD,
                     mode="cross", leverage="maksimum",
                     mulai="2027-01-01", backtest_stage=2)
    payload = dict(updated=now.strftime("%Y-%m-%d %H:%M WIB"), updated_epoch_ms=now_ms, data_source=data_source,
                   menunggu=menunggu, berjalan=berjalan, tembus=out["tembus"], pattern=out["pattern"], smc=out["smc"], pantau_breakout=pantau, all_setups=out["all_setups"],
                   selesai=out["selesai"], history=out["history"], history_hit=out["history"], history_all=out["history_all"], berjalan_all=out["berjalan_all"], menunggu_all=out["menunggu_all"], menunggu_area=out["menunggu_area"], calon=out["calon"], counts=out["counts"], equity=out["equity"], reconciliation=out["reconciliation"], qm=out["qm"], golden_zone_sniper=out["golden_zone_sniper"], tap2_agresif=out["tap2_agresif"], backtest=bt, backtest_stage1=stage1, backtest_stage2=stage2, backtest_stages=out["backtest_stages"], xau_stage2=stage2.get("xau"), live=live_dash)
    json.dump(payload, open(HF / "dashboard-trendline-payload.json", "w"))
    print(f"trendline.json [{data_source}]: menunggu {len(menunggu)} {[r['symbol'] for r in menunggu]}, "
          f"berjalan {len(berjalan)}, pantau_breakout {len(pantau)}, selesai {len(out['selesai'])}")

if __name__ == "__main__":
    main()
