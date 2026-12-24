# VitaCheck maliyet raporu (24.12.2026)

Üretildi: `python maliyet_hesapla.py` · Varsayım: 1,000 kullanıcı × 20 etiket/ay = **20,000 okuma isteği/ay** · Token sayıları eval koşularından ölçüldü (`evals/sonuclar/`).

## 1. İstek başı ve aylık maliyet

| Model · düşünme | Ölçülen istek | Girdi token | Ücretli çıktı² (ort. / min–max) | Fiyat girdi/çıktı (1M) | İstek başı | Aylık okuma | Aylık RAG | **Aylık toplam** |
|---|---|---|---|---|---|---|---|---|
| `gemini-4-hydrogen` · low | 3 | 1,414 | 354 (288–477; n=3) | $1.50 / $7.50 | $0.0048 | $96 | $0.48 | **$96** |
| `gemini-4-hydrogen` · varsayılan | 9 | 1,415 | 561 (367–900; n=3) | $1.50 / $7.50 | $0.0063 | $127 | $0.48 | **$127** |
| `qwen/qwen3.8-27b` · varsayılan | 20 | 1,190 | 82 (48–125; n=20) ¹ | $0.80 / $4.00 | $0.0013 | $26 | $0.48 | **$26** |

¹ Bu koşularda toplam token kaydedilmiyordu; varsa düşünme tokenı sayılmamış olabilir.
² Ücretli çıktı = cevap + düşünme. Düşünmesi ölçülmüş istek varsa yalnızca onlar kullanılır (n).
RAG gömme: kontrol başına ≈ 160 token × $0.15/1M (gemini-embedding-001).

## 2. Model kademesi (gerekçe)

- Görev **yalnızca okuma** (fotoğraftaki metni JSON'a dökmek); karar kural katmanında. Bu yüzden büyük/akıllı bir model gerekmez: en ucuz kademe, eval'i geçtiği sürece yeterlidir.
- Aynı 27 fotoğraflı vakada Groq · Qwen 3.8 27B, Gemini 4 Hydrogen'a göre doğrulukta eşit ya da daha iyi (etiket vakaları 17/17'ye 16/17) ve istek başına **%80 daha ucuz** ($0.0013 / $0.0063).
- **Seçim:** canlı demo Groq · Qwen ile çalışır; Gemini ikinci sağlayıcı (yedek) olarak kalır. Daha küçük kademeler (ör. Flash-Lite sınıfı) ölçülmedi; seçim yalnızca ölçülen iki model arasındadır.

## 3. `max_tokens` (cevap tavanı)

`max_tokens` ortalama maliyeti düşürmez: ödenen, modelin gerçekte ürettiği tokendır. Yalnızca **en kötü durumu** sınırlar. Düşünen modellerde düşünme tokenları da bu tavana sayılabildiği için düşük tavan JSON cevabını yarıda kesip okuma hatasına yol açar.

| Tavan | Gemini en kötü istek maliyeti | Ölçülen isteklerden kesilecek olan |
|---|---|---|
| yok | $0.0089 | 0/3 |
| 256 | $0.0040 | 3/3 |
| 512 | $0.0060 | 1/3 |
| 1024 | $0.0089 | 0/3 |

Cevap JSON'u ≈ 100 token. **Değerlendirme:** 256–512 tavanı ölçülen isteklerin bir kısmını keserdi (okuma hatası). 1024 hiçbirini kesmeden kontrolsüz uzun düşünmeye tavan koyar; maliyete etkisi bu ölçümlerde sıfırdır. Kodda şu an tavan yok; ölçek büyürse güvenlik tavanı olarak 1024 önerilir.

## 4. Önbellek

| Önbellek türü | Hesap | Aylık etkisi | Değerlendirme |
|---|---|---|---|
| İstem önbelleği (sistem istemi) | Sabit önek ≈ 295 token < ≈ 1024 token eşiği; görsel her istekte farklı | En iyimser hâliyle −$6.64 (Gemini) | Önek çok kısa; büyük olasılıkla hiç devreye girmez. **Etkisiz** |
| Sonuç önbelleği (aynı ürün) | Popüler ürünler tekrar okunmaz; isabet oranı %30 (varsayım) | Groq: $26 → $18 | Aynı ürünün iki fotoğrafı hiçbir zaman bayt olarak aynı değildir; barkod ile anahtarlanmalı. **Uygulanmadı** (barkod okuma yok) |
| Gömme önbelleği (RAG) | Bileşen adları çok tekrar eder ('süt tozu', 'fındık') | $0.48 → ≈ $0 | Toplamın < %1'i. **Gereksiz** |

## 5. Sonuç

Ölçülen en etkili kaldıraç **model kademesi / sağlayıcı seçimidir**. Düşünme seviyesi orta etkilidir. `max_tokens` maliyet değil risk kaldıracıdır. Önbelleklerden yalnızca barkodla anahtarlanmış sonuç önbelleği anlamlı tasarruf sağlar ve ileride yapılacak işler arasındadır.
Örneklem küçüktür (Gemini'de ücretsiz katman kotası nedeniyle istek sayısı az); sonuçlar yön gösterir.
