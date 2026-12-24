# tests/test_rag.py
# RAG katmanı testleri. API ÇAĞIRMAZ: gerçek gömme yerine "sahte_gomme" kullanılır
# ve Qdrant bellekte (":memory:") çalışır. Böylece testler internetsiz ve ücretsiz çalışır.

import copy
import hashlib
import math
import re

import pytest

from vitacheck.kurallar import kontrol_et, terimleri_yukle
from vitacheck.metin import ascii_katla
from vitacheck.rag import (ara, bulgu_aciklamalari, indeksi_olustur, parcalari_oku,
                           qdrant_ac, tagsis_uyarilari)

BOYUT = 256


def sahte_gomme(metinler):
    """Kelime torbası vektörü: ortak kelimesi çok olan metinler birbirine benzer.

    Gerçek gömme modeli kadar akıllı değil ama testte "doğru parça geliyor mu" ve
    "renk değişiyor mu" sorularını API'siz sınamak için yeterli.
    """
    vektorler = []
    for metin in metinler:
        v = [0.0] * BOYUT
        for kelime in re.findall(r"[a-z0-9]+", ascii_katla(metin)):
            v[int(hashlib.md5(kelime.encode()).hexdigest(), 16) % BOYUT] += 1
        uzunluk = math.sqrt(sum(x * x for x in v)) or 1.0
        vektorler.append([x / uzunluk for x in v])
    return vektorler


@pytest.fixture(scope="module")
def istemci():
    """Tüm testler için bir kez: bellekte Qdrant + sahte gömmeyle indeks."""
    q = qdrant_ac(bellekte=True)
    indeksi_olustur(q, parcalari_oku(), gomucu=sahte_gomme)
    return q


def test_derlem_parcalari_belge_ve_madde_icerir():
    parcalar = parcalari_oku()
    assert len(parcalar) >= 20
    for p in parcalar:
        assert p.belge and p.madde and p.metin and p.kaynak   # hiçbiri boş olmamalı
    maddeler = [p.madde for p in parcalar]
    assert any(m.startswith("Ek-1 Madde 7") for m in maddeler)   # süt
    assert any(m.startswith("E220") for m in maddeler)           # sülfitler


def test_arama_dogru_maddeyi_getirir(istemci):
    bulunanlar = ara(istemci, "süt tozu süt ürünleri laktoz", gomucu=sahte_gomme, esik=0)
    assert bulunanlar[0].parca.madde.startswith("Ek-1 Madde 7")


def test_tur_filtresi(istemci):
    bulunanlar = ara(istemci, "sucuk kıyma et", k=3, tur="tagsis", gomucu=sahte_gomme, esik=0)
    assert bulunanlar and all(b.parca.tur == "tagsis" for b in bulunanlar)


@pytest.mark.parametrize("metin, profil", [
    ("Şeker, süt tozu, kakao", ["sut"]),                  # KIRMIZI
    ("Kakao, lesitin, şeker", ["soya"]),                  # SARI
    ("Pirinç unu, şeker", ["gluten"]),                    # YEŞİL
])
def test_rag_rengi_ve_bulgulari_degistirmez(istemci, metin, profil):
    sonuc = kontrol_et(metin, profil, terimleri_yukle())
    once = copy.deepcopy(sonuc)                           # RAG'den ÖNCEKİ hâlin kopyası
    bulgu_aciklamalari(istemci, sonuc, gomucu=sahte_gomme)
    tagsis_uyarilari(istemci, metin, gomucu=sahte_gomme)
    assert sonuc == once                                  # renk, mesaj ve bulgular aynı kalmalı


def test_profil_adi_gomme_apisine_gonderilmez(istemci):
    # KVKK: alerji profili sağlık verisidir; gömme sorgusunda profil adı ("Süt (laktoz dahil)") olmamalı
    gonderilenler = []

    def kaydeden_gomme(metinler):
        gonderilenler.extend(metinler)
        return sahte_gomme(metinler)

    sonuc = kontrol_et("Şeker, süt tozu", ["sut"], terimleri_yukle())
    bulgu_aciklamalari(istemci, sonuc, gomucu=kaydeden_gomme)
    assert gonderilenler == ["süt tozu"]


def test_rag_eval_koşucusu_sahte_gommeyle_calisir(istemci):
    """evals/rag_eval.py'nin ölçüm mantığı API'siz: 'süt tozu' sorgusu TGK Ek-1 Madde 7'yi getirmeli."""
    from evals.rag_eval import ozetle, vakayi_degerlendir
    from vitacheck.rag import vektor_ara
    vaka = {"id": "T", "sorgu": "süt tozu süt ve süt ürünleri", "beklenen": ["Ek-1 Madde 7"], "zorlayici": False}
    kayit = vakayi_degerlendir(vektor_ara(istemci, vaka["sorgu"], gomucu=sahte_gomme), vaka)
    assert kayit["hibrit"]["isabet_1"] is True
    assert ozetle([kayit])["hibrit"]["vaka"] == 1


def test_kelime_aramasi_kodu_ve_es_anlamliyi_bulur():
    """BM25: 'e220' ve 'kazeinat' (kök: kazein) doğru parçada en yüksek kelime skorunu alır."""
    from vitacheck.rag import kelime_skorlari
    for sorgu, beklenen in [("e220", "E220"), ("kazeinat", "Ek-1 Madde 7"), ("karmin", "E120")]:
        skorlar = kelime_skorlari(sorgu)
        en_iyi = max(skorlar, key=skorlar.get)
        assert beklenen in en_iyi[1], sorgu


def test_hibrit_kapaliyken_skor_vektor_skorudur(istemci):
    from vitacheck.rag import birlestir, vektor_ara
    sonuclar = vektor_ara(istemci, "süt tozu", gomucu=sahte_gomme)
    vektor = birlestir(sonuclar, "süt tozu", k=1, esik=0, hibrit=False)[0]
    assert vektor.skor == vektor.vektor_skor


def test_rag_eval_seti_insan_etiketli_ve_maddeler_derlemde_var():
    """Her beklenen madde derlemde gerçekten var olmalı (etiket hatası olmasın)."""
    import json
    from pathlib import Path
    vakalar = json.loads((Path(__file__).parent.parent / "evals" / "rag_evaller.json")
                         .read_text(encoding="utf-8"))["vakalar"]
    maddeler = [p.madde.lower() for p in parcalari_oku()]
    assert len(vakalar) >= 20
    for v in vakalar:
        assert all(any(b.lower() in m for m in maddeler) for b in v["beklenen"]), v["id"]
