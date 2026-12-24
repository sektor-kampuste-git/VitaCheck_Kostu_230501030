# tests/test_iz.py: yerel iz (trace) kaydının testleri — ağ ve yapay zeka gerekmez
import json

import pytest

from vitacheck.iz import Iz, okuma_bilgisi
from vitacheck.okuma import EtiketOkuma


def test_adimlar_sure_ve_durumla_kaydedilir():
    iz = Iz("deneme")
    with iz.adim("karar", kisit_sayisi=2) as adim:
        adim["renk"] = "KIRMIZI"
    a = iz.adimlar[0]
    assert a["ad"] == "karar" and a["durum"] == "tamam" and a["renk"] == "KIRMIZI"
    assert a["sure_ms"] >= 0


def test_hata_kaydedilir_ve_yukari_iletilir():
    iz = Iz("deneme")
    with pytest.raises(ZeroDivisionError):
        with iz.adim("okuma"):
            1 / 0
    assert iz.adimlar[0]["durum"] == "hata"
    assert iz.adimlar[0]["hata_turu"] == "ZeroDivisionError"


def test_iz_json_lines_dosyasina_eklenir(tmp_path):
    dosya = tmp_path / "izler.jsonl"
    for _ in range(2):
        iz = Iz("deneme", saglayici="Groq")
        with iz.adim("karar"):
            pass
        iz.kaydet(dosya)
    satirlar = dosya.read_text(encoding="utf-8").splitlines()
    assert len(satirlar) == 2
    kayit = json.loads(satirlar[0])
    assert kayit["saglayici"] == "Groq" and kayit["adimlar"][0]["ad"] == "karar"
    assert len(kayit["iz_id"]) == 12


@pytest.mark.parametrize("alan", ["profil", "icindekiler_metni", "foto", "api_key"])
def test_gizli_alanlar_ize_yazilamaz(alan):
    """KVKK: profil, etiket metni, fotoğraf ve anahtar ize giremez."""
    iz = Iz("deneme")
    with pytest.raises(ValueError):
        with iz.adim("karar", **{alan: "x"}):
            pass
    with pytest.raises(ValueError):
        Iz("deneme", **{alan: "x"})


def test_with_icinde_eklenen_gizli_alan_da_engellenir():
    iz = Iz("deneme")
    with pytest.raises(ValueError):
        with iz.adim("karar") as adim:
            adim["profil"] = ["sut"]


def test_okuma_bilgisi_metni_icermez():
    okuma = EtiketOkuma(etiket_mi=True, icindekiler_metni="Şeker, süt tozu", okuma_guveni=0.9,
                        e_kodlari=["E322"], model="test-model", girdi_token=1000, cikti_token=80,
                        toplam_token=1300)
    bilgi = okuma_bilgisi(okuma)
    assert "Şeker, süt tozu" not in json.dumps(bilgi, ensure_ascii=False)
    assert bilgi["karakter_sayisi"] == 15 and bilgi["e_kodu_sayisi"] == 1 and bilgi["guvenilir"] is True


def test_okuma_maliyeti_ize_yazilir():
    okuma = EtiketOkuma(etiket_mi=True, icindekiler_metni="Şeker", okuma_guveni=0.9,
                        model="qwen/qwen3.8-27b", girdi_token=1_000_000, cikti_token=0, toplam_token=1_000_000)
    assert okuma_bilgisi(okuma)["maliyet_usd"] == 0.8      # 1M girdi × $0,80


def test_bilinmeyen_modelin_maliyeti_bos():
    okuma = EtiketOkuma(etiket_mi=True, icindekiler_metni="Şeker", okuma_guveni=0.9, model="baska-model")
    assert okuma_bilgisi(okuma)["maliyet_usd"] is None


def test_okuma_izi_istem_surumunu_icerir():
    """Denetim izi: hangi istem sürümüyle okunduğu ize yazılır."""
    from vitacheck.okuma import ISTEM_SURUMU
    okuma = EtiketOkuma(etiket_mi=True, icindekiler_metni="Şeker", okuma_guveni=0.9, model="qwen/qwen3.8-27b")
    assert okuma_bilgisi(okuma)["istem_surumu"] == ISTEM_SURUMU and len(ISTEM_SURUMU) == 8
