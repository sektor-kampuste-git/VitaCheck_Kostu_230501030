# AGENTS.md — VitaCheck üzerinde çalışan yapay zeka ajanları için kurallar

Bu dosya, projede kod yazan yapay zeka ajanlarının (Claude vb.) uyması gereken kuralları içerir. Ürün gereksinimleri: [`docs/spec.md`](docs/spec.md).

## Proje
Gıda etiketi fotoğrafını okuyup kullanıcının alerji/diyet profiline göre renk önerisi üreten Türkçe Streamlit uygulaması. **Öneri üretir, insan karar verir.**

## Komutlar (proje kökünde, `.venv` açıkken)
```bash
pip install -r requirements.txt
python -m pytest -q                       # ağsız testler; her değişiklikten sonra çalıştır
python -m evals.run_evals --cevrimdisi    # API'siz eval (kayıtlı okumalarla)
python -m evals.run_evals E01 R10         # canlı eval (API kotası harcar; gerekmedikçe çalıştırma)
python -m evals.rag_eval --cevrimdisi     # API'siz RAG kaynak isabeti (kayıtlı vektör skorlarıyla)
python maliyet_hesapla.py                 # maliyet raporu
streamlit run app.py
```

## Değiştirilemez kurallar
1. **Karar modelde değil:** Renk yalnızca `vitacheck/kurallar.py` içinde verilir. Model çıktısına "güvenli/uygun" gibi bir karar alanı ekleme.
2. **Şüphede GRİ ya da SARI:** Hiçbir değişiklik yanlış YEŞİL üretmemeli. Yeni bir maskeleme ya da istisna eklerken "virgülü düşmüş" ve "Türkçe karakteri düşmüş" okumaları da test et.
3. **RAG rengi değiştirmez:** `rag.py` yalnızca açıklama döndürür.
4. **Gizlilik:** Profil (sağlık verisi) yapay zeka sağlayıcısına, gömme servisine ve ize gönderilmez. Fotoğraf saklanmaz. Ize yalnızca sayısal/teknik alanlar yazılır (`iz.YASAK_ALANLAR`).
5. **Anahtarlar:** Yalnızca `.env` (yerel) ve Streamlit Secrets. Koda, teste, örneğe ya da commit'e anahtar yazma; `.env` dosyasını asla commit'leme.
6. **Sağlayıcı bağımsızlığı:** Model adı ya da URL koda gömülmez; `LLM_*` ve `EMBED_*` ortam değişkenleri kullanılır.
7. **Arayüz/mantık ayrımı:** `app.py` yalnızca ekranla ilgilenir; mantık `vitacheck/` modüllerinde.

## Kod düzeni
- Türkçe adlar ve Türkçe açıklayıcı yorumlar (öğrenci projesi; her satır anlatılabilir olmalı).
- Her yeni kural ya da düzeltme için `tests/` altında test; eval'in bulduğu hata `evals/evaller.json`'a vaka olarak eklenir.
- Sözlük değişince veritabanı açılışta kendiliğinden yenilenir (`veritabani.hazirla`); `data/vitacheck.db` commit'lenmez.
- Ölü kod bırakma; kullanılmayan fonksiyonu sil.

## Belgeler
Davranış değişirse README (eval tablosu, maliyet, bilinen sınırlar), `TESLIM.md`, `docs/model_karti.md` güncellenir. Sayılar betik çıktısından alınır (`run_evals`, `maliyet_hesapla.py`), elle tahmin edilmez.
