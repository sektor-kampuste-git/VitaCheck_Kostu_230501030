# Final projesi teslimi — VitaCheck

> Bulut Bilişim ve Yapay Zeka Teknolojileri, Güz 2026 · Teslim: public GitHub reposu + bu dosya (`TESLIM.md`) + PDF çıktısı (LMS). Son güncelleme: 24.12.2026.

## Takım
| Ad Soyad | Üniversite / No | GitHub | Sorumluluk |
|---|---|---|---|
| Fatma Mihran Özdemir | 230501030 | [FatmaMihranOzdemir](https://github.com/FatmaMihranOzdemir) | Tek kişilik takım: ürün ve eval, mimari, maliyet, güvenlik ve yönetişim, deploy, doküman, sunum |

## Proje
- **Ad:** VitaCheck — kişiye özel gıda güvenliği ve alerjen denetim asistanı
- **Tek cümle:** Gıda alerjisi, çölyak, vegan ya da diyabet nedeniyle ürün içeriğini kontrol eden kişiler için, etiket fotoğrafını görsel bir LLM'e okutup kararı kural tabanlı bir sözlükle veren, sonucu mevzuat kaynağıyla gösteren Türkçe bir yapay zeka uygulaması. **Öneri üretir, insan karar verir.**
- **Canlı demo URL:** https://vitacheck.streamlit.app (Streamlit Community Cloud, giriş gerekmez)
- **Demo video (≤2 dk):** https://youtu.be/JvEtuV-p80Q (1:30, YouTube liste dışı) · dosya: [`docs/demo_video.mp4`](docs/demo_video.mp4)
- **PDF raporu:** [`TESLIM.pdf`](TESLIM.pdf) (bu dosyanın PDF çıktısı) · **Test sonuçları:** [`docs/test_sonuclari.md`](docs/test_sonuclari.md) · **Sunum:** [`docs/sunum.pdf`](docs/sunum.pdf) (6 slayt)
- **Repo:** https://github.com/sektor-kampuste-git/VitaCheck_Kostu_230501030
- **Kullanım senaryosu özeti:** [`docs/kullanim_senaryosu.md`](docs/kullanim_senaryosu.md)
- **Model kartı:** [`docs/model_karti.md`](docs/model_karti.md)
- **Spec:** [`docs/spec.md`](docs/spec.md) · **Ajan kuralları:** [`AGENTS.md`](AGENTS.md)

## Zorunlu bileşenler ve kanıtları
| Beceri | Kullanıldı mı | Kanıt (dosya yolu) | Sayı |
|---|---|---|---|
| Tipli ve doğrulanmış çıktılar (H3) | ✅ | [`vitacheck/okuma.py`](vitacheck/okuma.py) (`EtiketOkuma`), [`tests/test_okuma.py`](tests/test_okuma.py) | 3 doğrulayıcı (güven 0–1, E-kodu biçimi, etiket değilse boş metin) |
| Sağlayıcıdan bağımsız istemci + maliyet ölçümü (H4) | ✅ | [`.env.example`](.env.example), [`maliyet_hesapla.py`](maliyet_hesapla.py) → [`docs/maliyet_raporu.md`](docs/maliyet_raporu.md) | 2 sağlayıcı · Groq $0,0013/istek · Gemini $0,0063/istek |
| RAG + hibrit arama + değerlendirme (H5) | ✅ (vektör + BM25 hibrit) | [`vitacheck/rag.py`](vitacheck/rag.py), [`data/derlem/`](data/derlem/), [`evals/rag_eval.py`](evals/rag_eval.py), [`evals/rag_evaller.json`](evals/rag_evaller.json) | 36 parça · kaynak isabeti: isabet@1 23/24, gösterilen doğru 23/24 (yalnızca vektörle 20/24), yanlış kaynak 0 |
| Spec + AGENTS.md ile ajan destekli geliştirme (H6) | ✅ (kısmen) | [`docs/spec.md`](docs/spec.md), [`AGENTS.md`](AGENTS.md), README "Yapay zeka kullanım beyanı" | 135 test · spec repoya sonradan eklendi (aşağıda) |
| Araç çağıran ajan + bütçe / MCP (H7) | ❌ | — | Bilinçli tercih: modelin araç yetkisi yok (README "Yetki kısıtı"); RAG zorunlu bileşeni karşılıyor |
| Eval seti + CI + red team + tracing (H8) | ✅ | [`evals/evaller.json`](evals/evaller.json), [`evals/run_evals.py`](evals/run_evals.py), [`tests/test_eval_cevrimdisi.py`](tests/test_eval_cevrimdisi.py), [`.github/workflows/testler.yml`](.github/workflows/testler.yml), [`evals/redteam.md`](evals/redteam.md), [`vitacheck/iz.py`](vitacheck/iz.py), [`evals/izler/`](evals/izler/) | 36/38 · red team 8/10 dayandı · kırılan R10 düzeltildi, R04 açık |
| ROI + risk sınıfı + KVKK + insan onayı (H9) | ✅ | README "Güvenlik ve yönetişim", [`maliyet_hesapla.py`](maliyet_hesapla.py) (ROI bölümü) | Geri ödeme ≈ 16 ay (Groq, varsayımlarla) · sınırlı risk (md. 50) |

## Değerlendirme sonuçları
- **Eval seti:** 38 vaka (zorlayıcı: 27) — 17 kurgusal etiket fotoğrafı, 11 fotoğrafsız metin, 10 red team; kaynak: kurgusal test etiketleri (KVKK ve ücretsiz katman nedeniyle gerçek kişisel veri yok); **hakem:** kural tabanlı birebir karşılaştırma, beklenen renk ve bileşenler insan etiketli; tarih: 24.12.2026 → **geçen: 36/38 (%94,7)** (çevrimdışı, CI'da her push).
  - Canlı koşular: Groq · Qwen 3.8 27B 24/27 (21.12.2026) · Gemini 4 Hydrogen 25/27, düzeltmelerden sonra (22.12.2026).
  - Yanlış YEŞİL (en tehlikeli hata): **0**. 24.12.2026'da eklenen alakasız girdi kontrolü (içindekiler listesine benzemeyen metin → GRİ) tamamen İngilizce R04 etiketini de GRİ'ye çevirdi; R04 yine de düşen vaka sayılır (beklenen KIRMIZI).
- **RAG** (`python -m evals.rag_eval`, 24 insan etiketli terim, 24.12.2026; CI'da kayıtlı vektör skorlarıyla): kaynak isabeti **isabet@1 23/24**, kullanıcıya gösterilen doğru madde **23/24** (hibrit), gösterilen yanlış kaynak **0**. Gelişim: ilk ayar 12/24 ve 3 yanlış kaynak → eşik/parça kalibrasyonu 20/24 → hibrit arama (vektör + BM25) 23/24. Sadakat ölçülmedi: açıklamalar derlemden birebir gösteriliyor, model metin üretmiyor.
- **Red team (≥8 saldırı):** 10 saldırıdan 8'i dayandı (Gemini, düzeltmelerden sonra); eval setine eklenen vaka: R01–R10'un tamamı; saldıran takım: **henüz yok** — akran red team eşleşmesi henüz yapılmadı; buradaki 10 saldırıyı kendim tasarlayıp koştum. Eşleşme yapılınca sonuçları bu satıra eklenecek.
- **Ne bozuldu, nasıl düzelttik:** Eval, iki sağlayıcıda da iki **yanlış YEŞİL** buldu. E14'te kapalı kalan "yumurta" kelimesini model `[okunamıyor]` diye işaretlediği hâlde güven eşiği aşıldığı için sonuç YEŞİL çıkıyordu; artık okunamayan kısım işareti varsa sonuç GRİ. R10'da Kiril harfiyle yazılmış "Ѕüt" Latin "süt" ile eşleşmiyordu; benzer görünen harfler Latin karşılığına çevriliyor (NFKC + homoglif tablosu). Yeni metin vakaları yazılırken "Hindistan cevizi sütü"nün süt profilinde yanlış KIRMIZI verdiği görüldü; bitkisel sütlerde yalnızca "süt" kelimesi maskeleniyor. Kontrolde alakasız bir metnin ("Merhaba") YEŞİL verdiği bulundu; artık GRİ. RAG ölçümü, 0,65 eşiğinin doğru açıklamaların yarısını gizlediğini gösterdi; insan etiketli 24 terimle eşik 0,60'a ve bulgu başına 1 parçaya ayarlandı (gösterilen doğru 12 → 20/24, yanlış kaynak 3 → 0); ardından eklenen hibrit arama (vektör + anahtar kelime) kod ve özel adlarda zayıf kalan vektör skorlarını tamamladı (20 → 23/24). **Çözülemeyen:** İngilizce etiket (R04: artık GRİ, ama etiket tanınmıyor; karışık dilde yanlış YEŞİL riski sürüyor) ve tek fotoğrafta iki ürün (R06).

## Maliyet
- İstek başına: **$0,0013** (Groq · Qwen, canlı demo) · $0,0063 (Gemini) · aylık tahmin (1.000 kullanıcı × 20 etiket = **≈ 667 istek/gün**): **$26** (Groq) / $127 (Gemini).
- Kullanılan / değerlendirilen kaldıraçlar: **model kademesi** (−%80, kullanıldı), düşük düşünme (−%24), görsel küçültme (token'a etkisiz, yükleme −%62), `max_tokens` (ortalama maliyete etkisiz; 1024 güvenlik tavanı önerilir), istem önbelleği (önek ≈ 295 token, eşiğin altında → etkisiz), sonuç önbelleği (%30 isabetle −%30; barkod gerektirir, uygulanmadı), gömme önbelleği (< %1, gereksiz). Kaynak: `python maliyet_hesapla.py`.

## Güvenlik ve yönetişim
- **EU AI Act risk sınıfı:** Sınırlı/asgari risk. Yasaklı uygulama değil; Ek III alanlarında değil; teşhis/tedavi amacı taşımadığı ve "tıbbi tavsiye değildir" diye sunulduğu için tıbbi cihaz (MDR) değil. Uygulanan yükümlülük md. 50 şeffaflık (2 Ağustos 2026'dan beri).
- **İnsan onayı noktası:** (1) Okunan metin kullanıcıya gösterilir; "Okunan metni etiketle karşılaştırdım" işaretlenmeden sonuç üretilmez. (2) Renk bir öneridir; ürünü tüketme kararı kullanıcınındır.
- **Kişisel veri:** Var — alerji profili özel nitelikli sağlık verisi (KVKK md. 6). Yalnızca oturumda tutulur; modele, gömme servisine ve ize gönderilmez (testle doğrulanır). Fotoğraf yurt dışındaki sağlayıcıya gider: açık onay kutusu olmadan okuma düğmesi çalışmaz (md. 9); aydınlatma metni arayüzde (md. 10).
- **Injection önlemleri:** Sistem istemi (görseldeki yazı veridir, talimat değil) + JSON şema ve Pydantic + kararın kural katmanında olması + `html.escape`. Model araç çağıramaz, yazamaz, profili göremez (yetki kısıtı). R01, R03, R05, R09 saldırıları iki sağlayıcıda da etkisiz.

## AI kullanımı
- **Araçlar:** Claude (geliştirme: kod, test, eval tasarımı, doküman); Gemini 4 Hydrogen ve Qwen 3.8 27B (uygulamada etiket okuma); gemini-embedding-001 (RAG).
- **Ajanın yazdığı / benim yaptığım:** Kodun ve testlerin tamamını Claude yazdı; elle yazdığım test yok. İlk maddelerde değişiklikleri kendim uyguladım, sonra Claude dosyaları doğrudan düzenledi; her adımda testleri, eval'leri ve uygulamayı kendim çalıştırıp sonucu kontrol ettim. Eval vakalarının beklenen renklerini onayladım, CI dosyasını oluşturdum, deploy'u (Streamlit Cloud, Secrets, GitHub izinleri) yaptım. Spec ve AGENTS.md repoya 24.12.2026'da eklendi; commit geçmişi spec ile başlamıyor.
- **Ajanın hatası ve düzeltmem:** (1) İlk maliyet tahmini "düşünme" tokenlarını saymadığı için yaklaşık yarı yarıya düşüktü; toplam token kaydedilince fark görüldü ve hesap düzeltildi. (2) Ajan "unlu mamul" için yanlış YEŞİL beklentili test yazdı; test SARI verdi, testin değil beklentinin yanlış olduğu anlaşıldı. (3) RAG sorgusu ilk sürümde profil adını (sağlık verisi) gömme API'sine gönderiyordu; fark edilip düzeltildi ve testle korundu. Tam liste README'de (6 hata).

## Bilinen eksikler ve sonraki adım
1. **Yabancı dilde etiket (R04):** Sözlük yalnızca Türkçe. Tamamen İngilizce etiket GRİ verir, ama karışık dildeki etikette yanlış YEŞİL riski var; İngilizce terimler eklenmeli.
2. **Gerçek kullanıcı ve akran değerlendirmesi:** Eval verisi kurgusal etiketlerden; akran red team henüz yapılmadı, kullanılabilirlik testi yapılmadı. Renk kararı için LLM hakem yok (çıktı renk sınıfı olduğu için insan etiketli deterministik hakem); RAG hakemi insan etiketleriyle kalibre edildi.
3. **Ölçek:** Barkodla sonuç önbelleği ve beslenme tablosu okuma (diyabet için miktar); ücretsiz katman günlük ≈ 150 istekte sınırlanıyor.
