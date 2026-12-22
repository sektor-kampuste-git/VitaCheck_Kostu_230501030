# tests/test_veritabani.py
# Veritabanının sözlük değişince otomatik yeniden üretildiğini kontrol eder.
# monkeypatch: testte bir değişkeni geçici olarak değiştirir, test bitince eski hâline döner.
# tmp_path: pytest'in her test için verdiği geçici klasör (gerçek data/ klasörüne dokunmayız).

from vitacheck import veritabani


def test_sozluk_degisince_veritabani_yeniden_uretilir(monkeypatch, tmp_path):
    monkeypatch.setattr(veritabani, "VERITABANI_YOLU", tmp_path / "deneme.db")
    assert not veritabani.guncel_mi()            # dosya yok

    veritabani.hazirla()
    assert veritabani.guncel_mi()                # yeni üretildi

    # Sözlüğe yeni bir terim eklenmiş gibi yap → eski veritabanı artık güncel değil
    yeni_terimler = veritabani.TERIMLER + [("deneme terimi", "sut", "kesin", None)]
    monkeypatch.setattr(veritabani, "TERIMLER", yeni_terimler)
    assert not veritabani.guncel_mi()

    veritabani.hazirla()                         # yeniden üretir
    assert veritabani.guncel_mi()


def test_surum_meta_tablosunda_yoksa_guncel_sayilmaz(monkeypatch, tmp_path):
    # Eski sürüm veritabanlarında meta tablosu yoktu; bunlar da yeniden üretilmeli
    import sqlite3
    yol = tmp_path / "eski.db"
    sqlite3.connect(yol).close()                 # boş, meta tablosu olmayan dosya
    monkeypatch.setattr(veritabani, "VERITABANI_YOLU", yol)
    assert not veritabani.guncel_mi()
