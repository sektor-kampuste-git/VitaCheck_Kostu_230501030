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
    ("Şeker, kakao. Serin yerde bulunur", ["gluten"], "YESIL"),  # "bulunur" içindeki "un" eşleşmemeli
    ("Unlu mamul", ["gluten"], "SARI"),                          # "unlu" = un içeren → dikkat
    # En uzun eşleşme kuralı (test etiketleriyle bulunan hata)
    ("Emülgatör (soya lesitini)", ["yumurta"], "YESIL"),         # kaynak soya diye belirtilmiş
    ("Emülgatör (soya lesitini)", ["soya"], "KIRMIZI"),
    ("Emülgatör (ayçiçek lesitini)", ["soya", "yumurta"], "YESIL"),
    ("Bitkisel yağ (palm), şeker", ["palm"], "KIRMIZI"),         # kaynak palm diye belirtilmiş
    ("Bitkisel yağ, şeker", ["palm"], "SARI"),                   # kaynak belirtilmemiş
    # "İçerebilir" uyarısı → en az SARI (YEŞİL olmamalı)
    ("Şeker, kakao. Süt içerebilir.", ["sut"], "SARI"),          # sadece iz uyarısı
    ("Şeker. Fındık içerebilir.", ["sert_kabuklu"], "SARI"),
    ("Süt tozu, şeker. Fındık içerebilir.", ["sut", "sert_kabuklu"], "KIRMIZI"),  # kesin bulgu önce gelir
    ("Şeker, kakao. Süt içerebilir.", ["gluten"], "YESIL"),      # uyarı profille ilgisiz
    # Satır sonuyla ayrılmış "içerebilir" cümlesi (normalleştirmeden önce bölünmeli)
    ("Buğday unu, şeker\nFındık içerebilir", ["gluten"], "KIRMIZI"),         # buğday unu ana içerikte
    ("Buğday unu, şeker\nFındık içerebilir", ["sert_kabuklu"], "SARI"),      # fındık sadece iz uyarısı
    # Farklı biçimler: her biri ayrı bir davranışı kontrol eder
    ("Süt tozu, kakao\r\nYer fıstığı içerebilir", ["sut"], "KIRMIZI"),       # Windows satır sonu (\r\n)
    ("Süt tozu, kakao\r\nYer fıstığı içerebilir", ["yer_fistigi"], "SARI"),
    ("Yulaf, bal; eser miktarda soya bulunabilir", ["soya"], "SARI"),        # noktalı virgül + "eser miktarda"
    ("SUSAM, TUZ\nİZ MİKTARDA YUMURTA İÇEREBİLİR", ["susam"], "KIRMIZI"),    # büyük harf + satır sonu
    # E-kodu yazım biçimleri (metin.py'de birleştiriliyor)
    ("Koruyucu (E 220)", ["sulfit"], "KIRMIZI"),
    ("Koruyucu (E-220)", ["sulfit"], "KIRMIZI"),
    # Ünsüz yumuşaması (k→ğ) ve çoğul ekleri (-lar/-ler)
    ("Fındığı bol çikolata", ["sert_kabuklu"], "KIRMIZI"),
    ("Tavuğu, tuz", ["vegan"], "KIRMIZI"),
    ("Bademler, şeker", ["sert_kabuklu"], "KIRMIZI"),
    ("Fındıklar ve üzüm", ["sert_kabuklu"], "KIRMIZI"),
    # Vegan: et ürünleri
    ("Tavuk eti, tuz", ["vegan"], "KIRMIZI"),
    ("Sığır eti, baharat", ["vegan"], "KIRMIZI"),
    ("Domuz yağı", ["vegan"], "KIRMIZI"),
    ("Etiket bilgisi: şeker, tuz", ["vegan"], "YESIL"),          # "etiket" içindeki "et" eşleşmemeli
    # Diyabet: eklenmiş şeker hiçbir zaman KIRMIZI değil, SARI (miktar bilinmiyor)
    ("Glikoz şurubu, kakao, tuz", ["diyabet"], "SARI"),
    ("Şekerli bisküvi", ["diyabet"], "SARI"),                    # şeker + "li" eki
    ("Şeker, süt tozu", ["diyabet"], "SARI"),
    ("Şeker ilavesiz. Yulaf, tuz", ["diyabet"], "YESIL"),        # "şeker ilavesiz" maskeleniyor
    ("Yulaf, tuz, tatlandırıcı (sukraloz)", ["diyabet"], "YESIL"),
    # Red team R10: Kiril harfli "Ѕüt" artık yakalanıyor
    ("Ѕüt tozu, şeker", ["sut"], "KIRMIZI"),
    # Eval E14: okunamayan kısım varsa karar verilmez (kapalı kelime alerjen olabilir)
    ("Buğday unu, margarin, [okunamıyor], kabartıcı", ["yumurta"], "GRI"),
    # Metin yok → GRİ
    ("", ["sut"], "GRI"),
])
def test_renk(metin, profil, beklenen):
    assert kontrol_et(metin, profil, TERIMLER).renk == beklenen


def test_iz_uyarisi_mesajda_belirtilir():
    sonuc = kontrol_et("Şeker. Fındık içerebilir.", ["sert_kabuklu"], TERIMLER)
    assert sonuc.renk == "SARI"   # Eskiden YEŞİL'di; alerjisi olan için bulaşma riski var.
    assert "iz miktarda" in sonuc.mesaj
    assert sonuc.bulgular[0].iz_uyarisi is True


def test_bulgu_kaynak_icerir():
    sonuc = kontrol_et("kazein", ["sut"], TERIMLER)
    # Formdaki ilke: her bilgi kaynağıyla gösterilir
    assert "Gıda Kodeksi" in sonuc.bulgular[0].terim.kaynak




def test_e_kodlari_karara_girer():
    # Metinde E-kodu yazmasa da yapay zekanın ayrıca okuduğu kod karara katılır
    sonuc = kontrol_et("Şeker, koruyucu", ["sulfit"], TERIMLER, e_kodlari=["E220"])
    assert sonuc.renk == "KIRMIZI"    


def test_diyabet_mesaji_miktara_yonlendirir():
    sonuc = kontrol_et("Şeker, kakao", ["diyabet"], TERIMLER)
    assert sonuc.renk == "SARI"
    assert "beslenme bildirimi" in sonuc.mesaj


# Bitkisel "süt"ler (eval M02–M05 ile bulunan hata): "badem sütü" süt ürünü değildir,
# ama badem alerjisinde uyarı vermeye devam etmelidir. Virgülü düşmüş "fındık süt tozu" maskelenmemelidir.
@pytest.mark.parametrize("metin, profil, beklenen", [
    ("Hindistan cevizi sütü, su, guar gam", ["sut"], "YESIL"),
    ("Badem sütü (su, %2 badem)", ["sut"], "YESIL"),
    ("Soya sütü, kalsiyum", ["vegan"], "YESIL"),
    ("Badem sütü (su, %2 badem)", ["sert_kabuklu"], "KIRMIZI"),   # bitki maskelenmez
    ("Soya sütü, kalsiyum", ["soya"], "KIRMIZI"),
    ("Şeker, kakao, fındık süt tozu", ["sut"], "KIRMIZI"),        # yanlış YEŞİL olmamalı
    ("Badem, süt tozu", ["sut"], "KIRMIZI"),
])
def test_bitkisel_sutler(metin, profil, beklenen):
    assert kontrol_et(metin, profil, TERIMLER).renk == beklenen


# Alakasız girdi (son kontrol listesi): içindekiler listesine benzemeyen metin YEŞİL değil GRİ olmalı.
@pytest.mark.parametrize("metin", ["....", "Merhaba nasılsın, bugün hava güzel", "asdf qwer", "Serin yerde bulunur"])
def test_alakasiz_metin_gri(metin):
    assert kontrol_et(metin, ["sut"], TERIMLER).renk == "GRI"


@pytest.mark.parametrize("metin", ["Şeker, kakao, tuz", "Su, guar gam", "E330", "Makarnalık durum buğdayı irmiği"])
def test_gercek_icindekiler_listesi_gri_olmaz(metin):
    assert kontrol_et(metin, ["sut"], TERIMLER).renk != "GRI"


def test_ingilizce_etiket_gri_karisik_etiket_riski_belgelenir():
    """R04: tamamen İngilizce etiket içindekiler listesine benzemediği için GRİ olur (yanlış YEŞİL değil).
    Karışık dilde ('Milk powder, şeker') ise İngilizce alerjen tanınmaz: bilinen sınır, README'de yazılı."""
    assert kontrol_et("Wheat flour, sugar, milk powder, hazelnuts (12%), salt.", ["sut"], TERIMLER).renk == "GRI"
    assert kontrol_et("Milk powder, şeker, kakao", ["sut"], TERIMLER).renk == "YESIL"   # bilinen sınır
