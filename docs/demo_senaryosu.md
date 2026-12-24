# Demo videosu

**Teslim videosu (1:30):** https://youtu.be/JvEtuV-p80Q (YouTube, liste dışı) · **Sunum kesiti (0:45):** yalnızca canlı demo bölümü, sunumda yerel dosyadan oynatılır.

Video, proje belgesindeki yapıyı izler: problem 15 sn → demo 45 sn → eval ve maliyet 20 sn → sınırlar 10 sn. Ses yoktur; adımlar ekranda altyazıyla anlatılır.

| Süre | Bölüm | Ekranda |
|---|---|---|
| 0:00–0:15 | Problem | Alerjenlerin etikette farklı adlarla yazılması; 14 alerjen, ayda ≈ 20 etiket, etiket başına ≈ 2 dk |
| 0:15–1:00 | Canlı demo (vitacheck.streamlit.app, Groq · Qwen 3.8 27B) | 1) Profil: süt · 2) `tests/etiketler/1_kakaolu_biskuvi.jpg` yüklenir, yurt dışı aktarım onaylanır · 3) Okuma: “1,7 sn · 1215 token · ≈ $0,0014” · 4) Okunan metin onaylanır · 5) 🔴 KIRMIZI: süt tozu ve peynir altı suyu, TGK Ek-1 Madde 7 · 6) İz tablosu: model, istem sürümü, token, maliyet |
| 1:00–1:20 | Eval ve maliyet | 36/38 eval · RAG 23/24 · red team 8/10 · $0,0013/istek (≈ $26/ay) · ne bozuldu ve nasıl düzeltildi |
| 1:20–1:30 | Sınırlar | İngilizce etiket (R04), tek fotoğrafta iki ürün (R06), diyabette şeker miktarı |

Canlı demo kaydı 24.12.2026'da alındı (69 sn) ve 45 saniyeye hızlandırıldı; başlık kartları ve altyazılar sonradan eklendi. Video dosyaları depoya konmaz (`video/` klasörü `.gitignore`'da).
