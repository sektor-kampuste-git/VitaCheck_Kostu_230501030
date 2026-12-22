# tests/test_okuma.py
# Yapay zekaya hiç istek atmadan, modelin cevabını DOĞRULAYAN kodu test eder.
# Modelin döndürebileceği hatalı cevapları taklit edip Pydantic'in yakaladığını kontrol ediyoruz.

import json

import pytest

import base64
import io

import httpx
import openai
from PIL import Image

from vitacheck.okuma import FotografHatasi, cevabi_coz, fotografi_hazirla, hata_mesaji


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


def test_okunamayan_kisim_varsa_guven_yuksek_olsa_da_guvenilmez():
    # Eval E14: Gemini güveni 0,65 verdi ama metne "[okunamıyor]" yazdı → güvenilir sayılmamalı
    metin = "Buğday unu, şeker, margarin (palm yağı, su, tuz), [okunamıyor]artıcı, vanilin."
    assert not cevabi_coz(_cevap(okuma_guveni=0.65, icindekiler_metni=metin)).guvenilir_mi()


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



# --- Fotoğraf hazırlama ---

def _jpeg(genislik, yukseklik, yon=None):
    """Test için JPEG üretir; yon verilirse EXIF'e "döndürme" bilgisi yazar (telefonlar gibi)."""
    resim = Image.new("RGB", (genislik, yukseklik), "white")
    exif = Image.Exif()
    if yon:
        exif[0x0112] = yon          # 0x0112 = Orientation etiketi; 6 = "90° saat yönünde döndür"
    tampon = io.BytesIO()
    resim.save(tampon, format="JPEG", exif=exif)
    return tampon.getvalue()


def _boyut(data_url):
    return Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).size


def test_telefon_fotografi_exif_yonune_gore_dondurulur():
    # 400x200 kaydedilmiş ama EXIF "90° döndür" diyor → model 200x400 (dik) görmeli
    assert _boyut(fotografi_hazirla(_jpeg(400, 200, yon=6))) == (200, 400)


def test_buyuk_dosya_reddedilir():
    with pytest.raises(FotografHatasi):
        fotografi_hazirla(b"0" * (11 * 1024 * 1024))


def test_fotograf_olmayan_dosya_anlasilir_hata_verir():
    with pytest.raises(FotografHatasi):
        fotografi_hazirla(b"bu bir fotograf degil")


# --- Hata mesajları: hata SINIFINA göre seçilir ---

def _api_hatasi(sinif, kod):
    istek = httpx.Request("POST", "https://ornek.test/v1/chat/completions")
    return sinif("hata", response=httpx.Response(kod, request=istek), body=None)


@pytest.mark.parametrize("hata, beklenen", [
    (_api_hatasi(openai.RateLimitError, 429), "429"),
    (_api_hatasi(openai.AuthenticationError, 401), "LLM_API_KEY"),
    (_api_hatasi(openai.NotFoundError, 404), "LLM_MODEL"),
    (_api_hatasi(openai.InternalServerError, 503), "yoğun"),
    (openai.APIConnectionError(request=httpx.Request("POST", "https://ornek.test")), "bağlanılamadı"),
    (FotografHatasi("Fotoğraf çok büyük (en fazla 10 MB)."), "çok büyük"),
    (ValueError("Model cevabı beklenen biçimde değil"), "beklenen biçimde"),
])
def test_hata_mesaji_hata_turune_gore(hata, beklenen):
    assert beklenen in hata_mesaji(hata)
