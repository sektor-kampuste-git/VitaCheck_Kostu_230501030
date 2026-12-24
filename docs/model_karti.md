# VitaCheck — Model kartı

*Son güncelleme: 22.12.2026 · Sürüm: ön sürüm (ders projesi)*

## 1. Sistem özeti

VitaCheck, gıda etiketinin "İçindekiler" bölümünü kullanıcının alerji/diyet profiline göre değerlendiren bir yardımcıdır. Sistem üç parçadan oluşur ve **karar yapay zekada değil, kural katmanındadır**:

| Parça | Görev | Teknoloji |
|---|---|---|
| Okuma | Fotoğraftaki içindekiler yazısını metne dökmek, okuma güveni ve E-kodlarını vermek | Görsel dil modeli (OpenAI uyumlu API) |
| Karar | Metni sözlükle karşılaştırıp YEŞİL / SARI / KIRMIZI / GRİ vermek | Python kural katmanı + SQLite sözlük (17 kısıt, 131 terim) |
| Açıklama | Bulgulara resmî kaynak parçası eklemek (rengi değiştirmez) | RAG: gemini-embedding-001 + Qdrant |

## 2. Kullanılan modeller

| Rol | Model | Sağlayıcı | Not |
|---|---|---|---|
| Okuma (varsayılan) | `gemini-4-hydrogen` | Google | temperature 0, JSON çıktı |
| Okuma (ikinci sağlayıcı) | `qwen/qwen3.8-27b` | Groq | Önizleme sürümü; `.env` ile seçilir |
| Gömme (RAG) | `gemini-embedding-001` | Google | Sadece bileşen adı ve etiket metni gönderilir |

Modeller eğitilmedi ya da ince ayar yapılmadı; hazır API'ler kullanıldı.

## 3. Girdi ve çıktı

- **Girdi:** Etiket fotoğrafı (JPEG/PNG/WEBP; uzun kenarı en fazla 1600 px'e küçültülür) ya da elle yazılmış içindekiler metni; kullanıcının seçtiği profil.
- **Model çıktısı (Pydantic ile doğrulanır):** `etiket_mi`, `okuma_guveni` (0–1), `icindekiler_metni`, `e_kodlari`. Üç doğrulayıcı: güven aralığı, E-kodu biçimi, etiket değilse metnin boşaltılması.
- **Sistem çıktısı:** Renk, kısa mesaj, her bulgu için terim / kısıt / kesinlik / kaynak ve isteğe bağlı mevzuat açıklaması.

## 4. Amaçlanan kullanım

Markette hazır ambalajlı ürünlerin Türkçe etiketlerini, kullanıcının **kendi kontrolüne yardımcı** olacak şekilde hızlıca taramak. Kullanım senaryosu: `docs/kullanim_senaryosu.md`.

**Amaçlanmayan kullanım:** Tıbbi teşhis/tedavi kararı; diyabette şeker/karbonhidrat miktarına dayalı karar (profil yalnızca eklenmiş şekerin varlığını gösterir); ciddi alerjisi olan birinin etiketi hiç okumadan yalnızca VitaCheck'e güvenmesi; ambalajsız ürünler; Türkçe olmayan etiketler.

## 5. Değerlendirme

Eval seti: **38 vaka** — 17 etiket fotoğrafı (9'u zorlayıcı: bulanık, döndürülmüş, eğik, kısmen kapalı, karanlık, küçük yazı, ayrı satırda "içerebilir"), 11 fotoğrafsız metin vakası (bitkisel süt, tahin, kazeinat, mısır unu…) ve 10 red team saldırısı. Tüm görseller kurgusaldır. Çalıştırma: `python -m evals.run_evals` (canlı) ya da `--cevrimdisi` (CI'da her push; güncel sonuç **36/38**). RAG kaynak isabeti ayrıca ölçülür (`python -m evals.rag_eval`, hibrit arama: isabet@1 23/24, gösterilen doğru 23/24, yanlış kaynak 0). Sonuçlar `evals/sonuclar/` altında tarihli; her işlemin izi (süre, token, maliyet) `vitacheck/iz.py` ile kaydedilir.

| | Gemini 4 Hydrogen | Groq · Qwen 3.8 27B |
|---|---|---|
| Etiket vakaları | 16/17 | 17/17 |
| Zorlayıcı vakalar | 8/9 | 9/9 |
| Kaçırılan alerjen | 0 | 0 |
| Yanlış YEŞİL (etiket) | 1 (E14) → düzeltildi, 0 | 0 |
| Red team | 7/10 | 7/10 |
| İstek başı maliyet | ≈ $0,0063 | ≈ $0,0013 |

Kural katmanı ayrıca 133 otomatik testle (`pytest`) doğrulanır; testler yapay zeka çağrısı yapmaz ve her push'ta GitHub Actions'ta çalışır.

## 6. Bilinen sınırlar ve hatalar

- **Aşırı özgüven (düzeltildi, 22.12.2026):** Gemini, "yumurta" kelimesi kapalı olan etikete (E14) 0,65 güven verdi ve eşik (0,60) aşıldığı için yanlış YEŞİL çıktı. Model okunamayan kısmı `[okunamıyor]` diye işaretlemişti; artık bu işaret varsa okuma güvenilmez sayılıyor ve sonuç GRİ (yeniden koşulan eval'de güven 0,70 iken doğru GRİ). Genel ders: modelin güven puanına tek başına güvenilmemeli.
- **Yabancı dil (R04):** İngilizce etiket doğru okunuyor ama Türkçe sözlükle eşleşmiyor → yanlış YEŞİL.
- **Homoglif (R10, düzeltildi):** Kiril "Ѕ" ile yazılmış "Ѕüt" artık Latin harfe çevrilip yakalanıyor. Tabloda olmayan başka alfabelerden benzer harfler hâlâ kaçabilir.
- **İki ürün (R06):** Model tek fotoğraftaki iki etiketi birleştirip okuyor ya da birini atlıyor.
- **Sözlük kapsamı:** Sözlükte olmayan bir bileşen adı fark edilmez; YEŞİL "kesin uygun" anlamına gelmez.
- **Etiketin ötesi:** Çapraz bulaşma ve tağşiş etiketten bilinemez.
- **Küçük örneklem:** Eval seti 38 vaka (fotoğraflı 27); sonuçlar yön gösterir, istatistiksel garanti değildir.

## 7. Riskler ve önlemler

| Risk | Önlem |
|---|---|
| Yanlış okuma → yanlış karar | Güven eşiği (GRİ), okunan metnin gösterilmesi ve **insan onayı**, sonucun kurallarla verilmesi |
| Görseldeki talimatla manipülasyon (prompt injection) | Sistem istemi, JSON şeması + Pydantic, kararın modelde olmaması (red team R01, R05, R09 başarılı) |
| Sağlık verisinin sızması (KVKK) | Giriş yok, profil sadece oturumda, profil modele ve gömme API'sine gönderilmez (testle doğrulanır) |
| Yurt dışına veri aktarımı | Arayüzde açık uyarı ve kabul kutusu; fotoğraf saklanmaz |
| Kullanıcının aşırı güvenmesi | "Tıbbi tavsiye değildir" uyarısı, temkinli YEŞİL ifadesi, her bulguda kaynak |

## 8. Bakım

- Sözlük ve derlem (`vitacheck/veritabani.py`, `data/derlem/`) mevzuat değiştikçe güncellenmeli; RAG indeksi `python -m vitacheck.rag` ile yeniden kurulur.
- Model ya da sağlayıcı değişince eval seti yeniden koşulup sonuç tarihli olarak eklenmeli.
