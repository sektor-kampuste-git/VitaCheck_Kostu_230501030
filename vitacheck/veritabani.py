# vitacheck/veritabani.py
# VitaCheck'in alerjen ve diyet sözlüğünü SQLite veritabanında oluşturur.
# Uygulama açılırken hazirla() çağrılır: veritabanı yoksa YA DA bu dosyadaki sözlük değiştiyse
# data/vitacheck.db otomatik olarak yeniden üretilir. Elle üretmek için:
#     python -m vitacheck.veritabani
# Not: data/vitacheck.db GitHub'a yüklenmez (.gitignore); kaynağı bu dosyadır.

import hashlib            # Sözlüğün "parmak izini" (sürümünü) hesaplamak için
import sqlite3            # SQLite, Python'un içinde hazır gelir; ayrıca kurmaya gerek yok
from contextlib import closing  # with closing(...) → iş bitince bağlantıyı mutlaka kapatır
from pathlib import Path  # Dosya yollarını Windows/Linux farkı gözetmeden yazmamızı sağlar

# --- Dosya yolu ---
# __file__ = bu dosyanın (veritabani.py) yolu.
# .parent  = bulunduğu klasör (vitacheck/), bir .parent daha = proje klasörü.
# Böylece komutu hangi klasörden çalıştırırsan çalıştır, veritabanı hep data/ içine yazılır.
PROJE_KLASORU = Path(__file__).resolve().parent.parent
VERITABANI_YOLU = PROJE_KLASORU / "data" / "vitacheck.db"

# Alerjen bilgisinin resmi kaynağı. Her kayıtta kaynağı tutuyoruz ki
# uygulama sonuç gösterirken "neden" sorusunu kaynağıyla cevaplayabilsin.
TGK_KAYNAK = "Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği, Ek-1"

# --- 1. Kısıtlar: kullanıcının profilinde seçebileceği şeyler ---
# (kod, ekranda görünen ad, tür, kaynak)
# kod: programın içinde kullandığımız kısa, değişmeyen ad (Türkçe karakter ve boşluk yok)
# tür: "alerjen" = yönetmelikteki 14 alerjenden biri, "diyet" = kişisel tercih
KISITLAR = [
    ("gluten",       "Gluten içeren tahıllar (çölyak)",     "alerjen", TGK_KAYNAK),
    ("kabuklular",   "Kabuklular (karides, yengeç vb.)",    "alerjen", TGK_KAYNAK),
    ("yumurta",      "Yumurta",                              "alerjen", TGK_KAYNAK),
    ("balik",        "Balık",                                "alerjen", TGK_KAYNAK),
    ("yer_fistigi",  "Yer fıstığı",                          "alerjen", TGK_KAYNAK),
    ("soya",         "Soya",                                 "alerjen", TGK_KAYNAK),
    ("sut",          "Süt (laktoz dahil)",                   "alerjen", TGK_KAYNAK),
    ("sert_kabuklu", "Sert kabuklu meyveler (fındık, badem, ceviz vb.)", "alerjen", TGK_KAYNAK),
    ("kereviz",      "Kereviz",                              "alerjen", TGK_KAYNAK),
    ("hardal",       "Hardal",                               "alerjen", TGK_KAYNAK),
    ("susam",        "Susam",                                "alerjen", TGK_KAYNAK),
    ("sulfit",       "Kükürt dioksit ve sülfitler",          "alerjen", TGK_KAYNAK),
    ("lupin",        "Acı bakla (lupin)",                    "alerjen", TGK_KAYNAK),
    ("yumusakcalar", "Yumuşakçalar (midye, kalamar vb.)",    "alerjen", TGK_KAYNAK),
    ("vegan",        "Vegan beslenme",                       "diyet",   "Genel tanım: hayvansal kaynaklı bileşen içermeyen beslenme"),
    ("palm",         "Palm yağı içermesin",                  "diyet",   "Kullanıcı tercihi"),
    ("diyabet",      "Diyabet (eklenmiş şeker)",             "diyet",
     "Genel beslenme bilgisi: eklenmiş şeker ve şuruplar kan şekerini etkiler; miktar etiketteki beslenme bildiriminde yazar"),
]

# --- 2. Terimler: etikette görülebilecek adlar ve hangi kısıta ait oldukları ---
# (terim, kısıt kodu, kesinlik, açıklama)
# kesinlik:
#   "kesin"    → bu terim görülürse o kısıt KESİN olarak tetiklenir (KIRMIZI)
#   "belirsiz" → kaynağı belli değil, birden fazla kaynaktan gelebilir (SARI)
# Terimleri küçük harfle yazıyoruz; karşılaştırırken etiket metnini de küçültmüş olacağız.
# Chatbot'taki ingredients tablosunun "takma_adlar" sütununu hatırla: burada her takma ad ayrı bir satır.
TERIMLER = [
    # Gluten
    ("buğday", "gluten", "kesin", None), ("buğday unu", "gluten", "kesin", None),
    ("çavdar", "gluten", "kesin", None), ("arpa", "gluten", "kesin", None),
    ("yulaf", "gluten", "kesin", "Yönetmelikte gluten içeren tahıllar arasında sayılır"),
    ("spelt", "gluten", "kesin", None), ("kamut", "gluten", "kesin", None),
    ("gluten", "gluten", "kesin", None), ("glüten", "gluten", "kesin", None),
    ("malt", "gluten", "kesin", "Genellikle arpadan elde edilir"),
    ("irmik", "gluten", "kesin", "Durum buğdayından elde edilir"),
    ("bulgur", "gluten", "kesin", None), ("kuskus", "gluten", "kesin", None),
    ("galeta unu", "gluten", "kesin", None), ("seitan", "gluten", "kesin", "Buğday glüteninden yapılır"),
    ("un", "gluten", "belirsiz", "Hangi tahıldan yapıldığı yazmıyorsa kaynağı belirsizdir"),

    # Süt
    ("süt", "sut", "kesin", None), ("süt tozu", "sut", "kesin", None),
    ("laktoz", "sut", "kesin", "Süt şekeri"), ("kazein", "sut", "kesin", "Süt proteini"),
    ("kazeinat", "sut", "kesin", "Süt proteininden elde edilir"),
    ("peynir altı suyu", "sut", "kesin", None), ("whey", "sut", "kesin", "Peynir altı suyu"),
    ("laktalbumin", "sut", "kesin", "Süt proteini"), ("laktoglobulin", "sut", "kesin", "Süt proteini"),
    ("tereyağı", "sut", "kesin", None), ("krema", "sut", "kesin", None),
    ("kaymak", "sut", "kesin", None), ("yoğurt", "sut", "kesin", None),
    ("peynir", "sut", "kesin", None), ("ghee", "sut", "kesin", "Sade yağ, tereyağından elde edilir"),

    # Yumurta
    ("yumurta", "yumurta", "kesin", None), ("yumurta tozu", "yumurta", "kesin", None),
    ("lizozim", "yumurta", "kesin", "Yumurta akından elde edilen enzim"), ("e1105", "yumurta", "kesin", "Lizozim"),
    ("albümin", "yumurta", "belirsiz", "Genellikle yumurta akından gelir ama kaynağı yazmayabilir"),
    ("lesitin", "yumurta", "belirsiz", "Soya, yumurta veya ayçiçeğinden elde edilebilir"),

    # Soya
    ("soya", "soya", "kesin", None), ("soya lesitini", "soya", "kesin", None),
    ("tofu", "soya", "kesin", None), ("edamame", "soya", "kesin", None),
    ("lesitin", "soya", "belirsiz", "Soya, yumurta veya ayçiçeğinden elde edilebilir"),
    ("e322", "soya", "belirsiz", "Lesitin; kaynağı yazmıyorsa belirsiz"),

    # Yer fıstığı ve sert kabuklu meyveler
    ("yer fıstığı", "yer_fistigi", "kesin", None), ("yerfıstığı", "yer_fistigi", "kesin", None),
    ("fıstık ezmesi", "yer_fistigi", "kesin", "Genellikle yer fıstığından yapılır"),
    ("fıstık", "yer_fistigi", "belirsiz", "Yer fıstığı mı antep fıstığı mı belli değil"),
    ("fıstık", "sert_kabuklu", "belirsiz", "Yer fıstığı mı antep fıstığı mı belli değil"),
    ("fındık", "sert_kabuklu", "kesin", None), ("badem", "sert_kabuklu", "kesin", None),
    ("ceviz", "sert_kabuklu", "kesin", None), ("kaju", "sert_kabuklu", "kesin", None),
    ("antep fıstığı", "sert_kabuklu", "kesin", None), ("pikan", "sert_kabuklu", "kesin", None),
    ("makadamya", "sert_kabuklu", "kesin", None), ("brezilya cevizi", "sert_kabuklu", "kesin", None),

    # Susam, kereviz, hardal, acı bakla
    ("susam", "susam", "kesin", None), ("tahin", "susam", "kesin", "Susamdan yapılır"),
    ("kereviz", "kereviz", "kesin", None),
    ("hardal", "hardal", "kesin", None),
    ("acı bakla", "lupin", "kesin", None), ("lupin", "lupin", "kesin", None),

    # Deniz ürünleri
    ("balık", "balik", "kesin", None), ("ançüez", "balik", "kesin", None),
    ("ton balığı", "balik", "kesin", None), ("somon", "balik", "kesin", None),
    ("karides", "kabuklular", "kesin", None), ("yengeç", "kabuklular", "kesin", None),
    ("ıstakoz", "kabuklular", "kesin", None), ("kerevit", "kabuklular", "kesin", None),
    ("midye", "yumusakcalar", "kesin", None), ("kalamar", "yumusakcalar", "kesin", None),
    ("ahtapot", "yumusakcalar", "kesin", None), ("istiridye", "yumusakcalar", "kesin", None),

    # Sülfitler (yönetmelik: 10 mg/kg üzerindeyse alerjen olarak belirtilir)
    ("sülfit", "sulfit", "kesin", None), ("kükürt dioksit", "sulfit", "kesin", None),
    ("sodyum metabisülfit", "sulfit", "kesin", None),
    ("e220", "sulfit", "kesin", "Kükürt dioksit"), ("e221", "sulfit", "kesin", "Sülfit"),
    ("e222", "sulfit", "kesin", "Sülfit"), ("e223", "sulfit", "kesin", "Sülfit"),
    ("e224", "sulfit", "kesin", "Sülfit"), ("e226", "sulfit", "kesin", "Sülfit"),
    ("e227", "sulfit", "kesin", "Sülfit"), ("e228", "sulfit", "kesin", "Sülfit"),

    # Vegan (süt, yumurta, balık vb. ayrıca kural katmanında vegana bağlanacak)
    ("jelatin", "vegan", "kesin", "Hayvansal kaynaklı"), ("e441", "vegan", "kesin", "Jelatin"),
    ("karmin", "vegan", "kesin", "Böcekten elde edilen kırmızı boya"), ("e120", "vegan", "kesin", "Karmin"),
    ("bal", "vegan", "kesin", "Arı ürünü"), ("balmumu", "vegan", "kesin", "Arı ürünü"),
    ("e901", "vegan", "kesin", "Balmumu"), ("şellak", "vegan", "kesin", "Böcek salgısı"),
    ("e904", "vegan", "kesin", "Şellak"),
    ("e471", "vegan", "belirsiz", "Mono ve digliseritler; bitkisel ya da hayvansal olabilir"),
    ("e920", "vegan", "belirsiz", "L-sistein; hayvansal kaynaklı olabilir"),
    ("doğal aroma", "vegan", "belirsiz", "Kaynağı belirtilmemiş aroma hayvansal olabilir"),
    # Et ve et ürünleri
    ("et", "vegan", "kesin", "Hayvan eti"), ("et suyu", "vegan", "kesin", "Etten elde edilir"),
    ("tavuk", "vegan", "kesin", "Kanatlı eti"), ("hindi", "vegan", "kesin", "Kanatlı eti"),
    ("sığır", "vegan", "kesin", "Kırmızı et"), ("dana", "vegan", "kesin", "Kırmızı et"),
    ("kuzu", "vegan", "kesin", "Kırmızı et"), ("domuz", "vegan", "kesin", "Domuz eti / yağı"),
    ("kemik suyu", "vegan", "kesin", "Hayvan kemiğinden elde edilir"),
    ("hayvansal yağ", "vegan", "kesin", "Hayvansal kaynaklı yağ"), ("iç yağı", "vegan", "kesin", "Hayvansal kaynaklı yağ"),
    ("kolajen", "vegan", "kesin", "Hayvansal kaynaklı protein"),

    # Palm yağı
    ("palm yağı", "palm", "kesin", None), ("palm çekirdek yağı", "palm", "kesin", None),
    ("palmiye yağı", "palm", "kesin", None),
    ("palm", "palm", "kesin", "Örn. \"bitkisel yağ (palm)\": yağın kaynağı palm olarak belirtilmiş"),
    ("bitkisel yağ", "palm", "belirsiz", "Hangi bitkiden olduğu yazmıyorsa palm yağı olabilir"),

    # Diyabet: eklenmiş şeker ve şuruplar. Hepsi "belirsiz" (→ SARI), çünkü diyabette sorun
    # şekerin VARLIĞI değil MİKTARIDIR; miktarı içindekiler listesinden bilemeyiz.
    ("şeker", "diyabet", "belirsiz", "Eklenmiş şeker; miktarı beslenme bildiriminden kontrol et"),
    ("toz şeker", "diyabet", "belirsiz", "Eklenmiş şeker"), ("esmer şeker", "diyabet", "belirsiz", "Eklenmiş şeker"),
    ("invert şeker", "diyabet", "belirsiz", "Eklenmiş şeker"), ("sakaroz", "diyabet", "belirsiz", "Sofra şekeri"),
    ("glikoz şurubu", "diyabet", "belirsiz", "Şeker şurubu"), ("glukoz şurubu", "diyabet", "belirsiz", "Şeker şurubu"),
    ("fruktoz şurubu", "diyabet", "belirsiz", "Şeker şurubu"), ("mısır şurubu", "diyabet", "belirsiz", "Şeker şurubu"),
    ("malt şurubu", "diyabet", "belirsiz", "Şeker şurubu"),
    ("glikoz", "diyabet", "belirsiz", "Basit şeker"), ("fruktoz", "diyabet", "belirsiz", "Meyve şekeri"),
    ("dekstroz", "diyabet", "belirsiz", "Basit şeker (glikoz)"), ("maltoz", "diyabet", "belirsiz", "Malt şekeri"),
    ("maltodekstrin", "diyabet", "belirsiz", "Kan şekerini hızla yükseltebilen karbonhidrat"),
    ("bal", "diyabet", "belirsiz", "Doğal şeker kaynağı"), ("pekmez", "diyabet", "belirsiz", "Doğal şeker kaynağı"),
]


def sozluk_surumu() -> str:
    """Sözlüğün parmak izi: KISITLAR ya da TERIMLER'de tek harf değişse bile bu değer değişir.

    hashlib.sha256: metinden sabit uzunlukta bir özet üretir; [:12] ilk 12 karakteri alır.
    """
    return hashlib.sha256(repr((KISITLAR, TERIMLER)).encode("utf-8")).hexdigest()[:12]


def baglan():
    """Veritabanına bağlantı açar ve bağlantıyı döndürür."""
    # data/ klasörü yoksa oluşturur (exist_ok=True: varsa hata verme)
    VERITABANI_YOLU.parent.mkdir(exist_ok=True)
    baglanti = sqlite3.connect(VERITABANI_YOLU)
    # Satırlara sütun adıyla erişebilmek için: satir["ad"] (chatbot'ta da kullandın)
    baglanti.row_factory = sqlite3.Row
    # SQLite'ta yabancı anahtar kontrolü varsayılan olarak kapalıdır; açıyoruz
    baglanti.execute("PRAGMA foreign_keys = ON")
    return baglanti


def tablolari_olustur(baglanti):
    """İki tabloyu oluşturur. Tablolar zaten varsa önce silinir (temiz başlangıç)."""
    baglanti.executescript("""
        -- Önce terimler silinmeli, çünkü kisitlar tablosuna bağlı
        DROP TABLE IF EXISTS terimler;
        DROP TABLE IF EXISTS kisitlar;
        DROP TABLE IF EXISTS meta;

        CREATE TABLE meta (                                        -- veritabanı hakkında bilgi
            anahtar TEXT PRIMARY KEY,
            deger   TEXT NOT NULL
        );

        CREATE TABLE kisitlar (
            kod    TEXT PRIMARY KEY,                               -- benzersiz kısa ad
            ad     TEXT NOT NULL,                                  -- ekranda görünen ad
            tur    TEXT NOT NULL CHECK (tur IN ('alerjen', 'diyet')),
            kaynak TEXT NOT NULL                                   -- bilginin kaynağı
        );

        CREATE TABLE terimler (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,           -- otomatik artan numara
            terim     TEXT NOT NULL,                               -- etikette geçen ad
            kisit_kod TEXT NOT NULL REFERENCES kisitlar(kod),      -- hangi kısıta ait (yabancı anahtar)
            kesinlik  TEXT NOT NULL CHECK (kesinlik IN ('kesin', 'belirsiz')),
            aciklama  TEXT,                                        -- kullanıcıya gösterilecek kısa not
            UNIQUE (terim, kisit_kod)                              -- aynı eşleşme iki kez girilemez
        );
    """)


def verileri_ekle(baglanti):
    """Yukarıdaki listeleri tablolara yazar."""
    # executemany: listedeki her satır için aynı komutu çalıştırır.
    # "?" işaretleri yer tutucudur; değerleri SQLite güvenli şekilde yerleştirir
    # (metni doğrudan komuta yapıştırmak "SQL injection" açığına yol açar).
    baglanti.executemany("INSERT INTO kisitlar VALUES (?, ?, ?, ?)", KISITLAR)
    baglanti.executemany(
        "INSERT INTO terimler (terim, kisit_kod, kesinlik, aciklama) VALUES (?, ?, ?, ?)",
        TERIMLER,
    )
    # Hangi sözlük sürümünden üretildiğini kaydet; hazirla() bunu karşılaştırır
    baglanti.execute("INSERT INTO meta VALUES ('surum', ?)", (sozluk_surumu(),))
    baglanti.commit()  # Değişiklikleri kalıcı olarak dosyaya yazar


def olustur():
    """Veritabanını baştan oluşturur ve kısa bir özet yazdırır."""
    baglanti = baglan()
    tablolari_olustur(baglanti)
    verileri_ekle(baglanti)

    # Kontrol: her tabloda kaç satır var?
    kisit_sayisi = baglanti.execute("SELECT COUNT(*) FROM kisitlar").fetchone()[0]
    terim_sayisi = baglanti.execute("SELECT COUNT(*) FROM terimler").fetchone()[0]
    baglanti.close()

    print(f"Veritabanı oluşturuldu: {VERITABANI_YOLU}")
    print(f"  {kisit_sayisi} kısıt, {terim_sayisi} terim")


def guncel_mi() -> bool:
    """Veritabanı var mı ve bu dosyadaki sözlükle aynı sürümden mi üretilmiş?"""
    if not VERITABANI_YOLU.exists():
        return False
    try:
        with closing(sqlite3.connect(VERITABANI_YOLU)) as baglanti:
            satir = baglanti.execute("SELECT deger FROM meta WHERE anahtar = 'surum'").fetchone()
    except sqlite3.Error:          # Eski veritabanında meta tablosu yoksa: güncel değil
        return False
    return satir is not None and satir[0] == sozluk_surumu()


def hazirla():
    """Uygulama açılırken çağrılır: veritabanı yoksa ya da sözlük değiştiyse yeniden üretir."""
    if not guncel_mi():
        olustur()


# Bu blok SADECE dosya doğrudan çalıştırılınca çalışır
# (başka bir dosya "import" ettiğinde çalışmaz).
if __name__ == "__main__":
    olustur()
