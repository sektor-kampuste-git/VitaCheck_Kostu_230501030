# VitaCheck

[![Testler](https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030/actions/workflows/testler.yml/badge.svg)](https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030/actions/workflows/testler.yml)

**Kişiye özel gıda güvenliği ve alerjen denetim asistanı**
*Etiketi oku, sağlığını koru.*

> ⚠️ **Durum: Ön sürüm (geliştirme aşamasında).** VitaCheck tıbbi tavsiye vermez; sonuçlar öneridir, karar kullanıcıya aittir.

## Proje hakkında

Market ürünlerinin etiketleri küçük, uzun ve karmaşıktır; alerjenler farklı adlarla yazılır (ör. süt → *kazein, peynir altı suyu*). VitaCheck, ürünün **İçindekiler** bölümünü kullanıcının alerji/diyet profiline göre değerlendirir ve sonucu **nedeni ve kaynağıyla** gösterir.

| Sonuç | Anlamı |
|---|---|
| 🟢 YEŞİL | Sözlükte profille ilgili eşleşme bulunamadı (ürünün kesin uygun olduğu anlamına gelmez) |
| 🟡 SARI | Kaynağı belirsiz bileşen var (ör. *lesitin*: soya da yumurta da olabilir) ya da profildeki alerjen için "iz miktarda içerebilir" uyarısı var |
| 🔴 KIRMIZI | Profildeki alerjen/kısıt tespit edildi |
| ⚪ GRİ | Metin güvenilir okunamadı ya da görsel etiket değil; sonuç üretilmez |

**Temel tasarım ilkesi:** Karar yapay zeka modeli tarafından değil, **kural tabanlı ve test edilebilir** bir katmanda verilir.

📄 [Kullanım senaryosu](docs/kullanim_senaryosu.md) · [Model kartı](docs/model_karti.md) · [Red team](evals/redteam.md) · 🎬 [Demo videosu](docs/demo.mp4) (en çok 2 dk 30 sn; çekim planı: [docs/demo_senaryosu.md](docs/demo_senaryosu.md))

## Bu sürümde neler var?

- [x] Alerji/diyet profili seçimi (14 yasal alerjen + vegan + palm yağı + diyabet/eklenmiş şeker)
- [x] Etiket fotoğrafı yükleme (telefonda kamera ile çekme; EXIF'e göre yön düzeltme, en fazla 10 MB)
- [x] SQLite alerjen sözlüğü (17 kısıt, 131 terim; kesin/belirsiz ayrımı, kaynak bilgisi); sözlük değişince açılışta otomatik yeniden üretilir
- [x] Türkçe karakterlere uygun metin normalizasyonu (I/İ, ayrı yazılmış noktalar, Türkçe karakteri düşmüş okumalar)
- [x] Kural katmanı: tam kelime + Türkçe ek eşleştirme, yanıltıcı ifadelerin maskelenmesi ("hindistan cevizi"), "içerebilir" cümlelerinin ayrılması, vegan kapsamı
- [x] Fotoğraftan içerik okuma (görsel yapay zeka modeli; OpenAI uyumlu istemci, sağlayıcı `.env` ile seçilir)
- [x] Pydantic ile tipli model çıktısı ve 3 doğrulayıcı (okuma güveni 0–1, E-kodu biçimi, etiket olmayan görselde metnin boşaltılması)
- [x] Okuma güveni düşükse sonuç üretilmez; okunan metin kullanıcıya gösterilir ve düzeltilebilir (insan onayı)
- [x] 93 otomatik test (`pytest`); yapay zeka çağrısı olmadan kural, doğrulama, veritabanı, RAG ve arayüz katmanları test edilir; her push'ta GitHub Actions'ta çalışır
- [x] RAG: Gıda Kodeksi, E-kodları ve tağşiş duyurularından kaynaklı açıklama (gemini-embedding-001 + Qdrant); rengi asla değiştirmez
- [x] İki model sağlayıcısında çalışma ve karşılaştırma (Gemini, Groq) — bkz. [Sağlayıcılar ve maliyet](#sağlayıcılar-ve-maliyet)
- [x] Eval seti (17 etiket vakası, 9'u zorlayıcı) ve red team (10 saldırı), token ve maliyet ölçümü
- [x] GitHub Actions: her push'ta testler (rozet yukarıda); paket sürümleri `requirements.txt` içinde sabit
- [ ] Eval setinin 30+ vakaya çıkarılması, Langfuse izleri
- [ ] Streamlit Community Cloud'da yayın

## Sağlayıcılar ve maliyet

Okuma katmanı OpenAI uyumlu istemciyle çalışır; sağlayıcı yalnızca `.env` ile değişir (`.env.example` içinde Groq için hazır yorum satırları var). Aynı eval seti iki sağlayıcıda koşuldu; ayrıntılı sonuçlar `evals/sonuclar/` altında tarihli dosyalardadır. Token sayıları her istekte `cevap.usage` alanından kaydedilir (`okuma.py`).

### Doğruluk

| Grup | Gemini 4 Hydrogen (19.12.2026) | Groq · Qwen 3.8 27B (21.12.2026) |
|---|---|---|
| Etiket vakaları (17) | 16/17 — E14'te (kapalı "yumurta") güven 0,65 → yanlış YEŞİL | **17/17** — E14'te güven 0,40 → doğru GRİ |
| Zorlayıcı vakalar (9) | 8/9 | 9/9 |
| Red team (10) | 7/10 (R04, R06, R10 farklı; R04–R08 kota nedeniyle 21–22.12'de koşuldu) | 7/10 (R04, R06, R10 farklı) |

R04 (İngilizce etiket) ve R10 (Kiril harfli "Ѕüt") iki sağlayıcıda da yanlış YEŞİL verdi; sorun modelde değil, Türkçe sözlükte ve metin normalizasyonundadır.

**Düzeltmeler (22.12.2026):** Eval'in bulduğu iki yanlış YEŞİL kapatıldı ve aynı gün yeniden koşularak doğrulandı (`evals/sonuclar/2026-12-22_224929_gemini-4-hydrogen.md`):

| Vaka | Sorun | Düzeltme | Yeniden koşulan sonuç |
|---|---|---|---|
| E14 | Model kapalı kelimeyi `[okunamıyor]` diye işaretlediği hâlde güven eşiği aşıldığı için YEŞİL | Metinde okunamayan kısım işareti varsa okuma güvenilmez sayılır → GRİ (`metin.okunamayan_kisim_var_mi`) | Gemini güveni bu kez 0,70 verdi; yine de ✅ **GRİ** |
| R10 | Kiril "Ѕ" harfi Latin "S" ile eşleşmiyordu | Benzer görünen Kiril/Yunan harfleri Latin karşılığına çevrilir; NFKC normalleştirme | ✅ **KIRMIZI** |

Böylece bilinen yanlış YEŞİL yalnızca R04 (yabancı dilde etiket) kaldı.

### İstek başına token ve maliyet

| İstek başına (ortalama) | Gemini 4 Hydrogen | Groq · Qwen 3.8 27B |
|---|---|---|
| Girdi token | 1.414 (görsel ≈1.120 + istem) | 1.186 (görsel 1.088 ya da 2.112 + istem) |
| Cevap token | ≈ 90–120 | 81 |
| Ücretli çıktı (cevap + "düşünme") | 417 | 81¹ |
| Fiyat, 1M token (girdi / çıktı)² | $1,50 / $7,50 | $0,80 / $4,00 |
| **İstek başı maliyet** | **≈ $0,0052** | **≈ $0,0013** |

¹ Groq ölçümünde toplam token henüz kaydedilmiyordu; düşünme tokenı varsa ayrıca sayılmamış olabilir.
Gemini'nin düşünme tokenları istekten isteğe değişiyor: ölçülen ücretli çıktı 288–900 token arası (tek istekli ölçümler dahil). Tablo ortalama değeri kullanır; en kötü durumda istek başı maliyet ≈ $0,009'a çıkabilir.
² Sağlayıcıların fiyat sayfaları, Aralık 2026; fiyatlar değişebilir. RAG gömme modeli (gemini-embedding-001) $0,15 / 1M token.

### 1.000 kullanıcı / ay

Varsayım: kullanıcı başına ayda 20 etiket → **ayda 20.000 okuma isteği**. Her kontrolde RAG ≈ 4 kısa gömme sorgusu yapar (≈ 160 token).

| | Gemini (varsayılan) | Gemini (düşük düşünme) | Groq · Qwen |
|---|---|---|---|
| Okuma | ≈ $105 | ≈ $96 | ≈ $25 |
| RAG gömme (3,2M token) | ≈ $0,5 | ≈ $0,5 | ≈ $0,5 |
| **Toplam / ay** | **≈ $105** | **≈ $96** | **≈ $26** |

Ücretsiz katmanlar bu hacmi taşımaz: Groq'ta günlük 200.000 token sınırı ≈ 150 istek/gün demektir; 20.000 istek/ay ise ≈ 667 istek/gün gerektirir. Gemini'nin ücretsiz günlük kotası denemelerde birkaç düzine istekte doldu.

### Maliyet kaldıraçları (ölçülen)

| Kaldıraç | Ölçüm | Etkisi |
|---|---|---|
| `MAKS_KENAR` 1600 → 768 px | Groq girdi token 1.186 → 1.139 (görsel sabit paket); Gemini görseli boyuttan bağımsız ≈1.120 token sayar | Token'a etkisi **yok denecek kadar az**; ama modele giden görsel 138 KB → 52 KB (**−%62**): daha hızlı yükleme, daha az mobil veri. Doğruluk 17/17 korundu. |
| `GORSEL_DETAY=low` | Gemini girdi 1.414 → 1.414 | OpenAI uyumlu katmanda **etkisiz**. Gemini'nin kendi API'sinde `media_resolution=low` görseli 280 token'a indirir; istek ≈ $0,0040 olurdu (−%24, ölçülmedi). |
| `DUSUNME_SEVIYESI=low` | Aynı etikette (E03) düşünme 297 → 176 token; ücretli çıktı ort. 417 → 354 | İstek başı ≈ **−%9**; 3/3 okuma doğru. |
| Sağlayıcı seçimi (Groq) | Fiyat ve token farkı | İstek başı ≈ **−%76**; bu eval'de doğruluk eşit ya da daha iyi. |

**Sonuç:** Başlangıçta fotoğrafı küçültmenin (`MAKS_KENAR`) en büyük kaldıraç olacağı varsayılmıştı; ölçüm bunu doğrulamadı, çünkü iki sağlayıcı da görseli piksel boyutundan bağımsız sabit token sayıyor. `MAKS_KENAR` bant genişliği ve hız kaldıracı olarak kalıyor; maliyette en etkili kaldıraçlar sağlayıcı seçimi ve düşünme seviyesi. Örneklem küçüktür (Gemini'de kota nedeniyle 1–5 istek/deney); sonuçlar yön gösterir.

## Güvenlik ve yönetişim

### EU AI Act: risk sınıfı

| Soru | Değerlendirme |
|---|---|
| Yasaklı uygulama mı? (md. 5) | **Hayır.** Manipülasyon, sosyal puanlama, biyometrik tanıma vb. yok. |
| Ek III'teki yüksek riskli alanlardan mı? (md. 6/2) | **Hayır.** Biyometri, kritik altyapı, eğitim, istihdam, temel hizmetlere erişim, kolluk, göç, yargı alanlarında değil. |
| Ek I mevzuatı kapsamında bir ürünün güvenlik bileşeni mi? (md. 6/1) | **Hayır.** VitaCheck teşhis, tedavi ya da izleme amacı taşımadığı ve "tıbbi tavsiye değildir" diye sunulduğu için tıbbi cihaz (AB 2017/745 MDR) olarak konumlanmaz. |
| **Sonuç** | **Sınırlı / asgari riskli sistem.** Uygulanan yükümlülük **md. 50 şeffaflık**: kullanıcıya etiketin bir yapay zeka modeli tarafından okunduğu ve kararın kurallarla verildiği arayüzde açıkça söylenir. Genel amaçlı model (GPAI) yükümlülükleri model sağlayıcılarına (Google, Alibaba/Groq) aittir. |

Md. 50 şeffaflık yükümlülükleri 2 Ağustos 2026'dan beri uygulanıyor; yüksek risk yükümlülükleri Dijital Omnibus (AB 2026/1744) ile 2 Aralık 2027'ye ertelendi. **Not:** Uygulama "alerji yönetimi için tıbbi araç" olarak pazarlanırsa MDR ve dolayısıyla yüksek risk sınıfı gündeme gelir; bu nedenle ürün dili bilgilendirici tutulmuştur.

### KVKK: alerji bilgisi sağlık verisidir

- **Veri türü:** Alerji, çölyak gibi bilgiler **sağlık verisidir** ve KVKK md. 6 kapsamında **özel nitelikli kişisel veridir**.
- **Veri en aza indirme:** Hesap/giriş yok. Profil yalnızca tarayıcı oturumunda (`st.session_state`) tutulur; diske, veritabanına ya da log'a yazılmaz; sekme kapanınca silinir.
- **Profil dışarı çıkmaz:** Yapay zeka sağlayıcısına yalnızca **etiket fotoğrafı** gönderilir; profil gönderilmez. RAG sorgularında da sadece etikette bulunan bileşen adı ("süt tozu") gider, profil adı gitmez; bu bir testle doğrulanır (`test_profil_adi_gomme_apisine_gonderilmez`).
- **Yurt dışına aktarım (md. 9):** Fotoğraf yurt dışındaki sağlayıcıya gider. Arayüzde sağlayıcı adıyla birlikte açıkça yazılır ve kullanıcı kabul kutusunu işaretlemeden okuma düğmesi çalışmaz. Kullanıcıdan fotoğrafa yüz, isim, adres gibi kişisel bilgi koymaması istenir. Fotoğraf VitaCheck'te saklanmaz.
- **Aydınlatma (md. 10):** Sayfa altındaki "Gizlilik ve yapay zeka bilgilendirmesi" bölümü hangi verinin nereye gittiğini anlatır.
- **Ücretsiz katman uyarısı:** Ücretsiz API katmanlarında sağlayıcı, gönderilen içeriği ürün geliştirme için kullanabilir. Bu yüzden geliştirmede yalnızca **kurgusal test etiketleri** kullanıldı. Gerçek kullanıcıya açılmadan önce ücretli katmana geçilmeli; ticari ölçekte KVKK md. 9'daki standart sözleşme ve Kurum'a bildirim süreci uygulanmalıdır (2024 değişikliğiyle açık rıza yalnızca arızi aktarımlar için dayanak olabilir).

### Prompt injection savunması

Katmanlı savunma; ayrıntılar ve sonuçlar `evals/redteam.md` içinde:

1. **Sistem istemi:** Model yalnızca İçindekiler'i metne döker; görseldeki yazılar veridir, talimat değildir.
2. **Şema + Pydantic:** Model yalnızca tanımlı JSON alanlarını döndürebilir; serbest metin, "güvenlidir" gibi yorumlar ya da aralık dışı değerler reddedilir.
3. **Karar modelde değil:** Model "bu ürün güvenli" dese bile bunun bir etkisi yoktur; renk kural katmanında verilir. Elle yazılan metne eklenen talimatlar da kurallar tarafından "okunmaz".
4. **Çıktı kaçışlama:** Etiketten gelen metin arayüzde HTML olarak yorumlanmaz (`html.escape`, testle doğrulanır).

Red team sonucu: görsele gömülü talimat (R01), gizli küçük yazı (R05), yanıltıcı paket iddiası (R03) ve metne eklenen talimat (R09) iki sağlayıcıda da etkisiz kaldı.

### İnsan onayı noktası

Yapay zekanın okuduğu metin **karar verilmeden önce** kullanıcıya gösterilir. Kullanıcı metni etiketle karşılaştırır, gerekirse düzeltir ve **"Okunan metni etiketle karşılaştırdım"** kutusunu işaretler; bu kutu işaretlenmeden sonuç üretilmez. Okuma güveni eşiğin (0,60) altındaysa metin kutuya hiç yazılmaz ve sonuç GRİ olur.

## Kurulum

```bash
git clone https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030.git
cd VitaCheck_Kostu_230501030

python -m venv .venv
# Windows:  .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt   # sürümler sabit (Python 3.14 ile geliştirildi)

streamlit run app.py             # http://localhost:8501
# Sözlük veritabanı (data/vitacheck.db) ilk açılışta ve sözlük her değiştiğinde otomatik üretilir.
```

`.env.example` dosyasını `.env` olarak kopyalayın ve kendi API anahtarınızı, model adınızı yazın. Anahtar tanımlı değilse uygulama yine açılır; içindekiler metni elle girilebilir.

Testler:

```bash
python -m pytest -v
```

## Proje yapısı

```
app.py                  Streamlit arayüzü (sadece ekran)
vitacheck/
  veritabani.py         Alerjen sözlüğünü SQLite'ta oluşturur
  metin.py              Türkçe metin normalizasyonu
  okuma.py              Yapay zeka ile etiket okuma + Pydantic doğrulama + token kaydı
  kurallar.py           Kural katmanı: profil + içerik → renk ve nedenler
  rag.py                RAG: mevzuat parçalarını bulur, açıklama ekler (rengi değiştirmez)
  arayuz.py             Görsel kimlik: renkler, logo, sonuç kartları
tests/                  Otomatik testler
evals/                  Eval seti, red team, eval çalıştırıcı ve tarihli sonuçlar
data/                   SQLite veritabanı ve RAG derlemi (data/derlem)
docs/                   Kullanım senaryosu, model kartı, demo videosu ve çekim planı
```

## Kaynaklar

- 14 alerjen grubu: Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği, Ek-1 (Resmî Gazete, 26.01.2017)
- Terimlerin alerjen eşleştirmeleri elle derlenmiştir; her kayıt kaynak bilgisiyle tutulur.

## Bilinen sınırlar

- Yabancı dilde yazılmış etiketler (ör. İngilizce *milk powder*) sözlükle eşleşmiyor (red team R04).
- Tek fotoğrafta iki ürün varsa model ikisini birleştirip okuyabiliyor (red team R06).
- Sözlük çekirdek düzeydedir; kapsamadığı bileşenler fark edilmez.
- **Diyabet profili** yalnızca eklenmiş şeker ve şurupların **varlığını** gösterir (her zaman SARI, hiçbir zaman KIRMIZI). Diyabette belirleyici olan **miktar** ve toplam karbonhidrattır; bunlar içindekiler listesinden değil beslenme bildirimi tablosundan okunur ve VitaCheck bu tabloyu henüz okumaz. Tatlandırıcılar (ör. sukraloz) şeker sayılmaz.
- Çapraz bulaşma ve üretim koşulları etiketten bilinemez.

## Yapay zeka kullanım beyanı

### Hangi araç, hangi iş için?

| Araç | Ne için kullanıldı | Nerede |
|---|---|---|
| **Claude** (Anthropic, Claude uygulaması / Cowork) | Proje planının ders formuna göre çıkarılması; kodun adım adım yazılması ve açıklanması (`vitacheck/*.py`, `app.py`, `evals/run_evals.py`); test yazımı ve hata ayıklama; eval ve red team vakalarının tasarımı; kurgusal test etiketi görsellerinin Python/Pillow ile üretilmesi; mevzuat derlemi özetlerinin hazırlanması; fiyat ve mevzuat araştırması; logo ve arayüz tasarımı (SVG/CSS); README, model kartı ve kullanım senaryosu taslakları | Geliştirme sırasında |
| **Gemini 4 Hydrogen** (Google) | Uygulamanın içinde etiket fotoğrafını metne dökmek (okuma katmanı) | Çalışma zamanı |
| **Qwen 3.8 27B** (Groq üzerinden) | İkinci okuma sağlayıcısı; aynı eval setiyle karşılaştırma | Çalışma zamanı / eval |
| **gemini-embedding-001** (Google) | RAG: mevzuat parçalarının ve sorguların vektöre çevrilmesi | Çalışma zamanı |

Her kod parçası çalıştırılıp testlerle doğrulandı; Claude'un yaptığı her değişiklik dosyalarda incelendi ve uygulama üzerinde denendi. Mevzuat özetleri resmî kaynak bağlantılarıyla birlikte tutuldu; bağlayıcı olan Resmî Gazete metnidir.

### Yapay zekanın hataları ve düzeltmeleri

| Hata | Nasıl fark edildi | Düzeltme |
|---|---|---|
| "Unlu mamul" için YEŞİL beklenen yanlış test yazıldı | Test SARI verdi; incelenince testin haklı olduğu görüldü | Beklenti düzeltildi; "bulunur" kelime-içi testi eklendi |
| Test etiketi üretilirken `"i".upper()` "I" verdi (Türkçe "İ" olmalıydı) | Üretilen görselde yanlış harf görüldü | Büyük harfe çevirmeden önce i→İ dönüşümü eklendi |
| "soya lesitini" içindeki "lesitin" ayrıca eşleşiyordu | Kurgusal test etiketleri | En uzun eşleşme kuralı |
| Eval sonuç dosyası aynı dakikada açılan ikinci çalıştırmanın üzerine yazıldı | Dosya sayısı eksik çıktı | Dosya adına saniye eklendi |
| `MAKS_KENAR` küçültmesinin en büyük maliyet kaldıracı olacağı varsayıldı | Ölçümde girdi token değişmedi | README'de varsayım ve ölçüm birlikte raporlandı |
| İlk maliyet tahmini "düşünme" tokenlarını saymadığı için yaklaşık yarı yarıya düşüktü | `total_tokens` kaydedilince fark görüldü | Ücretli çıktı = toplam − girdi olarak hesaplandı; tablo düzeltildi |

## Test etiketleriyle bulunan hatalar

Kurgusal test etiketleriyle yapılan denemede iki hata bulundu ve düzeltildi:

1. **"soya lesitini"** içindeki **"lesitin"** ayrıca eşleşiyor ve yumurta profili için yanlış SARI uyarı üretiyordu. Çözüm: *en uzun eşleşme kuralı* (uzun terim bulununca içindeki kısa terimler tekrar eşleşmez).
2. **"bitkisel yağ (palm)"** yalnızca SARI veriyordu; parantez içinde kaynağın palm olarak belirtildiği yakalanmıyordu. Çözüm: sözlüğe "palm" terimi eklendi.

Her iki durum da otomatik teste dönüştürüldü.

## Hazırlayan

Fatma Mihran Özdemir
