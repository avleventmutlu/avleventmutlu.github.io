#!/usr/bin/env python3
"""Yayından sonra canlı siteyi doğrular.

Son commit'te (veya verilen aralıkta) değişen HTML/XML/JSON/TXT dosyalarının
https://avleventmutlu.com.tr üzerindeki hâlinin depodaki dosyayla birebir aynı
olmasını bekler. GitHub Pages yayını genelde 1-3 dakika sürer.

Kullanım:
    python3 tools/canli_kontrol.py                 # son commit'teki değişiklikler
    python3 tools/canli_kontrol.py HEAD~3..HEAD    # bir aralık
    python3 tools/canli_kontrol.py --sure 900      # en fazla 15 dk bekle
Çıkış kodu: 0 = hepsi canlıda güncel, 1 = eksik/farklı sayfa var.
"""
import os, subprocess, sys, time, urllib.request

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://avleventmutlu.com.tr/"
UZANTI = (".html", ".xml", ".json", ".txt")


def degisen(aralik):
    cikti = subprocess.check_output(["git", "-C", KOK, "diff", "--name-only", "--diff-filter=AM", aralik], text=True)
    return [y for y in cikti.split() if y.endswith(UZANTI) and not y.startswith(("tools/", "icerik-taslak/", "."))]


def canli(yol):
    url = SITE + ("" if yol == "index.html" else yol)
    istek = urllib.request.Request(url + "?k=%d" % time.time(), headers={"Cache-Control": "no-cache", "User-Agent": "site-kontrol"})
    try:
        with urllib.request.urlopen(istek, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    sure = 600
    if "--sure" in sys.argv:
        sure = int(sys.argv[sys.argv.index("--sure") + 1])
        arg = [a for a in arg if a != str(sure)]
    aralik = arg[0] if arg else "HEAD~1..HEAD"
    yollar = degisen(aralik)
    if not yollar:
        print("Kontrol edilecek yayın dosyası yok.")
        return 0
    bekleyen = set(yollar)
    son = time.time() + sure
    durum = {}
    while bekleyen and time.time() < son:
        for yol in sorted(bekleyen):
            kod, icerik = canli(yol)
            yerel = open(os.path.join(KOK, yol), "rb").read()
            durum[yol] = (kod, icerik == yerel)
            if kod == 200 and icerik == yerel:
                bekleyen.discard(yol)
        if bekleyen:
            time.sleep(30)
    for yol in yollar:
        kod, ayni = durum.get(yol, (0, False))
        print("%s  %s  %s" % ("OK  " if kod == 200 and ayni else "HATA", kod, SITE + yol))
    if bekleyen:
        print("\n%d sayfa canlıda güncel değil (süre: %d sn)." % (len(bekleyen), sure))
        return 1
    print("\nTüm %d dosya canlıda güncel." % len(yollar))
    return 0


if __name__ == "__main__":
    sys.exit(main())
