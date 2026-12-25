import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from urllib.request import Request, urlopen
from urllib.error import HTTPError
UA="Mozilla/5.0 (compatible; harga-emas-harian/1.0)"
U=["https://harga-emas.org/","https://www.hargaemas.com/","https://www.anekalogam.co.id/id",
"https://www.antaranews.com/tag/harga-emas-antam","https://www.antaranews.com/search?q=harga+emas+antam",
"https://www.cnbcindonesia.com/tag/harga-emas-antam","https://www.detik.com/tag/harga-emas-antam",
"https://www.cnnindonesia.com/tag/harga-emas-antam","https://www.tempo.co/tag/harga-emas-antam",
"https://www.liputan6.com/tag/harga-emas-antam","https://market.bisnis.com/","https://www.idxchannel.com/tag/harga-emas-antam",
"https://databoks.katadata.co.id/tags/harga-emas","https://www.kompas.com/tag/harga-emas-antam","https://emas.maulanar.my.id/docs"]
def get(u):
    r=urlopen(Request(u,headers={"User-Agent":UA}),timeout=20); return r.status,r.geturl(),r.read().decode("utf-8","ignore")
def one(u):
    o=["===== "+u]
    s=urlsplit(u)
    try:
        t=get(f"{s.scheme}://{s.netloc}/robots.txt")[2]; p=RobotFileParser(); p.parse(t.splitlines())
        ok=p.can_fetch("harga-emas-harian",u); o.append(f"robots boleh={ok}")
        if not ok: return "\n".join(o)
    except HTTPError as e:
        o.append(f"robots HTTP {e.code}")
        if e.code!=404: return "\n".join(o)
    except Exception as e: return "\n".join(o+[f"robots ERR {e}"])
    try:
        st,g,b=get(u); o.append(f"{st} {g} {len(b)}")
        t=" ".join(re.sub(r"<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>"," ",b)).split())
        for m in list(re.finditer(r"2[.,]4[34]\d[.,]\d00|2[.,]172[.,]000|25/12/2026|25 Des\w* 2026",t))[:8]: o.append(".. "+t[max(0,m.start()-110):m.end()+80])
        for l in list(dict.fromkeys(re.findall(r'href="([^"]*harga-emas-antam[^"]*)"',b)))[:6]: o.append("-> "+l)
    except HTTPError as e: o.append(f"HTTP {e.code}")
    except Exception as e: o.append(f"ERR {e}")
    return "\n".join(o)
with ThreadPoolExecutor(8) as x: print("\n".join(x.map(one,U)))
