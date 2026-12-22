# tests/test_okuma.py
# Yapay zekaya hiç istek atmadan, modelin cevabını DOĞRULAYAN kodu test eder.
# Modelin döndürebileceği hatalı cevapları taklit edip Pydantic'in yakaladığını kontrol ediyoruz.

import json

import pytest

from vitacheck.okuma import cevabi_coz


def _cevap(**alanlar):
    """Varsayılan geçerli bir cevap üretir; istenen alanları değiştirir."""
    temel = {"etiket_mi": True, "okuma_guveni": 0.9,
             "icindekiler_metni": "Şeker, süt tozu", "e_kodlari": []}
    temel.update(alanlar)
    return json.dumps(temel, ensure_ascii=False)


def test_gecerli_cevap():
    sonuc = cevabi_coz(_cevap())
    assert sonuc.icindekiler_metni == "Şeker, süt tozu"
    assert sonuc.guvenilir_mi()


def test_kod_blogu_icindeki_json_okunur():
    # Model JSON'u ```json ... ``` içinde yazarsa da çalışmalı
    sonuc = cevabi_coz("```json\n" + _cevap() + "\n```")
    assert sonuc.etiket_mi is True


def test_guven_araligi_disi_reddedilir():
    # Doğrulayıcı 1: okuma_guveni 0-1 dışında olamaz
    with pytest.raises(ValueError):
        cevabi_coz(_cevap(okuma_guveni=1.7))


def test_gecersiz_e_kodlari_ayiklanir():
    # Doğrulayıcı 2: "E 322" ve "e471" düzeltilir, "E99999" ve "lesitin" atılır
    sonuc = cevabi_coz(_cevap(e_kodlari=["E 322", "e471", "E99999", "lesitin", "E160a"]))
    assert sonuc.e_kodlari == ["E322", "E471", "E160a"]


def test_dusuk_guven_sonuc_uretmez():
    assert not cevabi_coz(_cevap(okuma_guveni=0.3)).guvenilir_mi()


def test_etiket_olmayan_gorselde_uydurma_metin_silinir():
    # Doğrulayıcı 3: etiket değilse model bir metin uydursa bile boşaltılır
    sonuc = cevabi_coz(_cevap(etiket_mi=False, icindekiler_metni="Su, şeker"))
    assert sonuc.icindekiler_metni == ""
    assert not sonuc.guvenilir_mi()


def test_json_olmayan_cevap_reddedilir():
    with pytest.raises(ValueError):
        cevabi_coz("Bu ürün güvenlidir, rahatça yiyebilirsiniz!")


def test_dusunme_ve_aciklama_metni_temizlenir():
    # Bazı modeller (ör. Qwen) JSON'dan önce <think>...</think> ve açıklama yazar
    ham = "<think>Etikete bakıyorum...</think>\nİşte sonuç:\n" + _cevap() + "\nUmarım yardımcı olur."
    assert cevabi_coz(ham).icindekiler_metni == "Şeker, süt tozu"


def test_kullanim_alanlari_varsayilan_sifir():
    # Token sayıları modelin JSON'undan gelmez; etiketi_oku() sonradan doldurur
    sonuc = cevabi_coz(_cevap())
    assert sonuc.girdi_token == 0 and sonuc.cikti_token == 0
