import re, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
UA="Mozilla/5.0 (compatible; harga-emas-harian/1.0)"
U=["https://pusatdata.kontan.co.id/robots.txt","https://investasi.kontan.co.id/robots.txt",
"https://pusatdata.kontan.co.id/market/logam_mulia",
"https://pusatdata.kontan.co.id/news/tabel-harga-emas-antam-hari-ini-24-desember-2026-cek-semua-ukuran",
"https://investasi.kontan.co.id/news/harga-emas-antam-hari-ini-naik-rp-2000-jadi-rp-2442000-per-gram-jumat-2512"]
for u in U:
    print("=====",u)
    try:
        r=urlopen(Request(u,headers={"User-Agent":UA}),timeout=30); b=r.read().decode("utf-8","ignore")
        print(r.status,r.geturl(),len(b))
        if u.endswith("robots.txt"): print(b[:2500])
        else:
            t=" ".join(re.sub(r"<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>"," ",b)).split())
            for m in list(re.finditer(r"(?i)buyback|1 gram|2\.4\d\d\.000|2,4\d\d,000",t))[:12]: print("..",t[max(0,m.start()-100):m.end()+100])
    except HTTPError as e: print("HTTP",e.code,e.headers.get("server"),e.read()[:200])
    except Exception as e: print("ERR",e)
    time.sleep(3)
