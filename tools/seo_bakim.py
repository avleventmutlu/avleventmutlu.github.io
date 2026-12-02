#!/usr/bin/env python3
"""Sitenin teknik SEO bakımı (idempotent; her hafta çalıştırılabilir).

Yaptıkları:
  1. Ham markdown kalıntılarını (**kalın**) <strong> etiketine çevirir (script/style hariç).
  2. article:published_time ve article:section meta etiketlerini JSON-LD
     (datePublished / articleSection) ile tutarlı hâle getirir.
  3. sitemap.xml dosyasını diskteki gerçek, indekslenebilir sayfalardan yeniden üretir:
     noindex, yönlendirme (meta refresh) ve kendisine canonical vermeyen sayfalar hariç;
     lastmod = JSON-LD dateModified, yoksa son git commit tarihi.

Kullanım:  python3 tools/seo_bakim.py
"""
import glob, json, os, re, subprocess, sys
from xml.sax.saxutils import escape

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://avleventmutlu.com.tr"
os.chdir(KOK)

def git_tarih(yol):
    try:
        return subprocess.check_output(["git", "log", "-1", "--format=%cs", "--", yol], text=True).strip()
    except Exception:
        return ""

def markdown_temizle(html):
    parcalar = re.split(r"(<script\b.*?</script>|<style\b.*?</style>)", html, flags=re.S | re.I)
    for i in range(0, len(parcalar), 2):
        parcalar[i] = re.sub(r"\*\*([^*<>\n]{1,200}?)\*\*", r"<strong>\1</strong>", parcalar[i])
    return "".join(parcalar)

def meta_esitle(html):
    dp = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})', html)
    if dp:
        html = re.sub(r'(<meta property="article:published_time" content=")[^"]*(")', r"\g<1>" + dp.group(1) + r"\2", html)
    dm = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})', html)
    if dm and 'article:modified_time' not in html and 'article:published_time' in html:
        html = re.sub(r'(<meta property="article:published_time"[^>]*>)',
                      r'\1\n  <meta property="article:modified_time" content="' + dm.group(1) + '">', html, count=1)
    sec = re.search(r'"articleSection":\s*"([^"]+)"', html)
    if sec:
        html = re.sub(r'(<meta property="article:section" content=")[^"]*(")', lambda m: m.group(1) + sec.group(1) + m.group(2), html)
    return html

def sayfa_url(yol):
    if yol == "index.html":
        return SITE + "/"
    return SITE + "/" + yol

def indekslenebilir(yol, html):
    if len(html) < 1000 or 'http-equiv="refresh"' in html:
        return False
    r = re.search(r'<meta name="robots" content="([^"]*)"', html)
    if r and "noindex" in r.group(1):
        return False
    c = re.search(r'<link rel="canonical"[^>]*href="([^"]+)"', html)
    if c and c.group(1).rstrip("/") != sayfa_url(yol).rstrip("/"):
        return False
    return True

def main():
    yollar = sorted(set(glob.glob("*.html") + glob.glob("*/*.html")))
    degisen, girdiler = 0, []
    for yol in yollar:
        with open(yol, encoding="utf-8") as f:
            eski = f.read()
        if len(eski) >= 1000:
            yeni = meta_esitle(markdown_temizle(eski))
            if yeni != eski:
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(yeni)
                degisen += 1
        else:
            yeni = eski
        if not indekslenebilir(yol, yeni):
            continue
        dm = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})', yeni)
        lastmod = max(filter(None, [dm.group(1) if dm else "", git_tarih(yol)]), default="")
        girdiler.append((sayfa_url(yol), lastmod))

    # Ana sayfa en üstte, sonra en yeni güncellenenler
    girdiler.sort(key=lambda g: g[0])
    girdiler.sort(key=lambda g: g[1], reverse=True)
    girdiler.sort(key=lambda g: g[0] != SITE + "/")
    satirlar = ['<?xml version="1.0" encoding="UTF-8"?>',
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, lm in girdiler:
        satirlar.append("  <url>\n    <loc>%s</loc>%s\n  </url>" % (escape(url), ("\n    <lastmod>%s</lastmod>" % lm) if lm else ""))
    satirlar.append("</urlset>\n")
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar))
    print("Düzeltilen sayfa: %d | sitemap URL sayısı: %d" % (degisen, len(girdiler)))

if __name__ == "__main__":
    main()
