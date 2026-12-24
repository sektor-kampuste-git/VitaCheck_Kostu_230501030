# evals/rag_eval.py: RAG KAYNAK İSABETİ — vektör araması ile hibrit aramanın karşılaştırması
# Her terim için RAG'in getirdiği mevzuat maddesi, insan tarafından etiketlenmiş doğru maddeyle karşılaştırılır.
#
# Canlı (gömme API'si gerekir: EMBED_* ya da LLM_* .env'de; 24 kısa gömme isteği):
#     python -m evals.rag_eval
# Çevrimdışı (API'siz; kayıtlı vektör skorlarıyla, CI'da da çalışır):
#     python -m evals.rag_eval --cevrimdisi
# Çıktı: evals/sonuclar/AAAA-AA-GG_SSDDss_rag.json ve .md
#        evals/kayitli_rag_skorlari.json (canlı koşuda: her sorgu için TÜM parçaların vektör skoru)
#
# Metrikler (iki mod için ayrı: yalnızca vektör / hibrit):
#   isabet@1     : en üstteki parça doğru madde mi?
#   gösterilen   : uygulamanın gerçekten gösterdiği (ilk ACIKLAMA_PARCA_SAYISI parça, skor ≥ eşik) doğru madde
#   yanlış kaynak: gösterilen ama yanlış olan parça sayısı (kullanıcıyı yanıltabilecek olan)

import json
import sys
from datetime import datetime
from pathlib import Path

from vitacheck import rag

PROJE = Path(__file__).resolve().parent.parent
VAKA_DOSYASI = PROJE / "evals" / "rag_evaller.json"
SONUC_KLASORU = PROJE / "evals" / "sonuclar"
KAYITLI_SKORLAR = PROJE / "evals" / "kayitli_rag_skorlari.json"
MODLAR = {"vektör": False, "hibrit": True}


def dogru_mu(parca, beklenen: list[str]) -> bool:
    return any(b.lower() in parca.madde.lower() for b in beklenen)


def modu_degerlendir(vektor_sonuclari: list[tuple], vaka: dict, hibrit: bool) -> dict:
    """Aynı vektör sonuçlarından bir modun (vektör/hibrit) sıralamasını ve gösterdiğini değerlendirir."""
    siralama = rag.birlestir(vektor_sonuclari, vaka["sorgu"], k=2, esik=0, hibrit=hibrit)
    gosterilen = [b for b in siralama[:rag.ACIKLAMA_PARCA_SAYISI] if b.skor >= rag.BENZERLIK_ESIGI]
    return {
        "getirilen": [{"madde": b.parca.madde, "skor": round(b.skor, 3)} for b in siralama],
        "isabet_1": bool(siralama) and dogru_mu(siralama[0].parca, vaka["beklenen"]),
        "gosterilen_dogru": any(dogru_mu(b.parca, vaka["beklenen"]) for b in gosterilen),
        "yanlis_kaynak": sum(not dogru_mu(b.parca, vaka["beklenen"]) for b in gosterilen),
    }


def vakayi_degerlendir(vektor_sonuclari: list[tuple], vaka: dict) -> dict:
    kayit = {"id": vaka["id"], "sorgu": vaka["sorgu"], "beklenen": vaka["beklenen"], "zorlayici": vaka["zorlayici"]}
    for ad, hibrit in MODLAR.items():
        kayit[ad] = modu_degerlendir(vektor_sonuclari, vaka, hibrit)
    return kayit


def ozetle(kayitlar: list[dict]) -> dict:
    return {ad: {"vaka": len(kayitlar),
                 "isabet_1": sum(k[ad]["isabet_1"] for k in kayitlar),
                 "gosterilen_dogru": sum(k[ad]["gosterilen_dogru"] for k in kayitlar),
                 "yanlis_kaynak": sum(k[ad]["yanlis_kaynak"] for k in kayitlar)} for ad in MODLAR}


def kayitli_skorlari_yukle() -> dict:
    """{sorgu: [(Parca, kosinüs), ...]} — canlı koşuda kaydedilen vektör skorları (API'siz replay)."""
    veri = json.loads(KAYITLI_SKORLAR.read_text(encoding="utf-8"))
    parcalar = {(p.belge, p.madde): p for p in rag.parcalari_oku()}
    return {sorgu: [(parcalar[(s["belge"], s["madde"])], s["skor"]) for s in liste]
            for sorgu, liste in veri["skorlar"].items()}


def cevrimdisi_calistir() -> tuple[list[dict], dict]:
    vakalar = json.loads(VAKA_DOSYASI.read_text(encoding="utf-8"))["vakalar"]
    skorlar = kayitli_skorlari_yukle()
    kayitlar = [vakayi_degerlendir(skorlar[v["sorgu"]], v) for v in vakalar]
    return kayitlar, ozetle(kayitlar)


def main() -> None:
    vakalar = json.loads(VAKA_DOSYASI.read_text(encoding="utf-8"))["vakalar"]
    cevrimdisi = "--cevrimdisi" in sys.argv[1:]
    if cevrimdisi:
        skorlar = kayitli_skorlari_yukle()
    else:
        istemci = rag.qdrant_ac()
        if not istemci.collection_exists(rag.KOLEKSIYON):
            rag.indeksi_olustur(istemci, rag.parcalari_oku())
        skorlar = {v["sorgu"]: rag.vektor_ara(istemci, v["sorgu"]) for v in vakalar}   # 24 gömme isteği
        istemci.close()
        KAYITLI_SKORLAR.write_text(json.dumps({"tarih": datetime.now().isoformat(timespec="seconds"), "skorlar": {
            s: [{"belge": p.belge, "madde": p.madde, "skor": round(k, 5)} for p, k in liste]
            for s, liste in skorlar.items()}}, ensure_ascii=False, indent=1), encoding="utf-8")
    kayitlar = [vakayi_degerlendir(skorlar[v["sorgu"]], v) for v in vakalar]
    ozet = ozetle(kayitlar)

    zaman = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    ek = "_cevrimdisi" if cevrimdisi else ""
    SONUC_KLASORU.mkdir(parents=True, exist_ok=True)
    dosya = SONUC_KLASORU / f"{zaman}_rag{ek}.json"
    ayar = {"esik": rag.BENZERLIK_ESIGI, "parca_sayisi": rag.ACIKLAMA_PARCA_SAYISI, "hibrit_agirlik": rag.HIBRIT_AGIRLIK}
    dosya.write_text(json.dumps({"ayar": ayar, "ozet": ozet, "vakalar": kayitlar}, ensure_ascii=False, indent=2),
                     encoding="utf-8")
    n = len(kayitlar)
    satirlar = [f"# RAG kaynak isabeti ({zaman}{ek})", "",
                f"Eşik: {rag.BENZERLIK_ESIGI} · Bulgu başına gösterilen parça: {rag.ACIKLAMA_PARCA_SAYISI} · "
                f"Hibrit ağırlık: {rag.HIBRIT_AGIRLIK} · Hakem: insan etiketli doğru madde, birebir eşleşme", "",
                "| Mod | N | isabet@1 | Gösterilen doğru | Gösterilen yanlış kaynak |", "|---|---|---|---|---|"]
    for ad, o in ozet.items():
        satirlar.append(f"| {ad} | {n} | {o['isabet_1']}/{n} | {o['gosterilen_dogru']}/{n} | {o['yanlis_kaynak']} |")
    satirlar += ["", "| ID | Sorgu | Beklenen | Vektör: 1. parça (skor) | Hibrit: 1. parça (skor) |", "|---|---|---|---|---|"]
    for k in kayitlar:
        def hucre(m):
            g = k[m]["getirilen"][0] if k[m]["getirilen"] else {"madde": "-", "skor": "-"}
            isaret = "✅" if k[m]["gosterilen_dogru"] else ("🟡" if k[m]["isabet_1"] else "❌")
            return f"{isaret} {g['madde']} ({g['skor']})"
        satirlar.append(f"| {k['id']} | {k['sorgu']} | {', '.join(k['beklenen'])} | {hucre('vektör')} | {hucre('hibrit')} |")
    satirlar += ["", "✅ doğru madde gösterildi · 🟡 doğru madde 1. sırada ama eşiğin altında (gösterilmedi) · ❌ yanlış madde 1. sırada"]
    dosya.with_suffix(".md").write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    for ad, o in ozet.items():
        print(f"{ad:7} isabet@1 {o['isabet_1']}/{n} | gösterilen doğru {o['gosterilen_dogru']}/{n} "
              f"| gösterilen yanlış kaynak {o['yanlis_kaynak']}")
    print(f"Rapor: {dosya.with_suffix('.md').relative_to(PROJE)}")


if __name__ == "__main__":
    main()
