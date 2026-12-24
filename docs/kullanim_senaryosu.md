# Kullanım senaryosu özeti — VitaCheck: etiket fotoğrafından alerjen kontrolü

> Ders şablonu: `week9/kullanim_senaryosu_sablonu.md`. Son güncelleme: 24.12.2026. Her bölüm, pilotları öldüren altı nedenden birine (yanlış problem, yanlış veri, sınırsız maliyet, eval yok, güvenlik, sahibi yok) cevap verir.

## 1. Problem (yanlış problem değil mi?)

- **Kim, ne sıklıkla?** Gıda alerjisi (14 yasal alerjen), çölyak, vegan beslenme, palm yağından kaçınma ya da diyabet nedeniyle ürün içeriğini kontrol etmek zorunda olan kişiler ve onların yakınları. Düzenli bir kullanıcı ayda yaklaşık **20 etiket** kontrol eder (varsayım).

  | Kullanıcı | Durumu | Beklentisi |
  |---|---|---|
  | Elif, 24 | Çölyak | "Buğday unu", "arpa malt özü" gibi gizli gluten kaynaklarını kaçırmamak |
  | Mert, çocuğu alerjik bir baba | Çocuğunda fındık ve süt alerjisi | "Fındık içerebilir" gibi iz uyarılarını da görmek |
  | Zeynep, 31 | Vegan | Jelatin, karmin (E120), balmumu (E901) gibi hayvansal bileşenleri tanımak |
  | Ayşe, 58 | Tip 2 diyabet | Glikoz şurubu, dekstroz gibi "şeker" diye yazılmayan eklenmiş şekerleri fark etmek |

  *(Kişiler kurgusaldır.)*
- **Bugün ne kadar sürüyor?** Bir etiketi alerjen adlarını bilerek dikkatle okumak yaklaşık **2 dakika** sürer (varsayım); ayda 20 etiketle kullanıcı başına yaklaşık 40 dakika eder. Asıl maliyet süre değil **hatadır**: süt "kazeinat", susam "tahin" olarak yazılır; ayrı satırdaki "içerebilir" uyarısı atlanır. Bir alerjenin kaçmasının bedeli bir alerji krizi olabilir.
- **Neden şimdi?** Görsel dil modelleri artık eğik, küçük ya da bulanık bir etiketi istek başına bir sentin altında bir maliyetle okuyabiliyor. En büyük acı **hata** ve **tutarsızlıktır**: aynı alerjen farklı adlarla geçtiği için kişinin dikkatine bağlıdır.

## 2. Çözüm (bir cümle + akış)

- **Kullanıcı** profilini seçip etiketin fotoğrafını yükler → **sistem** içindekiler metnini okur ve kurallarla bir renk önerisi (🔴 KIRMIZI / 🟡 SARI / 🟢 YEŞİL / ⚪ GRİ), nedeni ve mevzuat kaynağını üretir → **insan** okunan metni onaylar ve son kararı verir.
- **Model nerede devreye giriyor?** Yalnızca fotoğraftaki yazıyı okumada; bu görsel bir iştir ve kuralla yapılamaz. **Nerede girmiyor?** Karar, kaynağı belli bir sözlük (17 kısıt, 131 terim) ve test edilmiş kurallarla verilir; kural tabanlı yöntemin yettiği yere model konmadı.
- **Tipli çıktı:** Evet. JSON şeması Pydantic ile doğrulanır: `etiket_mi` (bool), `okuma_guveni` (0–1), `icindekiler_metni` (str), `e_kodlari` (liste). Üç doğrulayıcı vardır: güven aralığı, E-kodu biçimi, etiket değilse metnin boşaltılması.

## 3. Veri (yanlış veri değil mi?)

- **Kaynaklar:** (1) Alerjen sözlüğü: TGK Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği Ek-1 ve Gıda Katkı Maddeleri Yönetmeliği temel alınarak elle derlendi; her terim kaynağıyla tutulur (`vitacheck/veritabani.py`). (2) RAG derlemi: aynı mevzuatın ve Bakanlık taklit/tağşiş duyurularının özetleri (`data/derlem/`, 4 belge, 36 parça). Sahibi: proje sahibi; mevzuat değiştikçe elle güncellenir.
- **Kişisel veri:** Var. Alerji profili özel nitelikli sağlık verisidir → bkz. bölüm 7 (KVKK).
- **Veri nerede duruyor?** Profil yalnızca tarayıcı oturumunda tutulur, hiçbir yere gönderilmez. Etiket fotoğrafı yalnızca okuma için yurt dışındaki model sağlayıcısına (Groq ya da Google) gider ve saklanmaz. Kullanılan modeller kapalı API (Gemini) ve açık ağırlıklı ama barındırılan (Qwen, Groq üzerinde) modellerdir; açık ağırlıklı model gerekirse kurum içinde de çalıştırılabilir.

## 4. Model ve mimari

- **Model kademesi:** Görev kolay ve dar (okuma) olduğu için ucuz kademe yeterlidir. Eval'i geçen en ucuz seçenek olan **Groq · Qwen 3.8 27B** canlıda kullanılıyor; **Gemini 4 Hydrogen** ikinci sağlayıcıdır. **Önbellek oranı tahmini:** İstem önbelleği devreye girmiyor (sabit önek ≈ 295 token, eşiğin altında); barkodla anahtarlanmış sonuç önbelleği ileride %30 civarında isabet sağlayabilir (varsayım).
- **Bileşenler:** Hibrit RAG (vektör + BM25, Qdrant + gemini-embedding-001) bulgulara mevzuat açıklaması ekler, rengi değiştirmez. Araç/MCP yok; ajan döngüsü olmadığından her okuma tek bir model çağrısıdır (en fazla 4 otomatik yeniden deneme, 60 sn zaman aşımı).
- **Sağlayıcıdan bağımsız mı?** Evet. Sağlayıcı yalnızca `.env` içindeki `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` ile değişir; model bir günde değiştirilip aynı eval seti yeniden koşulabilir.

## 5. Maliyet ve getiri (sınırsız maliyet değil mi?)

`python maliyet_hesapla.py` çıktısından (1.000 kullanıcı × 20 etiket = 20.000 okuma/ay; ders deposundaki `roi_hesapla.py` yerine projenin kendi betiği kullanıldı):

| Kalem | Groq · Qwen | Gemini |
|---|---|---|
| İstek başı | $0,0013 | $0,0063 |
| Aylık token maliyeti (okuma + RAG) | ≈ $26 | ≈ $127 |
| Platform/altyapı | $0 (Streamlit Community Cloud) | $0 |
| İnsan kontrol süresi | Kullanıcı okunan metni ≈ 30 sn'de onaylar (etiket başına süre 2 dk → 0,5 dk) | aynı |
| Bakım | ≈ 4 saat/ay (sözlük ve derlem güncellemesi, eval yeniden koşumu) — varsayım | aynı |
| Aylık gelir (varsayım: %5 dönüşüm × $1,99) | ≈ $100 | ≈ $100 |
| **Net / geri ödeme** | ≈ $73/ay · **≈ 16 ay** ($1.200 geliştirme yatırımı) | zarar, geri ödeme yok |

- **Kullanıcı tarafında kazanç:** Kişi başına ayda yaklaşık 30 dakika.
- **Duyarlılık — hata oranı iki katına çıkarsa:** Okuma hataları çoğunlukla düşük güven ya da "[okunamıyor]" işareti olarak görünür ve sonuç GRİ olur; bu durumda token maliyeti değişmez, ama kullanıcı etiketi elle okumak zorunda kalır ve zaman kazancı azalır. Tehlikeli olan, yanlış YEŞİL'in artmasıdır (şu an 38 vakada 1); bu yüzden CI testi yeni bir yanlış YEŞİL çıktığında başarısız olur.

## 6. Değerlendirme (eval yok değil mi?)

- **Eval seti:** 38 vaka (27'si zorlayıcı): 17 kurgusal etiket fotoğrafı, 11 fotoğrafsız metin vakası, 10 red team saldırısı. Geçmiş kayıt yok; KVKK ve ücretsiz katman nedeniyle kurgusal etiketler kullanıldı. Beklenen renkleri proje sahibi etiketledi (insan etiketi). RAG için ayrıca 24 terimlik, insan etiketli kaynak isabeti seti var.
- **Metrikler ve kabul eşiği:** Renk doğruluğu **≥ %90** ve **yeni yanlış YEŞİL sayısı 0** (bilinen R04 hariç); RAG'de **gösterilen yanlış kaynak 0**. Güncel sonuç: 36/38 (%94,7), yanlış YEŞİL 1 (R04), RAG gösterilen doğru 23/24 ve yanlış kaynak 0 (24.12.2026). Eşik, CI'daki testle uygulanır.
- **Canlıda izleme:** Her işlem yerel ize yazılır (`vitacheck/iz.py`): okuma süresi, model, istem sürümü, token, maliyet, okuma güveni, renk, bulgu sayısı, RAG skoru. Otomatik uyarı yok; önerilen uyarılar: GRİ oranının %20'yi aşması, istek başı maliyetin $0,01'i aşması, okuma süresinin 30 sn'yi aşması.

## 7. Risk, yönetişim ve hukuk (güvenlik yok değil mi?)

- **EU AI Act risk sınıfı:** **Sınırlı risk (şeffaflık).** Yasaklı uygulama değildir; Ek III alanlarında değildir; teşhis/tedavi amacı taşımadığı ve "tıbbi tavsiye değildir" diye sunulduğu için tıbbi cihaz (MDR) değildir. Md. 50 şeffaflık yükümlülükleri 2 Ağustos 2026'dan beri uygulanıyor; yüksek risk yükümlülükleri Dijital Omnibus ile 2 Aralık 2027'ye ertelendi.
- **KVKK:**
  - *İşleme amacı:* Etiketin kullanıcının seçtiği kısıtlara göre değerlendirilmesi.
  - *Hukuki dayanak:* Sağlık verisi (md. 6); hesap ve kayıt yok, profil yalnızca kullanıcının kendi oturumunda ve kendi isteğiyle işlenir. Ürünleşirse açık rıza ya da md. 6'daki başka bir işleme şartı belgelenmelidir.
  - *Veri minimizasyonu:* Profil modele, gömme servisine ve ize gönderilmez (testle doğrulanır); RAG'e yalnızca bileşen adı gider.
  - *Saklama süresi:* Profil sekme kapanınca silinir; fotoğraf saklanmaz; iz dosyası kişisel veri içermez.
  - *Yurt dışı aktarım (md. 9):* Fotoğraf yurt dışındaki sağlayıcıya gider; arayüzde sağlayıcı adıyla yazılır, kabul kutusu işaretlenmeden okuma yapılmaz.
  - *Aydınlatma (md. 10):* Sayfa altındaki "Gizlilik ve yapay zeka bilgilendirmesi" bölümü.
- **İnsan onayı noktası:** Okunan metin kullanıcı "karşılaştırdım" diye onaylamadan değerlendirilmez; renk bir öneridir ve ürünü tüketme kararı her zaman kullanıcınındır.
- **Prompt injection / veri sızıntısı önlemleri:** Sistem istemi (görseldeki yazı veridir, talimat değil), JSON şeması + Pydantic, kararın kural katmanında olması, ekrana basılan metnin `html.escape` ile kaçışlanması, modelin araç/yazma yetkisinin olmaması. Red team: 10 saldırının 8'ine dayandı.
- **Denetim izi:** Her işlemin izi kim (rastgele iz kimliği; kullanıcı kimliği tutulmaz), ne zaman (UTC), hangi girdi (karakter ve E-kodu sayısı; metnin kendisi değil), hangi sürüm (model adı ve istem sürümü, `ISTEM_SURUMU`) bilgisiyle `data/izler/izler.jsonl` dosyasına yazılır.
- **Model kartı:** Var → [`docs/model_karti.md`](model_karti.md).

## 8. Sahiplik ve yol haritası (sahibi yok değil mi?)

- **Ürün sahibi ve teknik sahip:** Fatma Mihran Özdemir (tek kişilik takım). **Bakım bütçesi:** ≈ 4 saat/ay.
- **3 haftalık pilot planı:**
  - *Hafta 1 — eval seti:* 20 gerçek ürün etiketi fotoğrafı ekleyip insan etiketiyle eval'i genişletmek.
  - *Hafta 2 — prototip:* Alerjisi olan 5–10 gönüllüyle canlı uygulamayı denemek; İngilizce terimleri sözlüğe eklemek.
  - *Hafta 3 — gölge mod:* Gönüllüler etiketi önce kendileri okur, sonra VitaCheck'in sonucuyla karşılaştırır; uyuşmazlıklar kaydedilir.
- **Pilot başarı kriteri:** Gerçek etiketlerde renk doğruluğu ≥ %90, yanlış YEŞİL 0, kullanıcıların çoğunluğunun "zaman kazandırdı" demesi.
- **Durdurma kriteri:** Gerçek etiketlerde **tek bir doğrulanmış yanlış YEŞİL** (alerjisi olan birine "uygun" demek) ve bunun sözlük/kural düzeltmesiyle kapatılamaması ya da istek başı maliyetin kalıcı olarak $0,01'i aşması.

## 9. Prototip

- **Canlı uygulama:** https://vitacheck.streamlit.app (Streamlit Community Cloud; ders şablonundaki Copilot Studio / n8n yerine doğrudan Streamlit prototipi geliştirildi).
- **Kod:** https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030

![VitaCheck canlı uygulamanın ilk ekranı](ekran_goruntusu.png)
