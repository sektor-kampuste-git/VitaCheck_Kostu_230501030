# vitacheck/metin.py
# Türkçe metinleri karşılaştırmaya hazır hale getiren yardımcı fonksiyonlar.
# Etiketten okunan metin ve veritabanındaki terimler, karşılaştırılmadan önce
# HER ZAMAN bu fonksiyonlardan geçecek. Böylece "SÜT", "Süt" ve "süt" aynı kabul edilir.

import re            # "regular expression": metin içinde desen arama/değiştirme
import unicodedata   # Unicode karakterlerini standart biçime getirmek için (Python'da hazır)

# Python'un .lower() fonksiyonu İngilizce kurallarına göre çalışır:
#   "I".lower()  → "i"   (Türkçede "ı" olmalı!)
#   "İ".lower()  → "i̇"   (i + görünmez bir nokta işareti; "i" ile EŞİT DEĞİL!)
# Bu yüzden önce bu iki harfi Türkçe kurallarına göre elle çeviriyoruz.
_TURKCE_BUYUK_HARF = str.maketrans({"I": "ı", "İ": "i"})

# Benzer görünen yabancı harfler (homoglif) → Latin karşılıkları.
# Kiril "Ѕ" ile Latin "S" ekranda aynı görünür ama bilgisayar için farklı harflerdir;
# biri etikete "Ѕüt" yazarsa sözlükteki "süt" ile eşleşmez (red team R10).
# Burada sadece Latin harfle KARIŞTIRILABİLECEK harfler var (Kiril ve Yunan).
_HOMOGLIF_TABLOSU = str.maketrans({
    # Kiril büyük
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P",
    "С": "C", "Т": "T", "У": "Y", "Х": "X", "Ѕ": "S", "І": "I", "Ј": "J",
    # Kiril küçük
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "к": "k",
    "м": "m", "т": "t", "ѕ": "s", "і": "i", "ј": "j", "ԁ": "d", "һ": "h", "ӏ": "l",
    # Yunan büyük ve küçük
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M",
    "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
    "ο": "o", "ι": "i", "κ": "k", "ν": "v", "ρ": "p",
})

# Türkçe karakterleri İngilizce karşılıklarına çeviren tablo.
# Etiket fotoğrafı bulanıksa yapay zeka "fıstık" yerine "fistik" okuyabilir;
# bu tablo sayesinde o durumda da eşleşmeyi yakalayabileceğiz.
_ASCII_TABLOSU = str.maketrans({
    "ı": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c",
    "â": "a", "î": "i", "û": "u",
})


def normalize_et(metin: str) -> str:
    """Metni karşılaştırmaya hazır hale getirir: Türkçeye uygun küçük harf, tek boşluk.

    Örnek: "  PEYNİR   Altı SUYU " → "peynir altı suyu"
    """
    if not metin:
        return ""
    # 1) NFKC: aynı harfin farklı Unicode yazılışlarını tek biçimde birleştirir.
    #    "ü" bazen tek karakter, bazen "u" + "¨" (iki karakter) olarak gelir;
    #    ekranda aynı görünür ama bilgisayar için farklıdır. NFKC ikisini eşitler.
    #    (K = "uyumluluk": tam genişlikli "ｓüｔ" gibi süslü yazımları da normal harfe çevirir.)
    metin = unicodedata.normalize("NFKC", metin)
    # 1b) Benzer görünen Kiril/Yunan harfleri Latin karşılığına çevir ("Ѕüt" → "Süt")
    metin = metin.translate(_HOMOGLIF_TABLOSU)
    # 2) Türkçe I/İ dönüşümü, sonra küçük harf
    metin = metin.translate(_TURKCE_BUYUK_HARF).lower()
    # 3) Birden fazla boşluk, sekme, satır sonu → tek boşluk; baştaki ve sondaki boşlukları sil
    metin = re.sub(r"\s+", " ", metin).strip()
    # 4) E-kodlarını birleştir: "e 220", "e-220", "e–220" → "e220"
    #    \b       = kelime başı (yani "kafe 220" içindeki "e" eşleşmez)
    #    [ \-–]?  = arada boşluk, tire ya da uzun tire OLABİLİR (? = isteğe bağlı)
    #    (\d{3,4}[a-z]?) = 3-4 rakam + isteğe bağlı harf (E150d gibi); parantez = bu kısmı "yakala"
    #    r"e\1"   = "e" + yakalanan rakamlar
    metin = re.sub(r"\be[ \-–]?(\d{3,4}[a-z]?)\b", r"e\1", metin)
    return metin


def ascii_katla(metin: str) -> str:
    """Normalize edilmiş metindeki Türkçe karakterleri İngilizce karşılıklarına çevirir.

    Örnek: "fıstık ezmesi" → "fistik ezmesi"
    Ana eşleştirme her zaman Türkçe metinle yapılır; bu fonksiyon yalnızca
    yedek eşleştirme (Türkçe karakteri düşmüş okuma) içindir.
    """
    return normalize_et(metin).translate(_ASCII_TABLOSU)


def okunamayan_kisim_var_mi(metin: str) -> bool:
    """Metinde "[okunamıyor]" gibi okunamayan kısım işareti var mı?

    Yapay zeka okuyamadığı kelimenin yerine bu işareti koyar. Böyle bir metinle karar vermek
    tehlikelidir: kapalı kalan kelime tam da alerjen olabilir (eval E14: kapalı "yumurta").
    Köşeli parantez içinde "okunam..." geçen her ifade sayılır: [okunamıyor], [okunamayan] vb.
    """
    return re.search(r"\[[^\]]*okunam", ascii_katla(metin)) is not None
