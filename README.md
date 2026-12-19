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
- [x] SQLite alerjen sözlüğü (16 kısıt, 102 terim; kesin/belirsiz ayrımı, kaynak bilgisi)
- [x] Türkçe karakterlere uygun metin normalizasyonu (I/İ, ayrı yazılmış noktalar, Türkçe karakteri düşmüş okumalar)
- [x] Kural katmanı: tam kelime + Türkçe ek eşleştirme, yanıltıcı ifadelerin maskelenmesi ("hindistan cevizi"), "içerebilir" cümlelerinin ayrılması, vegan kapsamı
- [x] Fotoğraftan içerik okuma (görsel yapay zeka modeli; OpenAI uyumlu istemci, sağlayıcı `.env` ile seçilir)
- [x] Pydantic ile tipli model çıktısı ve 3 doğrulayıcı (okuma güveni 0–1, E-kodu biçimi, etiket olmayan görselde metnin boşaltılması)
- [x] Okuma güveni düşükse sonuç üretilmez; okunan metin kullanıcıya gösterilir ve düzeltilebilir (insan onayı)
- [x] 35 otomatik test (`pytest`); yapay zeka çağrısı olmadan doğrulama katmanı test edilir
- [ ] RAG: Gıda Kodeksi, E-kodları ve tağşiş duyurularından kaynaklı bilgi (Qdrant)
- [ ] En az iki model sağlayıcısında çalışma (Gemini, Groq)
- [ ] Eval seti (30+ vaka), red team, maliyet ölçümü, Langfuse izleri, GitHub Actions
- [ ] Streamlit Community Cloud'da yayın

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
  okuma.py              Yapay zeka ile etiket okuma + Pydantic doğrulama
  kurallar.py           Kural katmanı: profil + içerik → renk ve nedenler
tests/                  Otomatik testler
data/                   SQLite veritabanı
```

## Kaynaklar

- 14 alerjen grubu: Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği, Ek-1 (Resmî Gazete, 26.01.2017)
- Terimlerin alerjen eşleştirmeleri elle derlenmiştir; her kayıt kaynak bilgisiyle tutulur.

## Bilinen sınırlar

- Ünsüz yumuşaması gibi bazı Türkçe çekimler henüz yakalanmıyor (ör. *fındık → fındığı*).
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
