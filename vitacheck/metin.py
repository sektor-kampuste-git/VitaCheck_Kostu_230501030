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
    # 1) NFC: aynı harfin farklı Unicode yazılışlarını tek biçimde birleştirir.
    #    "ü" bazen tek karakter, bazen "u" + "¨" (iki karakter) olarak gelir;
    #    ekranda aynı görünür ama bilgisayar için farklıdır. NFC ikisini eşitler.
    metin = unicodedata.normalize("NFC", metin)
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