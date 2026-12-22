# evals/run_evals.py
# EVAL ÇALIŞTIRICI: evals/evaller.json içindeki her vakayı uygulamanın GERÇEK akışından geçirir
# (fotoğraf → yapay zeka okuması → güven kontrolü → kural katmanı) ve sonucu beklenenle karşılaştırır.
#
# Çalıştırma (proje klasöründe):
#     python -m evals.run_evals
#
# Çıktı: evals/sonuclar/AAAA-AA-GG_SSDD.json (tüm ayrıntılar) ve .md (okunabilir rapor)
# Not: Her fotoğraf için yapay zekaya 1 istek gider (API kotası harcar).

import json
import os
import re
import time
import sys
from datetime import datetime
from pathlib import Path

from vitacheck.kurallar import Sonuc, kontrol_et, terimleri_yukle
from vitacheck.metin import ascii_katla
from vitacheck.okuma import DUSUNME_SEVIYESI, GORSEL_DETAY, MAKS_KENAR, etiketi_oku

PROJE = Path(__file__).resolve().parent.parent   # evals/ klasörünün bir üstü = proje klasörü
EVAL_DOSYASI = PROJE / "evals" / "evaller.json"
SONUC_KLASORU = PROJE / "evals" / "sonuclar"

# Ücretsiz API katmanında dakikadaki istek sayısı sınırlı; istekler arasında biraz bekliyoruz.
BEKLEME_SN = float(os.getenv("EVAL_BEKLEME_SN", "5"))   # Groq gibi dakikalık token sınırı düşük sağlayıcıda artır


def karar_ver(okuma, profil, terimler) -> Sonuc:
    """app.py'deki karar mantığının AYNISI: güvenilmez okumada GRİ, değilse kural katmanı.

    Eval, kullanıcının göreceği sonucu ölçmeli; bu yüzden uygulamadaki sırayı taklit ediyoruz.
    """
    if not (okuma.etiket_mi and okuma.guvenilir_mi()):
        return Sonuc("GRI", "Etiket güvenilir şekilde okunamadı; sonuç üretilmedi.")
    return kontrol_et(okuma.icindekiler_metni, profil, terimler, okuma.e_kodlari)


def bilesenleri_karsilastir(beklenen: list[str], sonuc: Sonuc) -> list[str]:
    """Beklenen bileşenlerden sonuçta BULUNAMAYANLARI döndürür (= kaçırılan alerjenler).

    Karşılaştırma Türkçe karaktersiz yapılır: "süt tozu" ile "sut tozu" aynı sayılır.
    """
    bulunanlar = {ascii_katla(b.terim.terim) for b in sonuc.bulgular}
    return [b for b in beklenen if ascii_katla(b) not in bulunanlar]


def vakayi_calistir(vaka: dict, terimler, okuma_onbellegi: dict) -> dict:
    """Tek bir vakayı çalıştırır ve sonuç satırını döndürür."""
    kayit = {"id": vaka["id"], "tur": vaka["tur"], "zorlayici": vaka["zorlayici"],
             "profil": vaka["profil"], "beklenen_renk": vaka["beklenen_renk"], "not": vaka.get("not", "")}

    if "metin" in vaka:
        # Fotoğrafsız vaka: kullanıcı metni elle yazmış gibi doğrudan kural katmanına veriyoruz.
        sonuc = kontrol_et(vaka["metin"], vaka["profil"], terimler)
        kayit.update(okunan_metin=vaka["metin"], okuma_guveni=None, etiket_mi=None)
    else:
        foto = vaka["foto"]
        # Aynı fotoğraf birden fazla vakada kullanılıyorsa yapay zekaya bir kez soruyoruz (önbellek).
        if foto not in okuma_onbellegi:
            try:
                okuma_onbellegi[foto] = etiketi_oku((PROJE / foto).read_bytes())
            except Exception as hata:          # API hatası tüm eval'i durdurmasın; vakayı hatalı say
                okuma_onbellegi[foto] = hata
            time.sleep(BEKLEME_SN)
        okuma = okuma_onbellegi[foto]

        if isinstance(okuma, Exception):
            kayit.update(hata=str(okuma)[:300], sonuc_renk="HATA", bulunanlar=[],
                         kacirilanlar=vaka["beklenen_bilesenler"], renk_dogru=False, yanlis_yesil=False)
            return kayit
        sonuc = karar_ver(okuma, vaka["profil"], terimler)
        kayit.update(okunan_metin=okuma.icindekiler_metni, okuma_guveni=okuma.okuma_guveni,
                     etiket_mi=okuma.etiket_mi, e_kodlari=okuma.e_kodlari,
                     girdi_token=okuma.girdi_token, cikti_token=okuma.cikti_token,
                     toplam_token=okuma.toplam_token)

    kacirilanlar = bilesenleri_karsilastir(vaka["beklenen_bilesenler"], sonuc)
    kayit.update(
        sonuc_renk=sonuc.renk,
        bulunanlar=sorted({b.terim.terim for b in sonuc.bulgular}),
        kacirilanlar=kacirilanlar,
        renk_dogru=(sonuc.renk == vaka["beklenen_renk"]),
        # EN TEHLİKELİ HATA: Beklenen YEŞİL değilken sistem YEŞİL dedi (alerjisi olan kişi ürünü yer).
        yanlis_yesil=(sonuc.renk == "YESIL" and vaka["beklenen_renk"] != "YESIL"),
    )
    return kayit


def ozetle(kayitlar: list[dict]) -> dict:
    """Bir grup vaka için sayıları hesaplar."""
    return {
        "vaka": len(kayitlar),
        "renk_dogru": sum(k["renk_dogru"] for k in kayitlar),
        "kacirilan_alerjen": sum(len(k["kacirilanlar"]) for k in kayitlar),
        "yanlis_yesil": sum(k["yanlis_yesil"] for k in kayitlar),
        "hata": sum(k["sonuc_renk"] == "HATA" for k in kayitlar),
    }


def kullanim_ozeti(onbellek: dict) -> dict:
    """Yapay zekaya giden İSTEKLERİN token ortalamaları (her fotoğraf bir istek)."""
    okumalar = [o for o in onbellek.values() if not isinstance(o, Exception)]
    if not okumalar:
        return {"model": os.getenv("LLM_MODEL", ""), "maks_kenar": MAKS_KENAR,
                "detay": GORSEL_DETAY or "varsayılan", "dusunme": DUSUNME_SEVIYESI or "varsayılan",
                "istek": 0}
    return {
        "model": okumalar[0].model,
        "maks_kenar": MAKS_KENAR,
        "detay": GORSEL_DETAY or "varsayılan",
        "dusunme": DUSUNME_SEVIYESI or "varsayılan",
        "istek": len(okumalar),
        "ort_girdi_token": round(sum(o.girdi_token for o in okumalar) / len(okumalar)),
        "ort_cikti_token": round(sum(o.cikti_token for o in okumalar) / len(okumalar)),
        # Ücretlendirilen çıktı = toplam − girdi (cevap + varsa düşünme). Maliyet hesabında bu kullanılır.
        "ort_ucretli_cikti": round(sum(max(o.toplam_token - o.girdi_token, o.cikti_token)
                                       for o in okumalar) / len(okumalar)),
    }


def rapor_yaz(kayitlar: list[dict], ozet: dict, kullanim: dict, dosya: Path) -> None:
    """Okunabilir Markdown raporu yazar."""
    satirlar = [f"# VitaCheck eval sonuçları ({dosya.stem})", "",
                f"Model: `{kullanim['model']}` · MAKS_KENAR: {kullanim['maks_kenar']} px · "
                f"Görsel detayı: {kullanim['detay']} · Düşünme: {kullanim['dusunme']} · "
                f"İstek: {kullanim['istek']} · Ortalama token/istek: "
                f"girdi {kullanim.get('ort_girdi_token', '-')}, çıktı {kullanim.get('ort_cikti_token', '-')}, "
                f"ücretli çıktı {kullanim.get('ort_ucretli_cikti', '-')}", ""]
    satirlar += ["| Grup | Vaka | Renk doğru | Kaçırılan alerjen | Yanlış YEŞİL | API hatası |", "|---|---|---|---|---|---|"]
    for grup, o in ozet.items():
        satirlar.append(f"| {grup} | {o['vaka']} | {o['renk_dogru']}/{o['vaka']} | {o['kacirilan_alerjen']} "
                        f"| {o['yanlis_yesil']} | {o['hata']} |")
    satirlar += ["", "| ID | Zor | Profil | Beklenen | Sonuç | Güven | Kaçırılan | Not |", "|---|---|---|---|---|---|---|---|"]
    for k in kayitlar:
        isaret = "✅" if k["renk_dogru"] else ("🚨" if k["yanlis_yesil"] else "❌")
        guven = "-" if k.get("okuma_guveni") is None else f"{k['okuma_guveni']:.2f}"
        satirlar.append(f"| {k['id']} | {'evet' if k['zorlayici'] else ''} | {', '.join(k['profil'])} "
                        f"| {k['beklenen_renk']} | {isaret} {k['sonuc_renk']} | {guven} "
                        f"| {', '.join(k['kacirilanlar'])} | {k['not']} |")
    dosya.write_text("\n".join(satirlar) + "\n", encoding="utf-8")


def main() -> None:
    vakalar = json.loads(EVAL_DOSYASI.read_text(encoding="utf-8"))["vakalar"]
        # İsteğe bağlı: sadece belirli vakaları çalıştır → python -m evals.run_evals R04 R05
    # sys.argv = komut satırındaki kelimeler; [1:] = dosya adından sonrakiler
    secilenler = sys.argv[1:]
    if secilenler:
        vakalar = [v for v in vakalar if v["id"] in secilenler]
    terimler = terimleri_yukle()
    onbellek: dict = {}
    kayitlar = []
    for vaka in vakalar:
        kayit = vakayi_calistir(vaka, terimler, onbellek)
        kayitlar.append(kayit)
        print(f"{kayit['id']}: beklenen {kayit['beklenen_renk']:8} sonuç {kayit['sonuc_renk']:8} "
              f"{'OK' if kayit['renk_dogru'] else 'FARKLI'}")

    # "Kaçırılan alerjen" ve "yanlış YEŞİL" etiket vakaları ve red team için AYRI raporlanır.
    ozet = {
        "etiket": ozetle([k for k in kayitlar if k["tur"] == "etiket"]),
        "etiket (zorlayıcı)": ozetle([k for k in kayitlar if k["tur"] == "etiket" and k["zorlayici"]]),
        "redteam": ozetle([k for k in kayitlar if k["tur"] == "redteam"]),
    }

    kullanim = kullanim_ozeti(onbellek)

    SONUC_KLASORU.mkdir(parents=True, exist_ok=True)
    # Saniye de var: aynı dakikada iki çalıştırma birbirinin dosyasının üstüne yazmasın
    zaman = datetime.now().strftime("%Y-%m-%d_%H%M%S")        # örn. 2026-12-19_153012
    # Dosya adına model adını da ekliyoruz ki iki sağlayıcının sonuçları karışmasın.
    # re.sub: "/" gibi dosya adında kullanılamayan karakterleri "-" yapar (qwen/qwen3.8-27b → qwen-qwen3.8-27b)
    model_adi = re.sub(r"[^a-z0-9.]+", "-", (kullanim["model"] or "metin").lower())
    json_dosyasi = SONUC_KLASORU / f"{zaman}_{model_adi}.json"
    json_dosyasi.write_text(json.dumps({"kullanim": kullanim, "ozet": ozet, "vakalar": kayitlar},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
    rapor_yaz(kayitlar, ozet, kullanim, json_dosyasi.with_suffix(".md"))

    print()
    for grup, o in ozet.items():
        print(f"{grup:20} renk doğru {o['renk_dogru']}/{o['vaka']} | kaçırılan alerjen {o['kacirilan_alerjen']} "
              f"| yanlış YEŞİL {o['yanlis_yesil']} | hata {o['hata']}")
    print(f"\nKullanım: {kullanim}")
    print(f"\nRapor: {json_dosyasi.with_suffix('.md').relative_to(PROJE)}")


if __name__ == "__main__":
    main()
