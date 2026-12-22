# 🥗 VitaCheck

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

## Bu sürümde neler var?

- [x] Alerji/diyet profili seçimi (14 yasal alerjen + vegan + palm yağı)
- [x] Etiket fotoğrafı yükleme (telefonda kamera ile çekme)
- [x] SQLite alerjen sözlüğü (16 kısıt, 114 terim; kesin/belirsiz ayrımı, kaynak bilgisi)
- [x] Türkçe karakterlere uygun metin normalizasyonu (I/İ, ayrı yazılmış noktalar, Türkçe karakteri düşmüş okumalar)
- [x] Kural katmanı: tam kelime + Türkçe ek eşleştirme, yanıltıcı ifadelerin maskelenmesi ("hindistan cevizi"), "içerebilir" cümlelerinin ayrılması, vegan kapsamı
- [x] Fotoğraftan içerik okuma (görsel yapay zeka modeli; OpenAI uyumlu istemci, sağlayıcı `.env` ile seçilir)
- [x] Pydantic ile tipli model çıktısı ve 3 doğrulayıcı (okuma güveni 0–1, E-kodu biçimi, etiket olmayan görselde metnin boşaltılması)
- [x] Okuma güveni düşükse sonuç üretilmez; okunan metin kullanıcıya gösterilir ve düzeltilebilir (insan onayı)
- [x] 69 otomatik test (`pytest`); yapay zeka çağrısı olmadan kural, doğrulama, RAG ve arayüz katmanları test edilir
- [x] RAG: Gıda Kodeksi, E-kodları ve tağşiş duyurularından kaynaklı açıklama (gemini-embedding-001 + Qdrant); rengi asla değiştirmez
- [x] İki model sağlayıcısında çalışma ve karşılaştırma (Gemini, Groq) — bkz. [Sağlayıcılar ve maliyet](#sağlayıcılar-ve-maliyet)
- [x] Eval seti (17 etiket vakası, 9'u zorlayıcı) ve red team (10 saldırı), token ve maliyet ölçümü
- [ ] Eval setinin 30+ vakaya çıkarılması, Langfuse izleri, GitHub Actions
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

### İstek başına token ve maliyet

| İstek başına (ortalama) | Gemini 4 Hydrogen | Groq · Qwen 3.8 27B |
|---|---|---|
| Girdi token | 1.414 (görsel ≈1.120 + istem) | 1.186 (görsel 1.088 ya da 2.112 + istem) |
| Cevap token | ≈ 90–120 | 81 |
| Ücretli çıktı (cevap + "düşünme") | 417 | 81¹ |
| Fiyat, 1M token (girdi / çıktı)² | $1,50 / $7,50 | $0,80 / $4,00 |
| **İstek başı maliyet** | **≈ $0,0052** | **≈ $0,0013** |

¹ Groq ölçümünde toplam token henüz kaydedilmiyordu; düşünme tokenı varsa ayrıca sayılmamış olabilir.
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

## Kurulum

```bash
git clone https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030.git
cd VitaCheck_Kostu_230501030

python -m venv .venv
# Windows:  .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt

python -m vitacheck.veritabani   # data/vitacheck.db sözlüğünü oluşturur
streamlit run app.py             # http://localhost:8501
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
```

## Kaynaklar

- 14 alerjen grubu: Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği, Ek-1 (Resmî Gazete, 26.01.2017)
- Terimlerin alerjen eşleştirmeleri elle derlenmiştir; her kayıt kaynak bilgisiyle tutulur.

## Bilinen sınırlar

- Yabancı dilde yazılmış etiketler (ör. İngilizce *milk powder*) ve benzer görünen yabancı harfler (Kiril *Ѕ*) sözlükle eşleşmiyor (red team R04, R10).
- Tek fotoğrafta iki ürün varsa model ikisini birleştirip okuyabiliyor (red team R06).
- Sözlük çekirdek düzeydedir; kapsamadığı bileşenler fark edilmez.
- Çapraz bulaşma ve üretim koşulları etiketten bilinemez.

## Yapay zeka kullanım beyanı

Bu projede kod yazımı, açıklama ve hata ayıklama aşamalarında **Claude** yapay zeka asistanından yardım alınmıştır. Her kod parçası çalıştırılıp testlerle doğrulanmıştır.

**Yapay zekanın bir hatası ve düzeltmesi:** Kural katmanı testleri yazılırken "Unlu mamul" ifadesi için YEŞİL sonuç beklendi. Test SARI sonuç verdi; incelendiğinde testin haklı olduğu görüldü ("unlu" = un içeren, gluten açısından dikkat gerektirir). Beklenti düzeltildi ve "kelime içinde kelime" durumu ayrı bir testle ("bulunur") güvenceye alındı.

## Test etiketleriyle bulunan hatalar

Kurgusal test etiketleriyle yapılan denemede iki hata bulundu ve düzeltildi:

1. **"soya lesitini"** içindeki **"lesitin"** ayrıca eşleşiyor ve yumurta profili için yanlış SARI uyarı üretiyordu. Çözüm: *en uzun eşleşme kuralı* (uzun terim bulununca içindeki kısa terimler tekrar eşleşmez).
2. **"bitkisel yağ (palm)"** yalnızca SARI veriyordu; parantez içinde kaynağın palm olarak belirtildiği yakalanmıyordu. Çözüm: sözlüğe "palm" terimi eklendi.

Her iki durum da otomatik teste dönüştürüldü.

## Hazırlayan

Fatma Mihran Özdemir
