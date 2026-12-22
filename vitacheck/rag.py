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
#   3) ara(): sorguyu vektöre çevir, Qdrant'ta en benzer parçaları bul
#
# İndeksi oluşturmak (bir kez, derlem değişince tekrar):
#     python -m vitacheck.rag

import os
import re
from dataclasses import dataclass
from pathlib import Path

from vitacheck.veritabani import PROJE_KLASORU

DERLEM_KLASORU = PROJE_KLASORU / "data" / "derlem"
QDRANT_KLASORU = PROJE_KLASORU / "data" / "qdrant"   # Yerel Qdrant dosyaları (GitHub'a gitmez)
KOLEKSIYON = "derlem"

# Benzerlik skoru bu değerin altındaysa parça "ilgisiz" sayılır ve gösterilmez.
# (Kosinüs benzerliği: 1 = aynı anlam, 0 = ilgisiz.) Eval sonuçlarına göre ayarlanabilir.
BENZERLIK_ESIGI = 0.65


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
    """Aramada bulunan parça ve benzerlik skoru."""
    parca: Parca
    skor: float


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


def ara(istemci, sorgu: str, k: int = 2, tur: str | None = None, gomucu=None,
        esik: float = BENZERLIK_ESIGI) -> list[Bulunan]:
    """Sorguya en benzer k parçayı döndürür; eşiğin altındakileri atar.

    tur: sadece belirli türde parçalar aransın (ör. "tagsis").
    """
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    gomucu = gomucu or gomme_yap
    filtre = Filter(must=[FieldCondition(key="tur", match=MatchValue(value=tur))]) if tur else None
    sonuclar = istemci.query_points(KOLEKSIYON, query=gomucu([sorgu])[0], limit=k,
                                    query_filter=filtre).points
    return [Bulunan(Parca(**s.payload), s.score) for s in sonuclar if s.score >= esik]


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
        aciklamalar[t.terim] = ara(istemci, t.terim, gomucu=gomucu)
    return aciklamalar


def tagsis_uyarilari(istemci, icerik_metni: str, gomucu=None) -> list[Bulunan]:
    """İçindekiler metnine benzeyen ürün grupları için taklit/tağşiş uyarılarını döndürür.

    Sadece bilgilendirme: "bu ürün grubunda tağşiş duyuruları var" der, rengi etkilemez.
    """
    if not icerik_metni.strip():
        return []
    return ara(istemci, icerik_metni, k=1, tur="tagsis", gomucu=gomucu)


if __name__ == "__main__":
    # python -m vitacheck.rag → indeksi oluşturur
    parcalar = parcalari_oku()
    istemci = qdrant_ac()
    sayi = indeksi_olustur(istemci, parcalar)
    istemci.close()   # Qdrant'ı biz kapatıyoruz; Python kapanırken kapatmaya çalışınca uyarı veriyordu
    print(f"RAG indeksi oluşturuldu: {sayi} parça → {QDRANT_KLASORU}")
