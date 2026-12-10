# tests/test_kurallar.py
# Kural katmanının farklı durumlarda doğru rengi verdiğini kontrol eder.
# Bu testler formdaki "eval seti"nin ilk adımı: girdi → beklenen sonuç.

import pytest

from vitacheck.kurallar import kontrol_et, terimleri_yukle

# Sözlüğü bir kez yükleyip tüm testlerde kullanıyoruz.
TERIMLER = terimleri_yukle()


# @pytest.mark.parametrize: aynı testi farklı girdilerle tekrar tekrar çalıştırır.
# Her satır: (etiket metni, profil, beklenen renk)
@pytest.mark.parametrize("metin, profil, beklenen", [
    # Kesin eşleşmeler → KIRMIZI
    ("Şeker, SÜT TOZU, kakao", ["sut"], "KIRMIZI"),             # büyük harf + Türkçe karakter
    ("Bitter çikolata (sütlü)", ["sut"], "KIRMIZI"),             # Türkçe ek: süt + lü
    ("PEYNİR ALTI SUYU TOZU, tuz", ["sut"], "KIRMIZI"),          # büyük İ
    ("Buğday unu, maya, tuz", ["gluten"], "KIRMIZI"),
    ("Jelatin, şeker, aroma", ["vegan"], "KIRMIZI"),
    ("Yumurta tozu, un", ["vegan"], "KIRMIZI"),                  # vegan, yumurtayı da kapsar
    # Belirsiz eşleşmeler → SARI
    ("Un, şeker, tuz", ["gluten"], "SARI"),                      # hangi un olduğu belli değil
    ("Kakao, lesitin, şeker", ["soya"], "SARI"),
    ("fistik parcalari", ["yer_fistigi"], "SARI"),               # Türkçe karakteri düşmüş okuma
    # Uygun → YEŞİL
    ("Pirinç unu, şeker", ["gluten"], "YESIL"),                  # glutensiz un, maskeleniyor
    ("Hindistan cevizi, şeker", ["sert_kabuklu"], "YESIL"),      # ceviz değil
    ("Şeker, kakao, tuz", ["sut", "gluten"], "YESIL"),
    ("Şeker, kakao. Süt içerebilir.", ["sut"], "YESIL"),         # sadece iz uyarısı
    ("Serin yerde bulunur", ["gluten"], "YESIL"),                # "bulunur" içindeki "un" eşleşmemeli
    ("Unlu mamul", ["gluten"], "SARI"),                          # "unlu" = un içeren → dikkat
    # En uzun eşleşme kuralı (test etiketleriyle bulunan hata)
    ("Emülgatör (soya lesitini)", ["yumurta"], "YESIL"),         # kaynak soya diye belirtilmiş
    ("Emülgatör (soya lesitini)", ["soya"], "KIRMIZI"),
    ("Emülgatör (ayçiçek lesitini)", ["soya", "yumurta"], "YESIL"),
    ("Bitkisel yağ (palm), şeker", ["palm"], "KIRMIZI"),          # kaynak palm diye belirtilmiş
    ("Bitkisel yağ, şeker", ["palm"], "SARI"),                    # kaynak belirtilmemiş
    # Metin yok → GRİ
    ("", ["sut"], "GRI"),
])
def test_renk(metin, profil, beklenen):
    assert kontrol_et(metin, profil, TERIMLER).renk == beklenen


def test_iz_uyarisi_mesajda_belirtilir():
    sonuc = kontrol_et("Şeker. Fındık içerebilir.", ["sert_kabuklu"], TERIMLER)
    assert sonuc.renk == "YESIL"
    assert "iz miktarda" in sonuc.mesaj
    assert sonuc.bulgular[0].iz_uyarisi is True


def test_bulgu_kaynak_icerir():
    sonuc = kontrol_et("kazein", ["sut"], TERIMLER)
    # Formdaki ilke: her bilgi kaynağıyla gösterilir
    assert "Gıda Kodeksi" in sonuc.bulgular[0].terim.kaynak
