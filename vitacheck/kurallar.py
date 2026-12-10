# vitacheck/kurallar.py
# KURAL KATMANI: Etiketteki içindekiler metnini kullanıcının profiliyle karşılaştırır
# ve YEŞİL / SARI / KIRMIZI / GRİ sonuç üretir.
#
# Formdaki ilke: KARARI YAPAY ZEKA VERMEZ, bu dosyadaki kurallar verir.
# Yapay zeka sadece fotoğraftaki yazıyı okuyacak; okunan metin buraya gelecek.
# Bu sayede her kararın nedeni açık, test edilebilir ve tekrarlanabilir.

import re
from dataclasses import dataclass, field  # Basit veri kutuları tanımlamak için (Python'da hazır)

from vitacheck.metin import ascii_katla
from vitacheck.veritabani import VERITABANI_YOLU, baglan, olustur

# --- Ayarlar ---

# Vegan profil seçildiyse bu alerjen grupları da vegana aykırıdır (hepsi hayvansal kaynaklı).
VEGAN_KAPSAR = {"sut", "yumurta", "balik", "kabuklular", "yumusakcalar"}

# İçinde bir terim geçtiği hâlde o terimin anlamına GELMEYEN ifadeler.
# Örnek: "hindistan cevizi" içinde "ceviz" geçer ama sert kabuklu meyve değildir.
# Eşleştirmeden önce bu ifadeleri metinden çıkarıyoruz (maskeleme).
GUVENLI_IFADELER = [
    "hindistan cevizi",   # sert kabuklu sayılmaz
    "muskat cevizi",      # bir baharat
    "pirinç unu", "mısır unu", "nohut unu", "patates unu", "karabuğday unu",  # glutensiz unlar
    "kakao yağı",         # süt ürünü değildir
    "ayçiçek lesitini",   # lesitinin kaynağı ayçiçeği olarak belirtilmiş: soya/yumurta değil
]

# "İz miktarda ... içerebilir" gibi cümleleri bulmak için anahtar kelimeler.
IZ_ANAHTAR_KELIMELERI = ["içerebilir", "iz miktarda", "eser miktarda"]

# Türkçede kelimeler ek alır: "süt" → "sütlü", "sütü"; "yumurta" → "yumurtalı", "yumurtası".
# Terimden sonra bu eklerden biri gelebilir. (ASCII'ye katlanmış hâlde yazıldı: ı→i, ü→u)
_EK_DESENI = r"(?:l[iu]|[sy]?[iu]|n[iu]n)?"

# Harf sayılan karakterler (ASCII'ye katlanmış metinde): a-z ve rakamlar
_HARF = r"[a-z0-9]"


# --- Veri kutuları ---

@dataclass
class Terim:
    """Veritabanındaki bir terim satırı."""
    terim: str          # Kullanıcıya gösterilecek Türkçe hâli: "peynir altı suyu"
    kisit_kod: str      # "sut"
    kisit_ad: str       # "Süt (laktoz dahil)"
    kesinlik: str       # "kesin" veya "belirsiz"
    aciklama: str | None
    kaynak: str


@dataclass
class Bulgu:
    """Etikette bulunan ve profille çelişen bir terim."""
    terim: Terim
    iz_uyarisi: bool = False  # True ise terim "içerebilir" cümlesinde geçti


@dataclass
class Sonuc:
    """Kontrolün sonucu: renk, kullanıcı mesajı ve nedenleri."""
    renk: str                                         # "YESIL", "SARI", "KIRMIZI" veya "GRI"
    mesaj: str
    bulgular: list[Bulgu] = field(default_factory=list)


# --- Veritabanından okuma ---

def terimleri_yukle() -> list[Terim]:
    """Veritabanındaki tüm terimleri kısıt adı ve kaynağıyla birlikte döndürür.

    Veritabanı dosyası yoksa önce oluşturur (Streamlit Cloud'da ilk açılışta işe yarar).
    """
    if not VERITABANI_YOLU.exists():
        olustur()
    baglanti = baglan()
    satirlar = baglanti.execute("""
        SELECT t.terim, t.kisit_kod, k.ad AS kisit_ad, t.kesinlik, t.aciklama, k.kaynak
        FROM terimler t
        JOIN kisitlar k ON k.kod = t.kisit_kod
    """).fetchall()
    baglanti.close()
    # Her satırı bir Terim kutusuna çeviriyoruz: **dict(satir) = sütun adlarını parametre olarak ver
    return [Terim(**dict(satir)) for satir in satirlar]


def kisitlari_yukle() -> list[tuple[str, str]]:
    """Profil ekranında gösterilecek (kod, ad) çiftlerini döndürür."""
    if not VERITABANI_YOLU.exists():
        olustur()
    baglanti = baglan()
    satirlar = baglanti.execute("SELECT kod, ad FROM kisitlar ORDER BY tur, ad").fetchall()
    baglanti.close()
    return [(s["kod"], s["ad"]) for s in satirlar]


# --- Yardımcı fonksiyonlar ---

def _terim_deseni(terim: str) -> re.Pattern:
    """Bir terimi metinde 'tam kelime (+ Türkçe ek)' olarak arayan deseni üretir.

    Neden basit 'in' kontrolü değil? Çünkü "un" kelimesi "unlu", "bulunur" gibi
    alakasız kelimelerin içinde de geçer. (?<!...) ve (?!...) ifadeleri,
    terimin önünde ve arkasında başka bir harf OLMAMASINI şart koşar.
    """
    katlanmis = re.escape(ascii_katla(terim))  # re.escape: terimdeki özel karakterleri etkisizleştirir
    return re.compile(rf"(?<!{_HARF}){katlanmis}{_EK_DESENI}(?!{_HARF})")


def _iz_ve_ana_metni_ayir(metin: str) -> tuple[str, str]:
    """Metni cümlelere böler; 'içerebilir' cümlelerini ana içerikten ayırır.

    Döndürür: (ana_metin, iz_metni)
    """
    cumleler = re.split(r"[.;\n]", metin)  # Nokta, noktalı virgül veya satır sonundan böl
    ana, iz = [], []
    for cumle in cumleler:
        if any(ascii_katla(k) in cumle for k in IZ_ANAHTAR_KELIMELERI):
            iz.append(cumle)
        else:
            ana.append(cumle)
    return " . ".join(ana), " . ".join(iz)


def _eslesenleri_bul(metin: str, terimler: list[Terim]) -> list[Terim]:
    """Metinde geçen terimleri döndürür. Metin ASCII'ye katlanmış olmalı.

    EN UZUN EŞLEŞME KURALI: Önce uzun terimler aranır; bulunan kısım metinde
    silinir ki içindeki kısa terimler ikinci kez eşleşmesin.
    Örnek: "soya lesitini" bulununca silinir; böylece içindeki "lesitin"
    (kaynağı belirsiz → yumurta da olabilir) yanlışlıkla SARI uyarı üretmez.
    Aynı yazılışa sahip terimler (ör. "lesitin" → soya ve yumurta) birlikte ele alınır.
    """
    # Terimleri yazılışlarına göre grupla: {"lesitin": [Terim(soya), Terim(yumurta)], ...}
    gruplar: dict[str, list[Terim]] = {}
    for t in terimler:
        gruplar.setdefault(t.terim, []).append(t)

    bulunanlar = []
    # Uzundan kısaya: sorted(..., key=len, reverse=True)
    for yazilis in sorted(gruplar, key=len, reverse=True):
        desen = _terim_deseni(yazilis)
        if desen.search(metin):
            bulunanlar.extend(gruplar[yazilis])
            metin = desen.sub(" # ", metin)  # Bulunan yeri sil (maskele)
    return bulunanlar


# --- Ana fonksiyon ---

def kontrol_et(icerik_metni: str, profil: list[str], terimler: list[Terim]) -> Sonuc:
    """Etiket metnini profile göre değerlendirir.

    icerik_metni: etiketteki içindekiler yazısı (şimdilik elle, ileride yapay zekadan)
    profil:       kullanıcının seçtiği kısıt kodları, örn. ["sut", "gluten"]
    terimler:     terimleri_yukle() ile okunan sözlük
    """
    # 1) Okunacak metin yoksa karar verilemez → GRİ
    if not icerik_metni or not icerik_metni.strip():
        return Sonuc("GRI", "Okunacak içerik bulunamadı. Lütfen etiketin net bir fotoğrafını ekle.")

    # 2) Vegan seçildiyse hayvansal alerjen gruplarını da profile ekle.
    #    set() = tekrarsız küme; | = iki kümeyi birleştir
    etkin_profil = set(profil)
    if "vegan" in etkin_profil:
        etkin_profil |= VEGAN_KAPSAR

    # 3) Metni karşılaştırmaya hazırla: Türkçe karaktersiz, küçük harf, tek boşluk
    metin = ascii_katla(icerik_metni)

    # 4) Güvenli ifadeleri maskele ("hindistan cevizi" → "#")
    for ifade in GUVENLI_IFADELER:
        metin = metin.replace(ascii_katla(ifade), " # ")

    # 5) "İçerebilir" cümlelerini ayır
    ana_metin, iz_metni = _iz_ve_ana_metni_ayir(metin)

    # 6) Önce TÜM terimlerle eşleştir (en uzun eşleşme kuralı için tüm sözlük gerekli),
    #    sonra sadece profille ilgili olanları tut.
    bulgular = [Bulgu(t) for t in _eslesenleri_bul(ana_metin, terimler)
                if t.kisit_kod in etkin_profil]
    iz_bulgulari = [Bulgu(t, iz_uyarisi=True) for t in _eslesenleri_bul(iz_metni, terimler)
                    if t.kisit_kod in etkin_profil]

    # 7) Renk kararı
    kesinler = [b for b in bulgular if b.terim.kesinlik == "kesin"]
    belirsizler = [b for b in bulgular if b.terim.kesinlik == "belirsiz"]

    if kesinler:
        adlar = ", ".join(sorted({b.terim.terim for b in kesinler}))
        return Sonuc("KIRMIZI", f"Profilinle çelişen içerik bulundu: {adlar}.", bulgular + iz_bulgulari)
    if belirsizler:
        adlar = ", ".join(sorted({b.terim.terim for b in belirsizler}))
        return Sonuc("SARI", f"Dikkat gerektiren içerik var: {adlar}. Kaynağı etikette belirtilmemiş olabilir.",
                     bulgular + iz_bulgulari)

    mesaj = "Profilinle çelişen bir içerik bulunamadı. Uygun görünüyor; etiketi yine de kendin kontrol et."
    if iz_bulgulari:
        mesaj += " Not: Etikette 'iz miktarda içerebilir' uyarısı var."
    return Sonuc("YESIL", mesaj, iz_bulgulari)
