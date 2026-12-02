#!/usr/bin/env python3
"""Bilgilendirici içeriği (haber, makale veya dilekçe) JSON taslaktan yayına hazır hâle getirir.

Taslaktaki "tur" alanı: "haber" (varsayılan), "makale" veya "dilekce".
Dilekçe için ek alanlar: nereye, sure, dilekce_metni (düz metin, [ ] doldurulacak alanlar).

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
TURLER = {
    "haber": {"dizin": "haber", "sablon": "haber/yargitay-emoji-bosanma-ortam-dinlemesi-karari-2026.html",
              "liste": ("Haberler", "/haberler.html"), "geri": "← Tüm Haberler", "schema": "NewsArticle", "etiket": ""},
    "makale": {"dizin": "makale", "sablon": "haber/yargitay-emoji-bosanma-ortam-dinlemesi-karari-2026.html",
               "liste": ("Makaleler", "/makaleler.html"), "geri": "← Tüm Makaleler", "schema": "Article", "etiket": ""},
    "dilekce": {"dizin": "dilekce", "sablon": "dilekce/durusma-gununun-one-alinmasi-dilekcesi.html",
                "liste": ("Dilekçe Örnekleri", "/dilekce.html"), "geri": "← Tüm Dilekçe Örnekleri", "schema": "Article",
                "etiket": " · Dilekçe Örneği"},
}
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


def denetle(t, planlanan=()):
    for alan in ["id", "baslik", "seo_baslik", "aciklama", "kategori", "tarih",
                 "ozet", "kisa_cevap", "bolumler", "kaynaklar"]:
        if not t.get(alan):
            hata("Eksik alan: " + alan)
    if not re.fullmatch(r"[a-z0-9-]+", t["id"]):
        hata("id yalnızca küçük harf, rakam ve tire içermeli")
    t.setdefault("tur", "haber")
    if t["tur"] not in TURLER:
        hata("tur haber, makale veya dilekce olmalı")
    if t["tur"] == "dilekce":
        for alan in ["nereye", "sure", "dilekce_metni"]:
            if not t.get(alan):
                hata("Dilekçe için eksik alan: " + alan)
    if os.path.exists(os.path.join(KOK, TURLER[t["tur"]]["dizin"], t["id"] + ".html")):
        hata("Bu id ile sayfa zaten var: " + t["id"])
    if len(t["seo_baslik"]) > 60:
        hata("seo_baslik 60 karakteri aşıyor (%d)" % len(t["seo_baslik"]))
    if not 110 <= len(t["aciklama"]) <= 160:
        hata("aciklama 110-160 karakter olmalı (%d)" % len(t["aciklama"]))
    if len(t["kaynaklar"]) < 2:
        hata("En az 2 kaynak gerekli (tercihen Resmî Gazete, mevzuat.gov.tr, Yargıtay, AYM, bakanlık)")
    tum = " ".join([t["baslik"], t["seo_baslik"], t["aciklama"], t["ozet"], t["kisa_cevap"]]
                   + [b["baslik"] + " " + " ".join(b["paragraflar"]) for b in t["bolumler"]]
                   + [s["soru"] + " " + s["cevap"] for s in t.get("sss", [])]
                   + [t.get("dilekce_metni", ""), t.get("nereye", ""), t.get("sure", "")])
    kucuk = duz_metin(tum).replace("İ", "i").lower()
    bulunan = [p for p in YASAKLI if re.search(p, kucuk)]
    if bulunan:
        hata("Reklam yasağına aykırı olabilecek ifadeler: " + ", ".join(bulunan))
    kelime = len(duz_metin(tum).split())
    if kelime < MIN_KELIME:
        hata("İçerik çok kısa (%d kelime, en az %d)" % (kelime, MIN_KELIME))
    for href in re.findall(r'href="(/[^"#]*)', tum) + [i["url"] for i in t.get("ilgili", [])]:
        yol = href.lstrip("/") or "index.html"
        if yol in planlanan:
            continue
        if not os.path.exists(os.path.join(KOK, yol)):
            hata("Kırık iç bağlantı: " + href)
        hedef = open(os.path.join(KOK, yol), encoding="utf-8", errors="ignore").read()
        if 'http-equiv="refresh"' in hedef or re.search(r'name="robots" content="[^"]*noindex', hedef):
            hata("Bağlantı yönlendirme/noindex sayfasına gidiyor, asıl sayfaya bağlantı verin: " + href)
    return kelime


def sayfa_uret(t):
    tur = TURLER[t["tur"]]
    sablon = open(os.path.join(KOK, tur["sablon"]), encoding="utf-8").read()
    url = "%s/%s/%s.html" % (SITE, tur["dizin"], t["id"])
    liste_ad, liste_url = tur["liste"]
    e = lambda s: html.escape(s, quote=True)
    gorsel = t.get("gorsel") or VARSAYILAN_GORSEL
    tarih_tr = tr_tarih(t["tarih"])

    # --- HEAD ---
    css_bas = sablon.index('  <link rel="preconnect"')
    css_son = min(i for i in (sablon.find('<meta property="article:'), sablon.find('<script type="application/ld+json"')) if i != -1)
    css_son = sablon.rfind("\n", 0, css_son) + 1
    ek_css_bas = sablon.index('<style id="tema-kitap">')
    ek_css_son = sablon.index("</head>")
    ek_css = sablon[ek_css_bas:ek_css_son]
    ek_css += ("<style id=\"bilgi-notu\">.bilgi-notu{margin-top:3rem;padding:1.4rem 1.6rem;border-top:1px solid rgba(184,148,63,.55);"
               "font-size:.95rem;line-height:1.7;color:#4a1010}.sss h3{font-family:'Cormorant Garamond',serif;font-size:1.25rem;"
               "color:#6b1a1a;margin:1.4rem 0 .4rem}</style>\n")
    gtag = sablon[sablon.index("<!-- Google tag"):sablon.index("  <meta charset")]
    ikon = sablon[sablon.index("<head>") + 6:sablon.index("<!-- Google tag")]

    article_ld = {
        "@context": "https://schema.org", "@type": tur["schema"],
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
        {"@type": "ListItem", "position": 2, "name": liste_ad, "item": SITE + liste_url},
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
    yazar_metni = {"haber": "İstanbul Barosu'na kayıtlı avukat. Bu yazı, güncel bir hukuki gelişmeyi kamuoyunu bilgilendirmek amacıyla, birincil kaynaklara dayanarak özetler.",
                   "makale": "İstanbul Barosu'na kayıtlı avukat. Bu rehber, yürürlükteki mevzuat ve yargı kararları esas alınarak genel bilgilendirme amacıyla hazırlanmıştır.",
                   "dilekce": "İstanbul Barosu'na kayıtlı avukat. Bu dilekçe örneği, yürürlükteki mevzuata göre genel bilgilendirme amacıyla hazırlanmıştır."}[t["tur"]]
    kapak = ""
    if t["tur"] == "haber" or t.get("gorsel"):
        kapak = '    <img class="haber-kapak" src="%s" alt="%s" width="800" height="420" loading="eager" fetchpriority="high">\n' % (e(gorsel), e(t["baslik"]))
    dilekce_blok = ""
    if t["tur"] == "dilekce":
        dilekce_blok = ('</div>\n<div class="dlk-bilgi"><div><strong>Nereye verilir?</strong>%s</div><div><strong>Süre</strong>%s</div></div>\n'
                        '<div class="dlk-butonlar"><button type="button" onclick="dlkWord(\'%s\')">⬇ Word olarak indir</button>'
                        '<button type="button" onclick="dlkKopyala(this)">Metni kopyala</button></div>\n'
                        '<div class="dlk-metin" id="dlk-metin">%s\n\n⚠️ Bu dilekçe örnek amaçlıdır. Her dosya kendi özelliklerine göre değerlendirilmelidir.</div>\n'
                        '<div class="icerik dlk-ipucu">\n') % (t["nereye"], t["sure"], t["id"], e(t["dilekce_metni"]))

    body = f"""{nav}  <div class="makale-hero">
    <div class="makale-hero-inner">
      <a href="{liste_url}" class="geri-link">{tur['geri']}</a>
      <div class="breadcrumb"><a href="/">Ana Sayfa</a> › <a href="{liste_url}">{liste_ad}</a> › {e(t['kategori'])}</div>
      <div class="makale-kategori-tag">{e(t['kategori'])}{tur['etiket']}</div>
      <h1 class="makale-baslik-buyuk">{e(t['baslik'])}</h1>
      <p class="makale-meta">Av. Levent Mutlu · <time datetime="{t['tarih']}">{tarih_tr}</time></p>
    </div>
  </div>

  <article class="makale-govde" id="makale-govde">
{kapak}    <div class="ozet">{e(t['ozet'])}</div>
    <div class="icerik">
<div class="kisa-cevap" style="border-left:4px solid #b8860b;background:rgba(184,134,11,.08);padding:14px 18px;margin:0 0 22px;border-radius:6px"><strong>Kısa cevap:</strong> {t['kisa_cevap']}</div>

{dilekce_blok}<details class="toc" open><summary>İçindekiler</summary><ol>{''.join(toc)}</ol></details>
{chr(10).join(govde)}
    </div>
    <section class="kaynakca"><h3>Kaynakça ve mevzuat</h3><ul>{kaynak_li}</ul><p>Bu yazı <strong>{tarih_tr}</strong> tarihindeki mevzuat ve kamuya açık bilgilere göre hazırlanmıştır. {e(t.get('kaynak_metni', ''))}</p></section>
    <div class="paylas">Paylaş: <a href="https://wa.me/?text={paylas}" target="_blank" rel="noopener">WhatsApp</a> · <a href="https://x.com/intent/post?text={paylas}" target="_blank" rel="noopener">X</a></div>
    <div class="yazar-kutu">
      <img src="/foto.jpg" alt="Av. Levent Mutlu" width="88" height="88" loading="lazy">
      <div>
        <h3>Yazar: Av. Levent Mutlu</h3>
        <p>{yazar_metni}</p>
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


def _ekle_once(yol, isaret, parca):
    s = open(yol, encoding="utf-8").read()
    i = s.find(isaret)
    if i == -1:
        print("UYARI: %s içinde '%s' bulunamadı, liste kartı eklenmedi" % (yol, isaret))
        return
    open(yol, "w", encoding="utf-8").write(s[:i] + parca + s[i:])


def _json_basa(yol, kayit):
    veri = json.load(open(yol, encoding="utf-8"))
    veri.insert(0, kayit)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)


def _llms(baslik_satiri, satir):
    yol = os.path.join(KOK, "llms.txt")
    s = open(yol, encoding="utf-8").read()
    for ayr in ("\n\n", "\n"):
        if baslik_satiri + ayr in s:
            s = s.replace(baslik_satiri + ayr, baslik_satiri + ayr + satir, 1)
            break
    open(yol, "w", encoding="utf-8").write(s)


def listelere_ekle(t):
    e = html.escape
    tarih_tr = tr_tarih(t["tarih"])
    tur = TURLER[t["tur"]]
    url = "%s/%s/%s.html" % (SITE, tur["dizin"], t["id"])
    duz = "\n\n".join(duz_metin(" ".join(b["paragraflar"])) for b in t["bolumler"])

    if t["tur"] == "haber":
        _json_basa(os.path.join(KOK, "haberler.json"), {
            "id": t["id"], "baslik": t["baslik"], "tarih": tarih_tr, "kategori": t["kategori"],
            "kaynak": "Av. Levent Mutlu", "gorsel": t.get("gorsel") or VARSAYILAN_GORSEL,
            "link": t["kaynaklar"][0]["url"], "ozet": t["ozet"], "icerik": duz})
        _ekle_once(os.path.join(KOK, "haberler.html"), '<div class="haber-kart">',
                   '<div class="haber-kart"><div class="haber-kart-ust"><div class="haber-tarih-col">%s</div><div class="haber-icerik">'
                   '<span class="haber-kategori">%s</span><a class="haber-baslik" href="/haber/%s.html" style="text-decoration:none;display:block;">%s</a>'
                   '<p class="haber-ozet">%s</p><span class="haber-kaynak">Kaynak: %s</span></div></div></div>\n'
                   % (tarih_tr, e(t["kategori"]), t["id"], e(t["baslik"]), e(t["ozet"]), e(t["kaynaklar"][0]["ad"])))
        _llms("## Güncel Haberler", "- [%s](%s) (%s)\n" % (t["baslik"], url, tarih_tr))

    elif t["tur"] == "makale":
        _json_basa(os.path.join(KOK, "makaleler.json"), {
            "id": t["id"], "baslik": t["baslik"], "seo_baslik": t["seo_baslik"], "tarih": tarih_tr,
            "kategori": t["kategori"], "ozet": t["ozet"], "seo_ozet": t["aciklama"], "icerik": duz, "kontrol": t["tarih"]})
        _ekle_once(os.path.join(KOK, "makaleler.html"), '<div class="makale-kart">',
                   '<div class="makale-kart"><div class="makale-tarih-col">%s</div><div class="makale-icerik"><span class="makale-kategori">%s</span>'
                   '<a class="makale-baslik" href="/makale/%s.html">%s</a><p class="makale-ozet">%s</p>'
                   '<a class="makale-devam" href="/makale/%s.html">Devamını Oku →</a></div></div>\n'
                   % (tarih_tr, e(t["kategori"]), t["id"], e(t["baslik"]), e(t["ozet"]), t["id"]))
        _llms("## Rehberler (Makaleler)", "- [%s](%s): %s\n" % (t["baslik"], url, t["aciklama"]))
        yol = os.path.join(KOK, "llms-full.txt")
        s = open(yol, encoding="utf-8").read()
        i = s.find("\n## ")
        if i != -1:
            s = s[:i] + "\n## %s\nKaynak: %s (son kontrol: %s)\n\n%s\n" % (t["seo_baslik"], url, t["tarih"], duz_metin(t["kisa_cevap"])) + s[i:]
            open(yol, "w", encoding="utf-8").write(s)

    else:
        _json_basa(os.path.join(KOK, "dilekceler.json"), {
            "id": t["id"], "baslik": t["baslik"], "kategori": t["kategori"], "aciklama": t["ozet"], "icerik": t["dilekce_metni"]})
        dosya = os.path.join(KOK, "dilekce.html")
        grup = '<h2 class="dlk-grup">%s Dilekçeleri</h2>\n' % t["kategori"]
        kart = ('<a class="dilekce-kart dlk-link" id="%s" href="/dilekce/%s.html" data-ara="%s"><div class="dilekce-baslik-row">'
                '<div class="dilekce-baslik-sol"><span class="dilekce-kategori">%s</span><div class="dilekce-baslik">%s</div>'
                '<div class="dilekce-aciklama">%s</div></div><span class="dilekce-toggle">→</span></div></a>\n'
                % (t["id"], t["id"], e((t["baslik"] + " " + t["ozet"]).replace("İ", "i").lower()), e(t["kategori"]), e(t["baslik"]), e(t["ozet"])))
        s = open(dosya, encoding="utf-8").read()
        if grup in s:
            i = s.index(grup) + len(grup)
            open(dosya, "w", encoding="utf-8").write(s[:i] + kart + s[i:])
        else:
            _ekle_once(dosya, '<h2 class="dlk-grup">', grup + kart)
        _llms("## Dilekçe Örnekleri", "- [%s](%s): %s\n" % (t["baslik"], url, t["ozet"]))


def main():
    if len(sys.argv) < 2:
        hata("Kullanım: python3 tools/yeni_icerik.py <taslak.json> [<taslak2.json> ...]")
    taslaklar = [json.load(open(y, encoding="utf-8")) for y in sys.argv[1:]]
    planlanan = {"%s/%s.html" % (TURLER[t.get("tur", "haber")]["dizin"], t["id"]) for t in taslaklar}
    kelimeler = [denetle(t, planlanan) for t in taslaklar]   # önce hepsi denetlenir, sonra yazılır
    for t, kelime in zip(taslaklar, kelimeler):
        with open(os.path.join(KOK, TURLER[t["tur"]]["dizin"], t["id"] + ".html"), "w", encoding="utf-8") as f:
            f.write(sayfa_uret(t))
        listelere_ekle(t)
        print("Yayına hazır: %s/%s.html (%d kelime)" % (TURLER[t["tur"]]["dizin"], t["id"], kelime))
    subprocess.check_call([sys.executable, os.path.join(KOK, "tools", "seo_bakim.py")])


if __name__ == "__main__":
    main()
