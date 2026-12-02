#!/usr/bin/env python3
"""Haftalık bilgilendirici yazıyı JSON taslaktan yayına hazır hâle getirir.

Kullanım:
    python3 tools/yeni_icerik.py icerik-taslak/2026-12-02-ornek.json

Taslak alanları (bkz. tools/ornek-taslak.json):
    id, baslik, seo_baslik (<=60 karakter), aciklama (120-160 karakter), kategori,
    tarih (YYYY-AA-GG), ozet, kisa_cevap, bolumler[{baslik, paragraflar[]}],
    sss[{soru, cevap}], kaynaklar[{ad, url}] (en az 2, birincil kaynak tercih),
    ilgili[{baslik, url}] (sitedeki sayfalar), gorsel (opsiyonel), kaynak_metni

Yaptıkları:
  * Reklam yasağı (Avukatlık Kanunu m.55, TBB Meslek Kuralları, Reklam Yasağı
    Yönetmeliği) denetimi — yasaklı ifade varsa yayın DURDURULUR.
  * Kalite denetimi: kelime sayısı, kaynak sayısı, başlık/açıklama uzunluğu,
    iç bağlantıların diskte varlığı.
  * haber/<id>.html sayfasını mevcut haber şablonuyla üretir.
  * haberler.json, haberler.html (statik liste) ve llms.txt'ye ekler.
  * tools/seo_bakim.py ile sitemap'i yeniler.
"""
import html, json, os, re, subprocess, sys, urllib.parse

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://avleventmutlu.com.tr"
SABLON = "haber/yargitay-emoji-bosanma-ortam-dinlemesi-karari-2026.html"
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
VARSAYILAN_GORSEL = "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=800&q=80"

# Avukatlık reklam yasağına aykırı sayılabilecek ifadeler (küçük harfle aranır).
YASAKLI = [
    r"\ben iyi\b", r"\ben başarılı\b", r"\ben deneyimli\b", r"\ben güvenilir\b",
    r"\buzman avukat", r"\bnumaralı avukat", r"\blider\b", r"\b1 numara",
    r"garanti ediyor", r"sonuç garanti", r"garantili", r"kesin sonuç", r"kesin kazan", r"%\s?100", r"yüzde yüz",
    r"başarı oran", r"kazandığımız", r"kazandık", r"müvekkil yorum",
    r"ücretsiz (ön )?(danışma|görüşme|hukuki)", r"ilk görüşme ücretsiz",
    r"uygun (fiyat|ücret)", r"indirim(li)? (ücret|avukat)", r"kampanya",
    r"hemen (arayın|ulaşın|randevu)", r"randevu al", r"bizi arayın",
    r"dava(nızı)? (kazan|al)ıyoruz", r"büromuz(a|u) tercih", r"7/24 avukat",
]
MIN_KELIME = 600


def hata(msg):
    print("HATA:", msg)
    sys.exit(1)


def tr_tarih(iso):
    y, a, g = iso.split("-")
    return "%d %s %s" % (int(g), AYLAR[int(a) - 1], y)


def slug(metin):
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosucgiosuaiu")
    s = metin.translate(tablo).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def duz_metin(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()


def denetle(t):
    for alan in ["id", "baslik", "seo_baslik", "aciklama", "kategori", "tarih",
                 "ozet", "kisa_cevap", "bolumler", "kaynaklar"]:
        if not t.get(alan):
            hata("Eksik alan: " + alan)
    if not re.fullmatch(r"[a-z0-9-]+", t["id"]):
        hata("id yalnızca küçük harf, rakam ve tire içermeli")
    if os.path.exists(os.path.join(KOK, "haber", t["id"] + ".html")):
        hata("Bu id ile sayfa zaten var: " + t["id"])
    if len(t["seo_baslik"]) > 60:
        hata("seo_baslik 60 karakteri aşıyor (%d)" % len(t["seo_baslik"]))
    if not 110 <= len(t["aciklama"]) <= 160:
        hata("aciklama 110-160 karakter olmalı (%d)" % len(t["aciklama"]))
    if len(t["kaynaklar"]) < 2:
        hata("En az 2 kaynak gerekli (tercihen Resmî Gazete, mevzuat.gov.tr, Yargıtay, AYM, bakanlık)")
    tum = " ".join([t["baslik"], t["seo_baslik"], t["aciklama"], t["ozet"], t["kisa_cevap"]]
                   + [b["baslik"] + " " + " ".join(b["paragraflar"]) for b in t["bolumler"]]
                   + [s["soru"] + " " + s["cevap"] for s in t.get("sss", [])])
    kucuk = duz_metin(tum).replace("İ", "i").lower()
    bulunan = [p for p in YASAKLI if re.search(p, kucuk)]
    if bulunan:
        hata("Reklam yasağına aykırı olabilecek ifadeler: " + ", ".join(bulunan))
    kelime = len(duz_metin(tum).split())
    if kelime < MIN_KELIME:
        hata("İçerik çok kısa (%d kelime, en az %d)" % (kelime, MIN_KELIME))
    for href in re.findall(r'href="(/[^"#]*)', tum) + [i["url"] for i in t.get("ilgili", [])]:
        yol = href.lstrip("/") or "index.html"
        if not os.path.exists(os.path.join(KOK, yol)):
            hata("Kırık iç bağlantı: " + href)
    return kelime


def sayfa_uret(t):
    sablon = open(os.path.join(KOK, SABLON), encoding="utf-8").read()
    url = "%s/haber/%s.html" % (SITE, t["id"])
    e = lambda s: html.escape(s, quote=True)
    gorsel = t.get("gorsel") or VARSAYILAN_GORSEL
    tarih_tr = tr_tarih(t["tarih"])

    # --- HEAD ---
    css_bas = sablon.index('  <link rel="preconnect"')
    css_son = sablon.index('  <meta property="article:published_time"')
    ek_css_bas = sablon.index('<style id="tema-kitap">')
    ek_css_son = sablon.index("</head>")
    ek_css = sablon[ek_css_bas:ek_css_son]
    ek_css += ("<style id=\"bilgi-notu\">.bilgi-notu{margin-top:3rem;padding:1.4rem 1.6rem;border-top:1px solid rgba(184,148,63,.55);"
               "font-size:.95rem;line-height:1.7;color:#4a1010}.sss h3{font-family:'Cormorant Garamond',serif;font-size:1.25rem;"
               "color:#6b1a1a;margin:1.4rem 0 .4rem}</style>\n")
    gtag = sablon[sablon.index("<!-- Google tag"):sablon.index("  <meta charset")]
    ikon = sablon[sablon.index("<head>") + 6:sablon.index("<!-- Google tag")]

    article_ld = {
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": t["baslik"][:110], "description": t["aciklama"], "image": [gorsel],
        "datePublished": t["tarih"], "dateModified": t["tarih"], "inLanguage": "tr-TR",
        "articleSection": t["kategori"], "isAccessibleForFree": True,
        "author": {"@type": "Person", "@id": SITE + "/#avukat", "name": "Av. Levent Mutlu",
                   "url": SITE + "/av-levent-mutlu.html", "image": SITE + "/foto.jpg", "jobTitle": "Avukat",
                   "memberOf": {"@type": "Organization", "name": "İstanbul Barosu", "url": "https://www.istanbulbarosu.org.tr/"}},
        "publisher": {"@type": "LegalService", "@id": SITE + "/#buro", "name": "Av. Levent Mutlu Hukuk Bürosu",
                      "url": SITE + "/", "logo": {"@type": "ImageObject", "url": SITE + "/favicon.png"}},
        "citation": [k["url"] for k in t["kaynaklar"]],
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
    }
    crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Ana Sayfa", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Haberler", "item": SITE + "/haberler.html"},
        {"@type": "ListItem", "position": 3, "name": t["baslik"], "item": url}]}

    head = f"""<!DOCTYPE html>
<html lang="tr-TR">
<head>{ikon}{gtag}  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{e(t['seo_baslik'])} | Av. Levent Mutlu</title>
  <meta name="description" content="{e(t['aciklama'])}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="author" content="Av. Levent Mutlu">
  <link rel="canonical" href="{url}">
  <meta property="og:title" content="{e(t['seo_baslik'])}">
  <meta property="og:description" content="{e(t['aciklama'])}">
  <meta property="og:url" content="{url}">
  <meta property="og:type" content="article">
  <meta property="og:locale" content="tr_TR">
  <meta property="og:site_name" content="Av. Levent Mutlu Hukuk Bürosu">
  <meta property="og:image" content="{e(gorsel)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(t['seo_baslik'])}">
  <meta name="twitter:description" content="{e(t['aciklama'])}">
{sablon[css_bas:css_son]}  <meta property="article:published_time" content="{t['tarih']}">
  <meta property="article:modified_time" content="{t['tarih']}">
  <meta property="article:section" content="{e(t['kategori'])}">
  <script type="application/ld+json">{json.dumps(article_ld, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(crumb_ld, ensure_ascii=False)}</script>
{ek_css}</head>
"""

    # --- GÖVDE ---
    nav = sablon[sablon.index("<body>"):sablon.index('  <div class="makale-hero">')]
    toc, govde = [], []
    for b in t["bolumler"]:
        bid = slug(b["baslik"])
        toc.append('<li><a href="#%s">%s</a></li>' % (bid, e(b["baslik"])))
        govde.append('<h2 id="%s">%s</h2>' % (bid, e(b["baslik"])))
        govde += ["<p>%s</p>" % p for p in b["paragraflar"]]
    if t.get("sss"):
        toc.append('<li><a href="#sik-sorulan-sorular">Sık Sorulan Sorular</a></li>')
        govde.append('<h2 id="sik-sorulan-sorular">Sık Sorulan Sorular</h2><div class="sss">')
        for s in t["sss"]:
            govde.append("<h3>%s</h3><p>%s</p>" % (e(s["soru"]), s["cevap"]))
        govde.append("</div>")
    kaynak_li = "".join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (e(k["url"]), e(k["ad"])) for k in t["kaynaklar"])
    ilgili = "\n".join('<a href="%s">%s</a>' % (e(i["url"]), e(i["baslik"])) for i in t.get("ilgili", []))
    paylas = urllib.parse.quote(t["baslik"] + " " + url)

    body = f"""{nav}  <div class="makale-hero">
    <div class="makale-hero-inner">
      <a href="/haberler.html" class="geri-link">← Tüm Haberler</a>
      <div class="breadcrumb"><a href="/">Ana Sayfa</a> › <a href="/haberler.html">Haberler</a> › {e(t['kategori'])}</div>
      <div class="makale-kategori-tag">{e(t['kategori'])}</div>
      <h1 class="makale-baslik-buyuk">{e(t['baslik'])}</h1>
      <p class="makale-meta">Av. Levent Mutlu · <time datetime="{t['tarih']}">{tarih_tr}</time></p>
    </div>
  </div>

  <article class="makale-govde" id="makale-govde">
    <img class="haber-kapak" src="{e(gorsel)}" alt="{e(t['baslik'])}" width="800" height="420" loading="eager" fetchpriority="high">
    <div class="ozet">{e(t['ozet'])}</div>
    <div class="icerik">
<div class="kisa-cevap" style="border-left:4px solid #b8860b;background:rgba(184,134,11,.08);padding:14px 18px;margin:0 0 22px;border-radius:6px"><strong>Kısa cevap:</strong> {t['kisa_cevap']}</div>
<details class="toc" open><summary>İçindekiler</summary><ol>{''.join(toc)}</ol></details>
{chr(10).join(govde)}
    </div>
    <section class="kaynakca"><h3>Kaynakça ve mevzuat</h3><ul>{kaynak_li}</ul><p>Bu yazı <strong>{tarih_tr}</strong> tarihindeki mevzuat ve kamuya açık bilgilere göre hazırlanmıştır. {e(t.get('kaynak_metni', ''))}</p></section>
    <div class="paylas">Paylaş: <a href="https://wa.me/?text={paylas}" target="_blank" rel="noopener">WhatsApp</a> · <a href="https://x.com/intent/post?text={paylas}" target="_blank" rel="noopener">X</a></div>
    <div class="yazar-kutu">
      <img src="/foto.jpg" alt="Av. Levent Mutlu" width="88" height="88" loading="lazy">
      <div>
        <h3>Yazar: Av. Levent Mutlu</h3>
        <p>İstanbul Barosu'na kayıtlı avukat. Bu yazı, güncel bir hukuki gelişmeyi kamuoyunu bilgilendirmek amacıyla, birincil kaynaklara dayanarak özetler.</p>
        <p class="yazar-alt">Yayın: {tarih_tr} · Son gözden geçirme: {tarih_tr} · <a href="/av-levent-mutlu.html">Hakkında →</a></p>
      </div>
    </div>
    <div class="ilgili">
      <h3>İlgili Rehberler</h3>
{ilgili}
    </div>
    <div class="bilgi-notu">Bu içerik yalnızca genel bilgilendirme amaçlıdır; hukuki görüş veya danışmanlık niteliği taşımaz ve avukat-müvekkil ilişkisi kurmaz. Her somut olayın kendine özgü koşulları farklı sonuçlar doğurabilir; mevzuat değişebileceğinden güncel durumu birincil kaynaklardan kontrol ediniz.</div>
  </article>

"""
    kuyruk = sablon[sablon.index("  <footer>"):]
    return head + body + kuyruk


def listelere_ekle(t):
    tarih_tr = tr_tarih(t["tarih"])
    yol = os.path.join(KOK, "haberler.json")
    veri = json.load(open(yol, encoding="utf-8"))
    veri.insert(0, {
        "id": t["id"], "baslik": t["baslik"], "tarih": tarih_tr, "kategori": t["kategori"],
        "kaynak": "Av. Levent Mutlu", "gorsel": t.get("gorsel") or VARSAYILAN_GORSEL,
        "link": t["kaynaklar"][0]["url"], "ozet": t["ozet"],
        "icerik": "\n\n".join(duz_metin(" ".join(b["paragraflar"])) for b in t["bolumler"]),
    })
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)

    e = html.escape
    kart = ('<div class="haber-kart"><div class="haber-kart-ust"><div class="haber-tarih-col">%s</div><div class="haber-icerik">'
            '<span class="haber-kategori">%s</span><a class="haber-baslik" href="/haber/%s.html" style="text-decoration:none;display:block;">%s</a>'
            '<p class="haber-ozet">%s</p><span class="haber-kaynak">Kaynak: %s</span></div></div></div>\n'
            % (tarih_tr, e(t["kategori"]), t["id"], e(t["baslik"]), e(t["ozet"]), e(t["kaynaklar"][0]["ad"])))
    yol = os.path.join(KOK, "haberler.html")
    s = open(yol, encoding="utf-8").read()
    i = s.find('<div class="haber-kart">')
    if i != -1:
        s = s[:i] + kart + s[i:]
        open(yol, "w", encoding="utf-8").write(s)

    yol = os.path.join(KOK, "llms.txt")
    s = open(yol, encoding="utf-8").read()
    satir = "- [%s](%s/haber/%s.html) (%s)\n" % (t["baslik"], SITE, t["id"], tarih_tr)
    s = s.replace("## Güncel Haberler\n\n", "## Güncel Haberler\n\n" + satir, 1) if "## Güncel Haberler\n\n" in s \
        else s.replace("## Güncel Haberler\n", "## Güncel Haberler\n" + satir, 1)
    open(yol, "w", encoding="utf-8").write(s)


def main():
    if len(sys.argv) != 2:
        hata("Kullanım: python3 tools/yeni_icerik.py <taslak.json>")
    t = json.load(open(sys.argv[1], encoding="utf-8"))
    kelime = denetle(t)
    with open(os.path.join(KOK, "haber", t["id"] + ".html"), "w", encoding="utf-8") as f:
        f.write(sayfa_uret(t))
    listelere_ekle(t)
    subprocess.check_call([sys.executable, os.path.join(KOK, "tools", "seo_bakim.py")])
    print("Yayına hazır: haber/%s.html (%d kelime)" % (t["id"], kelime))


if __name__ == "__main__":
    main()
