# vitacheck/rag.py
# RAG KATMANI (Retrieval-Augmented Generation = "getirerek zenginleştirme"):
# Kural katmanının bulduğu her bileşen için data/derlem/ içindeki mevzuat özetlerinden
# ilgili parçayı bulur ve kullanıcıya BELGE ADI + MADDE ile gösterir.
#
# ÖNEMLİ İLKE: RAG sadece AÇIKLAMA ve UYARI ekler. Rengi (YEŞİL/SARI/KIRMIZI/GRİ)
# HİÇBİR ZAMAN değiştirmez. Bu yüzden bu dosya Sonuc nesnesini değiştirmez ve yeni bir
# Sonuc döndürmez; sadece okur ve ayrı bir "açıklama listesi" üretir.
#
# Adımlar:
#   1) parcalari_oku(): derlem dosyalarını "## " başlıklarından parçalara böl
#   2) indeksi_olustur(): her parçayı gömme vektörüne çevir (gemini-embedding-001), Qdrant'a yaz
#   3) ara(): HİBRİT ARAMA — sorguyu vektöre çevirip anlamca benzer parçaları bulur (Qdrant) ve
#      bunu anahtar kelime aramasıyla (BM25) birleştirir: skor = vektör benzerliği + ağırlık × kelime skoru
#
# İndeksi oluşturmak (bir kez, derlem değişince tekrar):
#     python -m vitacheck.rag

import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from vitacheck.metin import ascii_katla
from vitacheck.veritabani import PROJE_KLASORU

DERLEM_KLASORU = PROJE_KLASORU / "data" / "derlem"
QDRANT_KLASORU = PROJE_KLASORU / "data" / "qdrant"   # Yerel Qdrant dosyaları (GitHub'a gitmez)
KOLEKSIYON = "derlem"

# Benzerlik skoru bu değerin altındaysa parça "ilgisiz" sayılır ve gösterilmez.
# (Kosinüs benzerliği: 1 = aynı anlam, 0 = ilgisiz.)
# KALİBRASYON (evals/rag_eval.py, 24 insan etiketli terim, 24.12.2026):
#   eski ayar  eşik 0,65 + bulgu başına 2 parça → doğru madde gösterilen 12/24, yanlış kaynak 3
#   yeni ayar  eşik 0,60 + bulgu başına 1 parça → doğru madde gösterilen 20/24, yanlış kaynak 0
#   + hibrit   kelime ağırlığı 0,10              → doğru madde gösterilen 23/24, yanlış kaynak 0
#              (0,05–0,30 arası her ağırlık aynı sonucu veriyor; sonuç ağırlık seçimine duyarlı değil)
# Doğru madde neredeyse her zaman 1. sırada (isabet@1 23/24) ama skorları 0,55–0,74 arasında;
# 2. sıradaki parçalar ise sık sık 0,60–0,68'e çıkıp yanlış kaynak gösteriyordu.
BENZERLIK_ESIGI = 0.60
HIBRIT = True               # Hibrit arama (vektör + anahtar kelime) açık
HIBRIT_AGIRLIK = 0.10       # Kelime skorunun ağırlığı (0 = yalnızca vektör); evals/rag_eval.py ile ayarlandı
# Tağşiş araması TÜM içindekiler metniyle yapılır ve kalibre edilmedi; orada yalnızca vektör araması kullanılır.
ACIKLAMA_PARCA_SAYISI = 1   # Bulgu başına gösterilen mevzuat parçası
TAGSIS_ESIGI = 0.65         # Tağşiş bilgisi kalibre edilmedi; önceki, daha temkinli eşik korunur


# --- Veri kutuları ---

@dataclass
class Parca:
    """Derlemden bir parça: bir belgenin bir maddesi."""
    belge: str     # "TGK Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği"
    madde: str     # "Ek-1 Madde 7 — Süt ve süt ürünleri (laktoz dâhil)"
    metin: str     # maddenin özet metni
    kaynak: str    # resmî metnin adresi
    tur: str       # "mevzuat", "tagsis" veya "uygulama_notu"


@dataclass
class Bulunan:
    """Aramada bulunan parça ve skorları."""
    parca: Parca
    skor: float                 # Sıralama ve eşik için kullanılan skor (hibritte: vektör + ağırlık × kelime)
    vektor_skor: float = 0.0    # Anlam benzerliği (kosinüs)
    kelime_skor: float = 0.0    # Anahtar kelime skoru (BM25, sorgu içinde 0–1'e ölçeklenmiş)


# --- 1) Derlemi okuma ---

def parcalari_oku(klasor: Path = DERLEM_KLASORU) -> list[Parca]:
    """data/derlem/*.md dosyalarını okur, her "## " başlığını ayrı bir parça yapar.

    Dosya biçimi:
        # Belge: <belge adı>
        Tür: <mevzuat | tagsis | uygulama_notu>
        Kaynak: <adres>
        ## <madde başlığı>
        <metin>
    """
    parcalar = []
    for dosya in sorted(klasor.glob("*.md")):            # sorted: her seferinde aynı sıra
        metin = dosya.read_text(encoding="utf-8")
        # re.search(...).group(1): desende parantez içindeki kısmı alır
        belge = re.search(r"^# Belge:\s*(.+)$", metin, re.M).group(1).strip()
        tur = re.search(r"^Tür:\s*(.+)$", metin, re.M).group(1).strip()
        kaynak = re.search(r"^Kaynak:\s*(.+)$", metin, re.M).group(1).strip()
        # "## " ile başlayan satırlardan böl; ilk parça (başlık bilgileri) atlanır
        for bolum in re.split(r"^## ", metin, flags=re.M)[1:]:
            madde, _, govde = bolum.partition("\n")          # ilk satır = başlık, gerisi = metin
            parcalar.append(Parca(belge, madde.strip(), govde.strip(), kaynak, tur))
    return parcalar


# --- 2) Gömme (embedding) ---

def gomme_yap(metinler: list[str]) -> list[list[float]]:
    """Metinleri anlamını temsil eden sayı dizilerine (vektörlere) çevirir.

    Sağlayıcı bağımsızlığı: okuma.py ile aynı .env değerleri (LLM_BASE_URL, LLM_API_KEY)
    kullanılır; model adı EMBED_MODEL ile değiştirilebilir.
    """
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    # Gömme için ayrı adres/anahtar verilebilir (EMBED_*); verilmezse okuma ile aynısı (LLM_*).
    # Neden? Okuma için Groq'a geçince Groq'ta gömme modeli yok; RAG Gemini'de kalmalı.
    istemci = OpenAI(base_url=os.getenv("EMBED_BASE_URL") or os.getenv("LLM_BASE_URL"),
                     api_key=os.getenv("EMBED_API_KEY") or os.getenv("LLM_API_KEY"),
                     max_retries=4, timeout=60)
    model = os.getenv("EMBED_MODEL", "gemini-embedding-001")
    cevap = istemci.embeddings.create(model=model, input=metinler)
    return [veri.embedding for veri in cevap.data]


def _parca_metni(parca: Parca) -> str:
    """Gömmeye verilecek metin: başlık da anlam taşıdığı için metne ekleniyor."""
    return f"{parca.belge} — {parca.madde}\n{parca.metin}"


# --- 3) Qdrant ---

def qdrant_ac(bellekte: bool = False):
    """Qdrant istemcisini açar. Sunucu gerekmez: yerel klasörde (ya da testte bellekte) çalışır."""
    from qdrant_client import QdrantClient
    return QdrantClient(":memory:") if bellekte else QdrantClient(path=str(QDRANT_KLASORU))


def indeksi_olustur(istemci, parcalar: list[Parca], gomucu=None) -> int:
    """Parçaları vektörleyip Qdrant koleksiyonuna yazar. Yazılan parça sayısını döndürür.

    gomucu: testlerde API çağırmamak için sahte bir gömme fonksiyonu verilebilir;
            verilmezse (None) gerçek gömme (gomme_yap) kullanılır.
    """
    from qdrant_client.models import Distance, PointStruct, VectorParams

    gomucu = gomucu or gomme_yap                       # Verilmediyse gerçek gömme kullanılır
    vektorler = gomucu([_parca_metni(p) for p in parcalar])
    if istemci.collection_exists(KOLEKSIYON):
        istemci.delete_collection(KOLEKSIYON)          # Derlem değiştiyse baştan kur
    istemci.create_collection(
        KOLEKSIYON,
        vectors_config=VectorParams(size=len(vektorler[0]), distance=Distance.COSINE),
    )
    istemci.upsert(KOLEKSIYON, points=[
        PointStruct(id=i, vector=v, payload=vars(p))      # vars(p): Parca → sözlük
        for i, (p, v) in enumerate(zip(parcalar, vektorler))
    ])
    return len(parcalar)


# --- 3b) Anahtar kelime araması (BM25) ---
# Vektör araması ANLAMI yakalar ("kazeinat" → süt maddesi) ama kod ve özel adlarda kararsız kalabilir
# ("e220" iki farklı parçaya neredeyse aynı skoru veriyordu). BM25 kelimenin KENDİSİNİ arar.
# İkisinin birleşimine "hibrit arama" denir. Ek kütüphane gerekmez; derlem küçük (36 parça).

_BM25_K1, _BM25_B = 1.5, 0.75     # Standart BM25 ayarları
_DURAK = {"ve", "veya", "ile", "bir", "bu", "da", "de", "icin", "olarak", "gibi", "olan", "ya"}


def kelimelere_ayir(metin: str) -> list[str]:
    """Türkçe karaktersiz küçük harf; 5 harften uzun kelimelerin ilk 5 harfi (kaba kök: sülfitler → sulfi)."""
    kelimeler = re.findall(r"[a-z0-9]+", ascii_katla(metin))
    return [k[:5] if len(k) > 5 and not k[0].isdigit() and not re.fullmatch(r"e\d+[a-z]?", k) else k
            for k in kelimeler if k not in _DURAK]


@lru_cache(maxsize=1)
def _kelime_indeksi() -> tuple:
    """Derlemin BM25 indeksi: (parça anahtarları, kelime sayaçları, uzunluklar, ortalama uzunluk, idf)."""
    parcalar = parcalari_oku()
    anahtarlar = [(p.belge, p.madde) for p in parcalar]
    belgeler = [Counter(kelimelere_ayir(f"{p.madde} {p.metin}")) for p in parcalar]
    uzunluklar = [sum(b.values()) for b in belgeler]
    ortalama = sum(uzunluklar) / len(uzunluklar)
    df = Counter(k for b in belgeler for k in b)
    n = len(belgeler)
    idf = {k: math.log(1 + (n - d + 0.5) / (d + 0.5)) for k, d in df.items()}
    return anahtarlar, belgeler, uzunluklar, ortalama, idf


def kelime_skorlari(sorgu: str) -> dict:
    """{(belge, madde): 0–1} — BM25 skoru, sorgudaki en yüksek skora bölünerek ölçeklenir."""
    anahtarlar, belgeler, uzunluklar, ortalama, idf = _kelime_indeksi()
    sorgu_k = kelimelere_ayir(sorgu)
    ham = []
    for b, uzunluk in zip(belgeler, uzunluklar):
        skor = 0.0
        for k in sorgu_k:
            f = b.get(k, 0)
            if f:
                skor += idf[k] * f * (_BM25_K1 + 1) / (f + _BM25_K1 * (1 - _BM25_B + _BM25_B * uzunluk / ortalama))
        ham.append(skor)
    en_yuksek = max(ham) if ham else 0
    return {a: (s / en_yuksek if en_yuksek else 0.0) for a, s in zip(anahtarlar, ham)}


def birlestir(vektor_sonuclari: list[tuple], sorgu: str, k: int, esik: float,
              hibrit: bool = True, agirlik: float | None = None) -> list[Bulunan]:
    """Vektör sonuçlarını [(Parca, kosinüs), ...] kelime skorlarıyla birleştirip ilk k parçayı döndürür.

    Saf fonksiyon (API yok): uygulama, eval ve testler aynı birleştirmeyi kullanır.
    """
    agirlik = HIBRIT_AGIRLIK if agirlik is None else agirlik
    kelime = kelime_skorlari(sorgu) if hibrit else {}
    bulunanlar = []
    for parca, kosinus in vektor_sonuclari:
        ks = kelime.get((parca.belge, parca.madde), 0.0)
        bulunanlar.append(Bulunan(parca, kosinus + agirlik * ks if hibrit else kosinus, kosinus, ks))
    bulunanlar.sort(key=lambda b: b.skor, reverse=True)
    return [b for b in bulunanlar[:k] if b.skor >= esik]


def vektor_ara(istemci, sorgu: str, tur: str | None = None, gomucu=None, limit: int = 50) -> list[tuple]:
    """Qdrant'ta anlam araması: [(Parca, kosinüs), ...] (en benzer önce). Tek gömme isteği."""
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    gomucu = gomucu or gomme_yap
    filtre = Filter(must=[FieldCondition(key="tur", match=MatchValue(value=tur))]) if tur else None
    sonuclar = istemci.query_points(KOLEKSIYON, query=gomucu([sorgu])[0], limit=limit,
                                    query_filter=filtre).points
    return [(Parca(**s.payload), s.score) for s in sonuclar]


def ara(istemci, sorgu: str, k: int = 2, tur: str | None = None, gomucu=None,
        esik: float = BENZERLIK_ESIGI, hibrit: bool | None = None) -> list[Bulunan]:
    """Sorguya en uygun k parçayı döndürür (varsayılan: hibrit arama); eşiğin altındakileri atar.

    tur: sadece belirli türde parçalar aransın (ör. "tagsis").
    """
    hibrit = HIBRIT if hibrit is None else hibrit
    return birlestir(vektor_ara(istemci, sorgu, tur, gomucu), sorgu, k, esik, hibrit)


# --- 4) Uygulamanın kullanacağı fonksiyonlar ---

def bulgu_aciklamalari(istemci, sonuc, gomucu=None) -> dict[str, list[Bulunan]]:
    """Her bulgu için ilgili mevzuat parçalarını döndürür: {"süt tozu": [Bulunan, ...], ...}

    DİKKAT: sonuc'u sadece OKUR; rengi ve bulguları değiştirmez.
    GİZLİLİK: Sorguya sadece etikette bulunan terim ("süt tozu") yazılır; kullanıcının profil
    adı ("Süt (laktoz dahil)") gömme API'sine gönderilmez (KVKK: sağlık verisini dışarı çıkarmama).
    """
    aciklamalar = {}
    for bulgu in sonuc.bulgular:
        t = bulgu.terim
        if t.terim in aciklamalar:                     # Aynı terim iki kez sorulmasın
            continue
        aciklamalar[t.terim] = ara(istemci, t.terim, k=ACIKLAMA_PARCA_SAYISI, gomucu=gomucu)
    return aciklamalar


def tagsis_uyarilari(istemci, icerik_metni: str, gomucu=None) -> list[Bulunan]:
    """İçindekiler metnine benzeyen ürün grupları için taklit/tağşiş uyarılarını döndürür.

    Sadece bilgilendirme: "bu ürün grubunda tağşiş duyuruları var" der, rengi etkilemez.
    """
    if not icerik_metni.strip():
        return []
    return ara(istemci, icerik_metni, k=1, tur="tagsis", gomucu=gomucu, esik=TAGSIS_ESIGI, hibrit=False)


if __name__ == "__main__":
    # python -m vitacheck.rag → indeksi oluşturur
    parcalar = parcalari_oku()
    istemci = qdrant_ac()
    sayi = indeksi_olustur(istemci, parcalar)
    istemci.close()   # Qdrant'ı biz kapatıyoruz; Python kapanırken kapatmaya çalışınca uyarı veriyordu
    print(f"RAG indeksi oluşturuldu: {sayi} parça → {QDRANT_KLASORU}")
