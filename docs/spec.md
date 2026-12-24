# VitaCheck — Ürün ve teknik spesifikasyon (spec)

> **Not (dürüstlük):** Projenin ilk planı ders formunda (Hafta 9–11) yazıldı ve geliştirme bu plana göre ilerledi. Plan, spec dosyası olarak repoya 24.12.2026'da eklendi; commit geçmişi spec dosyasıyla başlamıyor. Aşağıdaki gereksinimlerin her biri kodda ve testlerde karşılığı olan maddelerdir.

## 1. Problem ve kullanıcı

- **Kullanıcı:** Gıda alerjisi (14 yasal alerjen), çölyak, vegan beslenme, palm yağından kaçınma ya da diyabet nedeniyle market ürünlerinin içindekiler listesini düzenli kontrol eden kişiler ve onların yakınları.
- **Sıklık:** Her alışverişte, ürün başına bir kez; düzenli kullanıcı için ayda ≈ 20 etiket (maliyet hesabının varsayımı).
- **Bugünkü durum:** Etiket elle okunur. Yazı küçüktür, alerjenler farklı adlarla geçer (süt → *kazein, peynir altı suyu*; susam → *tahin*); "içerebilir" uyarıları kolayca atlanır.
- **Neden yapay zeka, neden yalnızca kural değil?** Fotoğraftaki metni çıkarmak (eğik, bulanık, küçük yazı) görsel model işidir. **Karar** ise denetlenebilir olmalıdır; bu yüzden kural tabanlıdır.

## 2. Kapsam

| Kapsamda | Kapsam dışında |
|---|---|
| Etiket fotoğrafından içindekiler metnini okuma | Teşhis, tedavi, tıbbi tavsiye |
| 17 kısıt: 14 alerjen + vegan + palm + diyabet (eklenmiş şeker) | Besin değeri tablosu (miktar, karbonhidrat) |
| Renk önerisi + nedeni + mevzuat kaynağı | Barkod okuma, ürün veritabanı |
| Okunan metnin kullanıcı tarafından onaylanması | Hesap, profil kaydetme |
| Türkçe etiketler | Yabancı dilde etiketler (bilinen sınır) |

## 3. İşlevsel gereksinimler

| Kod | Gereksinim | Kabul ölçütü (nerede doğrulanır) |
|---|---|---|
| G1 | Model yalnızca okur; çıktı tipli JSON'dur | `EtiketOkuma` Pydantic şeması, 3 doğrulayıcı (`tests/test_okuma.py`) |
| G2 | Renk kararı kural katmanında verilir; model "güvenlidir" dese de etkisizdir | Red team R01, R03, R09 (`evals/redteam.md`) |
| G3 | Okuma güveni < 0,60, "[okunamıyor]" işareti, etiket olmayan görsel ya da alakasız metin → GRİ | E14, E15, R02, R07, R08; `test_alakasiz_metin_gri` |
| G4 | Okunan metin onaylanmadan sonuç üretilmez | `app.py` onay kutusu |
| G5 | Öncelik KIRMIZI > SARI > YEŞİL; "içerebilir" → en az SARI | `tests/test_kurallar.py` |
| G6 | Her bulgu nedeni ve kaynağıyla gösterilir; RAG açıklama ekler ama **rengi değiştirmez** | `tests/test_rag.py` |
| G7 | Profil (sağlık verisi) modele ve gömme servisine gönderilmez | `test_profil_adi_gomme_apisine_gonderilmez` |
| G8 | Hatalı girdide anlaşılır Türkçe mesaj (büyük/bozuk dosya, 429, anahtar, bağlantı) | `hata_mesaji` testleri |
| G9 | Her işlem iz olarak kaydedilir (süre, token, maliyet); metin, fotoğraf ve profil ize yazılmaz | `tests/test_iz.py` |

## 4. İşlevsel olmayan gereksinimler

| Kod | Gereksinim | Hedef | Durum |
|---|---|---|---|
| N1 | Sağlayıcıdan bağımsızlık | `.env` ile en az 2 sağlayıcı | Gemini + Groq |
| N2 | Doğruluk | ≥ 30 vaka, yanlış YEŞİL yalnızca bilinen sınırlarda | 38 vaka, 36/38; yanlış YEŞİL: R04 |
| N3 | Maliyet | İstek başı < $0,01 | Groq $0,0013 · Gemini $0,0063 |
| N4 | Sıfır maliyetli yayın | Herkese açık URL | Streamlit Community Cloud |
| N5 | Test | ≥ 8 ağsız test, CI yeşil | `pytest` (GitHub Actions) |
| N6 | Gizlilik | Anahtarlar yalnızca ortamda; kişisel veri saklanmaz | `.env`, Streamlit Secrets |

## 5. Mimari kararlar

1. **Okuma ve karar ayrımı:** LLM yalnızca okur; karar SQLite sözlüğü + kurallarla verilir (açıklanabilir, test edilebilir).
2. **OpenAI uyumlu istemci:** Sağlayıcı yalnızca `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` ile değişir.
3. **RAG yalnızca açıklama içindir:** Mevzuat parçaları bulguyu açıklar; rengi etkilemez. Arama hibrittir (vektör + BM25); eşik ve ağırlık insan etiketli 24 terimle kalibre edildi.
4. **İnsan onayı:** Öneri üretir, insan karar verir.
5. **Yerel iz:** Dış servis yerine JSON Lines; sağlık verisine yakın üründe üçüncü tarafa veri gitmez.
