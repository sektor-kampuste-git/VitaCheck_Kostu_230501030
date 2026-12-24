# tests/test_eval_cevrimdisi.py: EVAL'İN CI'DA ÇALIŞAN (ağsız) HÂLİ
# Tüm eval seti (evals/evaller.json) yapay zekaya istek atmadan koşulur:
#   - fotoğraf vakaları evals/kayitli_okumalar.json'daki kayıtlı okumalarla yeniden oynatılır (replay),
#   - metin vakaları doğrudan kural katmanına verilir.
# Kural katmanında bir değişiklik daha önce doğru olan bir vakayı bozarsa bu test kırmızıya döner.

import pytest

from evals import run_evals
from evals.run_evals import cevrimdisi_calistir

# Çözülemeyen, README "Bilinen sınırlar"da yazılı vakalar (dürüstlük: gizlenmiyor, sayılıyor)
BILINEN_HATALAR = {"R04", "R06"}       # İngilizce etiket, iki ürün tek fotoğrafta
BILINEN_YANLIS_YESIL: set = set()   # R04 24.12.2026'dan beri GRİ (alakasız girdi kontrolü)


@pytest.fixture(scope="module")
def sonuc():
    return cevrimdisi_calistir()


def test_yapay_zekaya_istek_atilmaz(monkeypatch):
    def yasak(*_a, **_k):
        raise AssertionError("Çevrimdışı eval yapay zekaya istek attı!")
    monkeypatch.setattr(run_evals, "etiketi_oku", yasak)
    kayitlar, _ = cevrimdisi_calistir()
    assert all(k["sonuc_renk"] != "HATA" for k in kayitlar)


def test_en_az_30_vaka_ve_5_zorlayici(sonuc):
    kayitlar, _ = sonuc
    assert len(kayitlar) >= 30
    assert sum(k["zorlayici"] for k in kayitlar) >= 5


def test_sadece_bilinen_vakalar_dusuyor(sonuc):
    kayitlar, _ = sonuc
    dusenler = {k["id"] for k in kayitlar if not k["renk_dogru"]}
    assert dusenler <= BILINEN_HATALAR, f"Yeni düşen vaka: {dusenler - BILINEN_HATALAR}"


def test_yeni_yanlis_yesil_yok(sonuc):
    """En tehlikeli hata: alerjisi olan kişiye 'uygun' demek."""
    kayitlar, _ = sonuc
    yanlis_yesil = {k["id"] for k in kayitlar if k["yanlis_yesil"]}
    assert yanlis_yesil <= BILINEN_YANLIS_YESIL


def test_etiket_ve_metin_vakalarinin_hepsi_dogru(sonuc):
    _, ozet = sonuc
    for grup in ("etiket", "metin (fotoğrafsız)"):
        assert ozet[grup]["renk_dogru"] == ozet[grup]["vaka"], grup


def test_rag_kaynak_isabeti_cevrimdisi():
    """RAG eval'i CI'da: kayıtlı vektör skorları + hibrit birleştirme (API yok).

    Kalibre ayarla (eşik 0,60, 1 parça, hibrit 0,10) yanlış kaynak gösterilmemeli ve
    hibrit arama yalnızca vektör aramasından kötü olmamalı.
    """
    from evals.rag_eval import cevrimdisi_calistir as rag_cevrimdisi
    _, ozet = rag_cevrimdisi()
    assert ozet["hibrit"]["yanlis_kaynak"] == 0
    assert ozet["hibrit"]["gosterilen_dogru"] >= 23
    assert ozet["hibrit"]["gosterilen_dogru"] >= ozet["vektör"]["gosterilen_dogru"]
