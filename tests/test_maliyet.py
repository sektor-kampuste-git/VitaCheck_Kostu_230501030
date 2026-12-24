# tests/test_maliyet.py: maliyet_hesapla.py'nin hesap mantığı — ağ gerekmez
import maliyet_hesapla as m


def test_istek_maliyeti_fiyat_tablosuyla_hesaplanir():
    # 1M girdi × $0,80 + 1M çıktı × $4,00 = $4,80
    assert abs(m.istek_maliyeti("qwen/qwen3.8-27b", 1_000_000, 1_000_000) - 4.80) < 1e-9


def test_dusunmesi_olculen_istekler_tercih_edilir():
    """Düşünme ölçülmemiş istekler maliyeti düşük gösterir; ölçülenler varsa sadece onlar kullanılır."""
    olcumler = [{"girdi": 1400, "cikti": 80, "ucretli": 80, "dusunme_olculdu": False},
                {"girdi": 1400, "cikti": 90, "ucretli": 500, "dusunme_olculdu": True}]
    o = m.ozet(olcumler)
    assert o["ucretli"] == 500 and o["n_ucretli"] == 1 and o["n"] == 2


def test_cevrimdisi_kosular_olcume_katilmaz():
    for olcumler in m.olcumleri_topla().values():
        assert not any("cevrimdisi" in o["dosya"] for o in olcumler)


def test_rapor_tum_kaldiraclari_icerir():
    metin = m.rapor(1000, 20, 0.3)
    for baslik in ("İstek başı ve aylık maliyet", "Model kademesi", "max_tokens", "Önbellek"):
        assert baslik in metin
