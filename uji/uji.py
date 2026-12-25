import re
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
UA="Mozilla/5.0 (compatible; harga-emas-harian/1.0)"
def get(u):
    try: return urlopen(Request(u,headers={"User-Agent":UA}),timeout=20).read().decode("utf-8","ignore")
    except Exception as e: return f"ERR {e}"
def txt(b): return " ".join(re.sub(r"<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>"," ",b)).split())
print("===== A")
b=get("https://www.hargaemas.com/"); t=txt(b)
i=t.find("Emas Antam"); print(t[i-200:i+700]); print("AKHIR:",t[-900:])
print("LINK:",sorted(set(re.findall(r'href="([^"]+)"',b)))[:50])
print("===== B")
L=[]
for p in ("","&page=2","&page=3"):
    L+=re.findall(r'href="(https://www\.antaranews\.com/berita/\d+/[^"]*harga-emas-antam[^"]*)"',get("https://www.antaranews.com/search?q=harga+emas+antam"+p))
L=list(dict.fromkeys(L))[:22]
def art(u):
    t=txt(get(u)); d=re.search(r"\w+, \d{1,2} \w+ 2026 \d\d:\d\d WIB",t)
    a=re.search(r"Harga emas Antam yang dipantau",t); s=t[a.start():a.start()+650] if a else "TIDAK ADA POLA"
    c=re.search(r"Dilarang keras[^.]*\.",t)
    return f"{u.split('/')[-1]}\n   {d and d[0]} | {s}\n   {c and c[0]}"
with ThreadPoolExecutor(4) as x: print("\n".join(x.map(art,L)))
