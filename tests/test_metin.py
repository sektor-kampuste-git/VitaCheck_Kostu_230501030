# tests/test_metin.py
# pytest bu dosyadaki "test_" ile başlayan fonksiyonları otomatik bulur ve çalıştırır.
# "assert" satırı: koşul doğruysa sessizce geçer, yanlışsa testi KIRMIZI yapar.

from vitacheck.metin import normalize_et, ascii_katla


def test_buyuk_i_harfleri_turkce_kucultulur():
    # İngilizce kuralla "FISTIK".lower() = "fistik" olurdu; biz "fıstık" bekliyoruz
    assert normalize_et("FISTIK") == "fıstık"
    assert normalize_et("PEYNİR") == "peynir"
    assert normalize_et("SÜT TOZU") == "süt tozu"


def test_fazla_bosluklar_temizlenir():
    assert normalize_et("  peynir   altı\nsuyu ") == "peynir altı suyu"


def test_ayri_yazilmis_noktalar_birlestirilir():
    # "u" + birleşen iki nokta işareti (U+0308): ekranda "ü" görünür ama iki karakterdir
    ayri_yazilmis = "su\u0308t"
    assert normalize_et(ayri_yazilmis) == "süt"


def test_turkce_karakterler_ascii_ye_katlanir():
    assert ascii_katla("Fıstık Ezmesi") == "fistik ezmesi"
    assert ascii_katla("SÜLFİT") == "sulfit"
    assert ascii_katla("Çavdar, Buğday") == "cavdar, bugday"


def test_bos_metin():
    assert normalize_et("") == ""
    assert normalize_et(None) == ""



def test_e_kodu_birlesir():
    # Etiketlerdeki farklı E-kodu yazımları tek biçime gelmeli
    for girdi in ["E 220", "E-220", "E–220", "E220"]:
        assert normalize_et(girdi) == "e220"
    assert normalize_et("Koruyucu (E 220)") == "koruyucu (e220)"    