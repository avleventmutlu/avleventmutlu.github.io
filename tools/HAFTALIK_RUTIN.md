# Haftalık Bilgilendirici İçerik Rutini

Bu dosya, her hafta otomatik çalışan içerik görevinin uyduğu kuralları tanımlar.
İnsan editör de aynı kurallarla çalışabilir.

## 1. Konu seçimi (o haftanın gündemi)

- Son 7 günde Türkiye'de en çok konuşulan **hukuki** gelişmelerden 1–2 tanesini seç:
  Resmî Gazete'de yayımlanan kanun/yönetmelik, AYM iptal kararları, basına yansıyan
  Yargıtay/Danıştay kararları, TÜİK verisine bağlı oranlar (kira artışı vb.),
  yargı paketleri, dolandırıcılık uyarıları.
- Sitede aynı konu zaten varsa yeni sayfa açma (anahtar kelime yamyamlığı);
  `grep -ril "<anahtar kelime>" haber makale` ile kontrol et.
- Haftada en fazla 2 yazı. Google'ın ölçekli içerik (scaled content abuse) politikası
  nedeniyle nicelik değil özgün değer önemlidir.

## 2. Google çekirdek güncellemeleri (Mart, Mayıs, Kasım 2026) ile uyum

- **İnsan odaklı içerik:** Okurun gerçek sorusunu ilk paragrafta yanıtla (`kisa_cevap`).
- **E-E-A-T:** Yazar kutusu, yayın ve gözden geçirme tarihi, birincil kaynaklar
  (resmigazete.gov.tr, mevzuat.gov.tr, Yargıtay/AYM karar arama, bakanlık duyuruları).
  Basın haberine dayanıyorsa “haberlere göre” diye açıkça belirt; karar no. yoksa bunu yaz.
- **Uydurma yok:** Doğrulanamayan tarih, rakam, esas/karar numarası yazma.
- **Özgün katkı:** Haberi kopyalama; mevzuat çerçevesi, kimleri etkilediği ve
  izlenebilecek yollar gibi kendi değerlendirmeni ekle. En az 600 kelime.
- **İç bağlantı:** Sitedeki ilgili 2–4 rehbere bağlantı ver (araç kırık bağlantıyı engeller).
- **Teknik:** seo_baslik ≤ 60, açıklama 110–160 karakter; şema (NewsArticle,
  BreadcrumbList), canonical, sitemap otomatik üretilir.

## 3. Avukatlık reklam yasağı (zorunlu)

Avukatlık Kanunu m.55, TBB Meslek Kuralları ve TBB Reklam Yasağı Yönetmeliği uyarınca:

- Yalnızca **bilgilendirme**; iş elde etmeye yönelik çağrı yok.
- Yasak: “en iyi / en başarılı / uzman avukat / lider / garantili / kesin sonuç”,
  başarı oranı, kazanılan dava övgüsü, müvekkil yorumu, ücret, indirim,
  “ücretsiz danışma”, “hemen arayın / randevu alın” gibi ifadeler.
- Başka avukat/bürolarla karşılaştırma yapılmaz; dava sonucu vaat edilmez.
- Her yazının sonunda “genel bilgilendirme, hukuki danışmanlık değildir” notu bulunur
  (araç otomatik ekler). `tools/yeni_icerik.py` yasaklı ifade bulursa yayını durdurur.

## 4. Yayın adımları

```bash
# 1) Taslak oluştur: icerik-taslak/YYYY-AA-GG-konu.json (örnek: mevcut taslaklar)
python3 tools/yeni_icerik.py icerik-taslak/YYYY-AA-GG-konu.json
# 2) Genel SEO bakımı (sitemap, meta tutarlılığı) — yeni_icerik.py zaten çalıştırır
python3 tools/seo_bakim.py
# 3) Commit ve main dalına push → GitHub Pages birkaç dakikada yayına alır
```
