#!/usr/bin/env python3
"""Eski sayfalardaki iş elde etmeye yönelik (reklam yasağına aykırı olabilecek)
çağrı ifadelerini tarafsız bilgilendirme diline çevirir. İdempotent."""
import glob, os, re
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BILGI = "Bu içerik genel bilgilendirme amaçlıdır; somut durumunuz için bir avukattan bilgi almanız önerilir."
DEGIS = [
    ("📞 Randevu Alın", "📞 İletişim"),
    ("📞 Hemen Arayın", "📞 İletişim"),
    ("📞 0545 959 48 45 — Bilgi ve Randevu", "📞 İletişim: 0545 959 48 45"),
    ('class="ok-baslik">Bu konuda hukuki destek almak ister misiniz?</p>', 'class="ok-baslik">Hukuki süreçte nelere dikkat edilmeli?</p>'),
    ("<p>Bu konuda hukuki destek almak ister misiniz?</p>", "<p>" + BILGI + "</p>"),
    ("Dilekçenizin dosyanıza uygun hazırlanmasını mı istiyorsunuz?", "Dilekçe örnekleri genel niteliktedir; dosyanıza uygunluğu ayrıca değerlendirilmelidir."),
    ("Bu gelişme dosyanızı etkiliyor mu? Hukuki destek almak için bize ulaşın.", "Bu haber genel bilgilendirme amaçlıdır; gelişmenin somut durumunuza etkisi ayrıca değerlendirilmelidir."),
    ("Dosyanızda bu karar emsal olarak kullanılabilir mi? Birlikte değerlendirelim.", "Emsal kararların somut dosyaya etkisi, olayın koşullarına göre ayrıca değerlendirilmelidir."),
    ("Hesaplama sonucu dosyanız için bağlayıcı değildir. Kesin değerlendirme için bize ulaşın.", "Hesaplama sonucu bilgilendirme amaçlıdır ve bağlayıcı değildir."),
    ("Durumunuzla ilgili hukuki destek almak isterseniz bilgi ve randevu için:", "İletişim:"),
    ("Bilgi ve randevu için:", "İletişim:"),
    ("Durumunuzun ayrıntılarına göre izlenecek yolu birlikte değerlendirebiliriz.", "İzlenecek yol, durumunuzun ayrıntılarına göre değişir."),
    ("Süreler kaçmadan haklarınızı değerlendirelim.", "Sürelerin kaçırılmaması önemlidir."),
    ("Süre kaçmadan belgelerinizi inceleyelim.", "Sürelerin kaçırılmaması önemlidir."),
    (" Dosyanızı birlikte değerlendirebiliriz.", ""),
    (" Durumunuzu birlikte değerlendirebiliriz.", ""),
    ("Sorunuzu bırakın, avukatlarımız en kısa sürede yanıtlasın. Size en kısa sürede dönüş yapalım.", "Sayfadaki konuyla ilgili sorunuzu iletebilirsiniz."),
    ("✓ Sorunuz alındı! En kısa sürede sizi arayacağız.", "✓ Sorunuz iletildi. Teşekkür ederiz."),
    ("✓ Talebiniz alındı! En kısa sürede sizi arayacağız.", "✓ Talebiniz iletildi. Teşekkür ederiz."),
    ("Beylikdüzü&#x27;ndeki müvekkillerimiz randevu alarak büroya kısa sürede ulaşabilir. ", ""),
    ("Esenyurt&#x27;taki müvekkillerimiz büromuza kısa sürede ulaşabilir. Gözaltı ve ifade gibi acil durumlarda ilçedeki kolluk birimlerine hızla gidebiliyoruz.", ""),
    ("Davanızı değerlendirmek ve size en uygun hukuki yolu belirlemek için ofisimizde yüz yüze görüşme randevusu alabilirsiniz.", "Görüşmeler büroda, önceden randevu ile yapılır."),
    (" Randevu almak için bizi arayabilirsiniz.", ""),
    ("Hukuki <em>danışmanlık</em> için bize ulaşın", "İletişim <em>bilgileri</em>"),
    (" Size uygulanan işlemi birlikte değerlendirebiliriz.", ""),
    ("Eksik belge olsa dahi görüşmeye gelebilirsiniz, birlikte değerlendiririz", "Eksik belge olması görüşmeye engel değildir"),
    ("Görüşme için 0545 959 48 45 numaralı hattan randevu alabilirsiniz", "Görüşmeler randevu ile yapılır; iletişim numarası 0545 959 48 45"),
    ('class="hero-cta hero-cta-ana">Randevu Alın</a>', 'class="hero-cta hero-cta-ana">İletişim</a>'),
    ("Değerlendirme İçin Bize Ulaşın →", "Gönder →"),
    ("Hukuki <em>danışmanlık</em> için<br>bize ulaşın.", "İletişim <em>bilgileri</em>"),
    ("Durumunuzu kısaca açıklayın, size en kısa sürede dönüş yapalım...", "Konuyu kısaca yazınız..."),
    ("Hangi duruşmada bizzat bulunmanız gerektiğini dosyanıza göre birlikte değerlendiririz.", "Hangi duruşmada bizzat bulunmak gerektiği dosyanın özelliklerine göre değişir."),
    ("Yüz yüze görüşme için randevu alınız", "Görüşmeler randevu ile yapılır"),
    ("<p>Dosyanızı birlikte değerlendirmek için randevu alabilirsiniz.</p>", "<p>" + BILGI + "</p>"),
]
DESEN = [
    (re.compile(r"<p>[^<]{0,40} yaşıyor ya da çalışıyorsanız, davanızı değerlendirmek için bizi arayın\.</p>"),
     "<p>Büronun adres ve iletişim bilgileri aşağıda yer almaktadır. Görüşmeler randevu ile yapılır.</p>"),
    (re.compile(r"<p>[^<]{0,40} (?:dosyanızı|sürecinizi|uyuşmazlığınızı) birlikte değerlendirmek için randevu alabilirsiniz\.</p>"), "<p>" + BILGI + "</p>"),
    (re.compile(r" ((?:İfade vermeden|İfadeye gitmeden) önce) [^.<]*birlikte değerlendirebiliriz\."), r" \1 bir avukattan bilgi almanız önerilir."),
]
n = 0
for yol in glob.glob("*.html") + glob.glob("*/*.html") + ["asistan.js"]:
    s = open(yol, encoding="utf-8").read(); e = s
    for a, b in DEGIS: s = s.replace(a, b)
    for d, b in DESEN: s = d.sub(b, s)
    if yol in ("asistan.js", "makaleler.html"): s = s.replace("a.textContent = 'Randevu Al';", "a.textContent = 'İletişim';")
    if s != e:
        open(yol, "w", encoding="utf-8").write(s); n += 1
print("Güncellenen dosya:", n)
