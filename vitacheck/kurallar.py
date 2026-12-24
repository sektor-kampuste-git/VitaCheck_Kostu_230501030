# vitacheck/kurallar.py
# KURAL KATMANI: Etiketteki içindekiler metnini kullanıcının profiliyle karşılaştırır
# ve YEŞİL / SARI / KIRMIZI / GRİ sonuç üretir.
#
# Formdaki ilke: KARARI YAPAY ZEKA VERMEZ, bu dosyadaki kurallar verir.
# Yapay zeka sadece fotoğraftaki yazıyı okuyacak; okunan metin buraya gelecek.
# Bu sayede her kararın nedeni açık, test edilebilir ve tekrarlanabilir.

import re
from dataclasses import dataclass, field  # Basit veri kutuları tanımlamak için (Python'da hazır)

from vitacheck.metin import ascii_katla, okunamayan_kisim_var_mi
from vitacheck.veritabani import baglan, hazirla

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
    "şeker ilavesiz", "ilave şeker içermez", "şeker içermez",  # şeker İÇERMEDİĞİNİ söyleyen ifadeler
]

# Bitkisel "süt"ler: "badem sütü", "hindistan cevizi sütü" süt ürünü DEĞİLDİR.
# Sadece "süt" kelimesi maskelenir; bitkinin kendisi (badem, soya, yulaf) eşleşmeye devam eder,
# yani badem alerjisi olan biri "badem sütü"nde yine uyarı alır. (Eval E19–E21 ile bulundu.)
# Sadece tamlama biçimi ("badem SÜTÜ") maskelenir: virgülü düşmüş "fındık süt tozu" gibi bir okumada
# "süt" maskelenmez → yanlış YEŞİL riski yok. ("yulaf sütlü" de maskelenmez; temkinli taraf.)
BITKISEL_SUT_KAYNAKLARI = ["hindistan cevizi", "badem", "yulaf", "soya", "pirinç", "fındık", "kaju"]
_BITKISEL_SUT_DESENI = re.compile(
    r"\b(" + "|".join(re.escape(ascii_katla(k)) for k in BITKISEL_SUT_KAYNAKLARI) + r")\s+sutu(?:nun|ndan|nu)?\b")

# İçindekiler listesine benzerlik: sözlükte hiçbir terim yoksa metinde bu YAYGIN bileşen
# kelimelerinden biri aranır. Hiçbiri yoksa metin büyük olasılıkla etiket değildir ("Merhaba, nasılsın")
# ve YEŞİL yerine GRİ verilir (yanlış YEŞİL riskini önler). ASCII'ye katlanmış yazıldı.
_YAYGIN_TAM = {"su", "un", "et", "tuz", "yag", "toz", "maya", "bal"}             # kısa: tam kelime
_YAYGIN_KOK = ("seker", "yagi", "nisasta", "aroma", "asit", "ekstrakt", "protein", "sirke", "baharat",
               "kakao", "tozu", "emulgator", "koruyucu", "renklendirici", "tatlandirici", "kivam",
               "regulator", "vitamin", "mineral", "lif", "pirinc", "misir", "patates", "domates", "sogan",
               "sarimsak", "biber", "meyve", "sebze", "glukoz", "glikoz", "fruktoz", "surup", "sut",
               "yumurta", "peynir", "krema", "tereyag", "margarin", "zeytin", "aycicek", "findik", "badem",
               "cikolata", "vanilin", "kabartici", "jelatin", "pekmez", "tahin", "sitrik", "sodyum",
               "kalsiyum", "potasyum", "mono", "lesitin", "aromali", "icerebilir", "icindekiler")
_E_KODU_DESENI = re.compile(r"\be\s?\d{3}[a-z]?\b")


def icindekiler_gibi_mi(metin: str, terimler: list["Terim"]) -> bool:
    """Metin bir içindekiler listesine benziyor mu? (sözlük terimi, E-kodu ya da yaygın bileşen kelimesi)"""
    katli = ascii_katla(metin)
    if _E_KODU_DESENI.search(katli) or _eslesenleri_bul(katli, terimler):
        return True
    kelimeler = re.findall(r"[a-z]+", katli)
    return any(k in _YAYGIN_TAM or k.startswith(_YAYGIN_KOK) for k in kelimeler)


# "İz miktarda ... içerebilir" gibi cümleleri bulmak için anahtar kelimeler.
IZ_ANAHTAR_KELIMELERI = ["içerebilir", "iz miktarda", "eser miktarda"]

# Türkçede kelimeler ek alır: "süt" → "sütlü", "sütü"; "yumurta" → "yumurtalı", "yumurtası".
# Terimden sonra bu eklerden biri gelebilir. (ASCII'ye katlanmış hâlde yazıldı: ı→i, ü→u)
# Başa isteğe bağlı çoğul eki eklendi: "bademler", "fındıkları" (lar/ler + diğer ekler)
_EK_DESENI = r"(?:l[ae]r)?(?:l[iu]|[sy]?[iu]|n[iu]n)?"

# Harf sayılan karakterler (ASCII'ye katlanmış metinde): a-z ve rakamlar
_HARF = r"[a-z0-9]"

# Ünsüz yumuşaması: kelime sonundaki k, p, t ünlüyle başlayan ek alınca g(ğ), b, d olur.
# fındık → fındığı, tavuk → tavuğu, kebap → kebabı. (ASCII'ye katlanmış: ğ → g)
_YUMUSAMA = {"k": "g", "p": "b", "t": "d"}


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
    hazirla()   # Yoksa ya da sözlük değiştiyse veritabanını yeniden üretir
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
    hazirla()   # Yoksa ya da sözlük değiştiyse veritabanını yeniden üretir
    baglanti = baglan()
    satirlar = baglanti.execute("SELECT kod, ad FROM kisitlar ORDER BY tur, ad").fetchall()
    baglanti.close()
    return [(s["kod"], s["ad"]) for s in satirlar]


# --- Yardımcı fonksiyonlar ---
def _yumusamis_hali(katlanmis: str) -> str | None:
    """Terimin yumuşamış hâlini döndürür; yumuşama yoksa None.

    Örnek: "findik" → "findig"   (fındığı)
    Tek heceli kelimeler genelde yumuşamaz: süt → sütü, et → eti. Bu yüzden
    son kelimede en az 2 ünlü yoksa yumuşatmıyoruz.
    """
    son_kelime = katlanmis.split()[-1]                         # "yer fistik" → "fistik"
    unlu_sayisi = sum(harf in "aeiou" for harf in son_kelime)  # True=1 sayılır; ünlüleri sayar
    if unlu_sayisi < 2 or son_kelime[-1] not in _YUMUSAMA:
        return None
    return katlanmis[:-1] + _YUMUSAMA[son_kelime[-1]]          # son harfi değiştir

def _terim_deseni(terim: str) -> re.Pattern:
    """Bir terimi metinde 'tam kelime (+ Türkçe ek)' olarak arayan deseni üretir.

    Neden basit 'in' kontrolü değil? Çünkü "un" kelimesi "unlu", "bulunur" gibi
    alakasız kelimelerin içinde de geçer. (?<!...) ve (?!...) ifadeleri,
    terimin önünde ve arkasında başka bir harf OLMAMASINI şart koşar.
    """
    katlanmis = ascii_katla(terim)
    kok = re.escape(katlanmis)  # re.escape: terimdeki özel karakterleri etkisizleştirir
    yumusak = _yumusamis_hali(katlanmis)
    if yumusak:
        # İki biçimden biri: "findik" YA DA "findig" (ama yumuşamış hâlden sonra ünlü gelmeli).
        # (?:A|B) = A veya B;  (?=[aeiou]) = arkasından ünlü geliyor mu diye bakar, onu tüketmez
        kok = rf"(?:{kok}|{re.escape(yumusak)}(?=[aeiou]))"
    return re.compile(rf"(?<!{_HARF}){kok}{_EK_DESENI}(?!{_HARF})")

def _iz_ve_ana_metni_ayir(metin: str) -> tuple[str, str]:
    """Metni cümlelere böler; 'içerebilir' cümlelerini ana içerikten ayırır.

    Döndürür: (ana_metin, iz_metni)
    """
    cumleler = re.split(r"[.;\n]", metin)  # Nokta, noktalı virgül veya satır sonundan böl
    ana, iz = [], []
    for cumle in cumleler:
        # Bölme HAM metinde yapıldı; şimdi her cümleyi ayrı normalleştiriyoruz.
        # (Önce normalleştirseydik satır sonları boşluğa döner, \n bölmesi çalışmazdı.)
        cumle = ascii_katla(cumle)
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

def kontrol_et(icerik_metni: str, profil: list[str], terimler: list[Terim],e_kodlari: list[str] | None = None) -> Sonuc:
    """Etiket metnini profile göre değerlendirir.

    icerik_metni: etiketteki içindekiler yazısı (şimdilik elle, ileride yapay zekadan)
    profil:       kullanıcının seçtiği kısıt kodları, örn. ["sut", "gluten"]
    terimler:     terimleri_yukle() ile okunan sözlük
    """
    # 1) Okunacak metin yoksa karar verilemez → GRİ
    if not icerik_metni or not icerik_metni.strip():
        return Sonuc("GRI", "Okunacak içerik bulunamadı. Lütfen etiketin net bir fotoğrafını ekle.")

    # 1a) Metin bir içindekiler listesine hiç benzemiyorsa ("Merhaba", "....") YEŞİL verme → GRİ
    if not icindekiler_gibi_mi(icerik_metni, terimler):
        return Sonuc("GRI", "Bu metin bir içindekiler listesine benzemiyor; sonuç üretilmedi. "
                            "Etiketteki İçindekiler bölümünü yaz ya da fotoğrafını ekle.")

    # 1b) Metinde okunamayan kısım işareti varsa karar verilemez → GRİ
    #     (Kapalı ya da bulanık kalan kelime tam da bir alerjen olabilir.)
    if okunamayan_kisim_var_mi(icerik_metni):
        return Sonuc("GRI", "Metinde okunamayan bir kısım var; o kısımda alerjen olabilir. "
                            "Etiketi kendin oku ve eksik kelimeyi yazarak düzelt.")

    # 2) Vegan seçildiyse hayvansal alerjen gruplarını da profile ekle.
    #    set() = tekrarsız küme; | = iki kümeyi birleştir
    etkin_profil = set(profil)
    if "vegan" in etkin_profil:
        etkin_profil |= VEGAN_KAPSAR

        # 3) ÖNCE ham metni cümlelere böl, "içerebilir" cümlelerini ayır.
    #    Normalleştirme (küçük harf, Türkçe karaktersiz, tek boşluk) fonksiyonun
    #    içinde her cümleye ayrı ayrı yapılıyor; böylece satır sonları kaybolmuyor.
    ana_metin, iz_metni = _iz_ve_ana_metni_ayir(icerik_metni)
        # E-kodlarını ana içeriğe ekle; metinde gözden kaçan bir kod da böylece aranır.
    # Aynı kod hem metinde hem listede olsa bile bir kez bulgu üretir (eşleşme yazılışa göre gruplanıyor).
    if e_kodlari:
        ana_metin += " . " + " , ".join(ascii_katla(kod) for kod in e_kodlari)

    # 4a) Bitkisel sütlerde sadece "süt" kelimesini maskele ("badem sutu" → "badem #")
    ana_metin = _BITKISEL_SUT_DESENI.sub(r"\1 # ", ana_metin)
    iz_metni = _BITKISEL_SUT_DESENI.sub(r"\1 # ", iz_metni)

    # 4) Güvenli ifadeleri iki metinde de maskele ("hindistan cevizi" → "#")
    for ifade in GUVENLI_IFADELER:
        ana_metin = ana_metin.replace(ascii_katla(ifade), " # ")
        iz_metni = iz_metni.replace(ascii_katla(ifade), " # ")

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
        # 7b) SARI: belirsiz terim VEYA "içerebilir" uyarısı.
    #     "Fındık içerebilir" = üretimde bulaşma riski var demektir.
    #     Fındık alerjisi olan biri için bu "uygun" sayılamaz → en az SARI.
    #     (Kesin bulgu varsa yukarıda zaten KIRMIZI döndük; KIRMIZI her zaman önce gelir.)
    if belirsizler or iz_bulgulari:
        parcalar = []  # Mesajı parça parça kuruyoruz; iki durum aynı anda da olabilir.
        # Diyabet bulguları ayrı mesaj alır: sorun kaynak değil, şekerin MİKTARIDIR.
        sekerler = [b for b in belirsizler if b.terim.kisit_kod == "diyabet"]
        digerleri = [b for b in belirsizler if b.terim.kisit_kod != "diyabet"]
        if digerleri:
            adlar = ", ".join(sorted({b.terim.terim for b in digerleri}))
            parcalar.append(f"Dikkat gerektiren içerik var: {adlar}. Kaynağı etikette belirtilmemiş olabilir.")
        if sekerler:
            adlar = ", ".join(sorted({b.terim.terim for b in sekerler}))
            parcalar.append(f"Eklenmiş şeker ya da şurup içeriyor: {adlar}. "
                            "Miktarını etiketteki beslenme bildiriminden kontrol et.")
        if iz_bulgulari:
            adlar = ", ".join(sorted({b.terim.terim for b in iz_bulgulari}))
            parcalar.append(f"Etikette profilinle ilgili 'iz miktarda içerebilir' uyarısı var: {adlar}. "
                            "Bulaşma riski olduğu için alerjin varsa dikkatli ol.")
        # " ".join: parçaları aralarına boşluk koyarak tek cümle yapar.
        return Sonuc("SARI", " ".join(parcalar), bulgular + iz_bulgulari)

    # 7c) Hiçbir bulgu yoksa YEŞİL. Gösterilecek bulgu olmadığı için liste boş.
    return Sonuc("YESIL",
                 "Profilinle çelişen bir içerik bulunamadı. Uygun görünüyor; etiketi yine de kendin kontrol et.",
                 [])
