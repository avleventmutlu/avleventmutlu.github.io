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
- Ayrıca her hafta **1 kalıcı içerik** (makale veya dilekçe) ekle: insanların hukuki
  sorunla karşılaştığında aradığı, sitede henüz sayfası olmayan bir konu seç
  (ör. "… ne yapmalıyım", "… dilekçesi", "… itiraz", "… cezası"). Varsa makale ile
  ilgili dilekçeyi birlikte yayınla ve birbirine bağla.
- Taslaktaki `tur` alanı: `haber`, `makale` veya `dilekce`. Dilekçede ek olarak
  `nereye`, `sure`, `dilekce_metni` alanları zorunludur (örnek: `icerik-taslak/` klasörü).
- Haftada en fazla 3 içerik. Google'ın ölçekli içerik (scaled content abuse) politikası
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
python3 tools/yeni_icerik.py icerik-taslak/YYYY-AA-GG-konu.json [diğer-taslaklar.json ...]
# Birbirine bağlantı veren taslaklar aynı komutta verilmelidir.
# 2) Genel SEO bakımı (sitemap, meta tutarlılığı) — yeni_icerik.py zaten çalıştırır
python3 tools/seo_bakim.py
# 3) Commit ve main dalına push → GitHub Pages birkaç dakikada yayına alır
# 4) Canlı kontrol: yayınlanan sayfaların sitede güncel olduğunu doğrula
python3 tools/canli_kontrol.py
```

## 5. Search Console verisinin içerik rutinine bağlanması

- Pazartesi 08:57 **Haftalık SEO raporu** (site sahibinin bilgisayarında, Search Console /
  Bing / GA'yı tarayıcıdan okur) raporu gönderdikten sonra içerik rutinini
  (`trig_01HvNCy3Q9zMXQjgeTE5Zz13`) `fire_trigger` ile tetikler ve `text` alanına şu listeyi ekler:

```
SEARCH CONSOLE FIRSATLARI (hafta: YYYY-AA-GG)
Hızlı yazı fırsatları: sorgu | gösterim | pozisyon | önerilen başlık
İyileştirilecek sayfalar: sayfa URL'si | sorgu | gösterim | TO | pozisyon
```

- İçerik rutini bu listeyi görürse kalıcı içerik konusunu buradan seçer; sayfa zaten
  varsa en fazla 2 sayfanın title/description/ilk paragrafını iyileştirir.
- Bilgisayar kapalıysa içerik rutini 10:17'de kendi başına (web araştırmasıyla) çalışır.
  Aynı hafta iki kez yayın yapılmaz: commit başlığındaki `[haftalik-icerik]` etiketi kontrol edilir.

## 6. Konu seçimi: müvekkil potansiyeli analizi

Reklam yasağı yazının **metnini** bağlar; konu seçimi ise hukuki sorunu olan kişinin
gerçekten aradığı konulara odaklanabilir. Her aday konu için aşağıdaki puanlamayı yap
(her ölçüt 0–3) ve en yüksek toplamı alan konuları seç:

| Ölçüt | 3 puan | 0 puan |
|---|---|---|
| Arama niyeti | Sorun yaşayan kişi arıyor ("… ne yapmalıyım", "… itiraz", "… dilekçesi", "… cezası ne kadar") | Merak/akademik ("… tarihçesi") |
| Avukat ihtiyacı | Dava, savunma, icra veya karmaşık usul gerektiriyor | Kişinin tek başına çözebileceği basit işlem |
| Süre ve aciliyet | Kısa hak düşürücü süre var (ödeme emrine 7 gün, ifade çağrısı, gözaltı, işe iade 1 ay, mirasın reddi 3 ay, itiraz süreleri) | Süre baskısı yok |
| Uyuşmazlık değeri | Özgürlük, velayet, tazminat, kıdem, miras, taşınmaz gibi yüksek değer | Düşük değerli, tek seferlik |
| Büro alanı ve bölge | Ceza, aile, iş, icra, miras, gayrimenkul, tüketici; İstanbul Avrupa yakasında sık görülen sorunlar | Büronun çalışmadığı alan |
| Sitede boşluk | Konu sitede yok; zayıf kategoriler (aile, iş, miras, gayrimenkul, icra, tüketici) | Benzer sayfa zaten var (yamyamlık) |
| Kanıt | Search Console'da gösterimi var veya GA'da iletişim tıklaması getiren sayfalarla aynı küme | Hiç talep sinyali yok |

- Talep sinyalini WebSearch ile doğrula: "insanlar ayrıca soruyor" soruları, forumlarda
  (ör. şikâyet ve soru-cevap siteleri) sık sorulan sorular, haberlerde etkilenen kişi sayısı.
- Gündem haberinde de aynı ölçütü kullan: yalnızca çok konuşulan değil, **okurun hakkını
  kullanmak için harekete geçmesi gereken** gelişmeleri seç (yeni süre, yeni hak, yeni ceza,
  itiraz imkânı, toplu mağduriyet).
- Makale ile aynı konunun dilekçesini birlikte yayınla ve birbirine bağla; dilekçe sayfaları
  harekete geçmek üzere olan kişiyi karşılar.
- Aday havuzuna önce `tools/KONU_HAVUZU.md` listesini al; yayımlanan konuyu orada `[x]` ile işaretle ve yeni güçlü adayları listeye ekle.
- Puanlama tablosunu rutin özetinde göster (aday konular, puanlar, seçilenler ve gerekçe).
- **Metin yine yalnızca bilgilendiricidir:** "bize ulaşın", "hemen arayın", başarı vaadi,
  ücret bilgisi yazılmaz; `yeni_icerik.py` denetimi aynen uygulanır.
