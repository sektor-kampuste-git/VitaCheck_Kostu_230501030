# maliyet_hesapla.py: İSTEK BAŞI ve AYLIK MALİYET + KALDIRAÇ DEĞERLENDİRMESİ
# Token sayılarını TAHMİN etmez; eval koşularında sağlayıcının döndürdüğü gerçek sayıları
# (evals/sonuclar/*.json içindeki girdi_token / cikti_token / toplam_token) okur.
#
# Çalıştırma (proje klasöründe, ağ ve API anahtarı gerekmez):
#     python maliyet_hesapla.py                          # ekrana yazar
#     python maliyet_hesapla.py --md docs/maliyet_raporu.md   # tarihli Markdown raporu da yazar
#     python maliyet_hesapla.py --kullanici 5000 --etiket 30 --onbellek-orani 0.4
#     python maliyet_hesapla.py --abonelik 2.99 --donusum 0.03          # ROI varsayımlarını değiştir

import argparse
import json
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

PROJE = Path(__file__).resolve().parent
SONUC_KLASORU = PROJE / "evals" / "sonuclar"

# Fiyat tablosu tek yerde: vitacheck/maliyet.py (uygulama da aynı tabloyla maliyeti ekrana ve ize yazar)
from vitacheck.maliyet import FIYATLAR, GOMME_FIYATI, istek_maliyeti
RAG_TOKEN_KONTROL_BASI = 160   # Her kontrolde ≈ 4 kısa sorgu × ≈ 40 token (bileşen adları)
GORSEL_TOKEN = {"gemini-4-hydrogen": 1120, "qwen/qwen3.8-27b": 1088}   # Görselin sabit token payı (ölçüldü)
ISTEM_ONBELLEGI_ESIGI = 1024   # Çoğu sağlayıcıda istem önbelleği için gereken en kısa ortak önek (token)
ISTEM_ONBELLEGI_INDIRIMI = 0.75  # Önbellekten okunan girdi tokenında tipik indirim (iyimser varsayım)


def olcumleri_topla() -> dict:
    """Canlı eval koşularındaki her GERÇEK isteğin token sayılarını (model, düşünme ayarı) grubuna toplar.

    - Çevrimdışı koşular atlanır (istek yok).
    - Aynı fotoğraf birden çok vakada kullanıldıysa tek istek sayılır (eval önbelleği).
    - Ücretli çıktı = toplam − girdi (cevap + "düşünme"); toplam kaydedilmemişse cevap tokenı kullanılır.
    """
    gruplar = defaultdict(list)
    for dosya in sorted(SONUC_KLASORU.glob("*.json")):
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        kullanim = veri.get("kullanim") or {}
        if not kullanim.get("istek") or "mod" in kullanim:
            continue
        if kullanim.get("maks_kenar") not in (None, 1600):   # Görsel boyutu deneyleri ayrı tutulur
            continue
        anahtar = (kullanim["model"], kullanim.get("dusunme") or "varsayılan")
        gorulen = set()
        for v in veri["vakalar"]:
            girdi = v.get("girdi_token") or 0
            if not girdi:
                continue
            imza = (v.get("okunan_metin"), girdi, v.get("toplam_token"))
            if imza in gorulen:                                # önbellekten gelen tekrar okuma
                continue
            gorulen.add(imza)
            cikti = v.get("cikti_token") or 0
            toplam = v.get("toplam_token") or 0
            gruplar[anahtar].append({"girdi": girdi, "cikti": cikti,
                                     "ucretli": max(toplam - girdi, cikti) if toplam else cikti,
                                     "dusunme_olculdu": bool(toplam), "dosya": dosya.name})
    return gruplar


def ucretli_olcumler(olcumler: list[dict]) -> list[dict]:
    """Düşünme tokenı ölçülmüş istekler varsa SADECE onlar (yoksa düşünme sıfır sanılıp maliyet düşük çıkar)."""
    olculen = [o for o in olcumler if o["dusunme_olculdu"]]
    return olculen or olcumler


def ozet(olcumler: list[dict]) -> dict:
    secilen = ucretli_olcumler(olcumler)
    ucretli = [o["ucretli"] for o in secilen]
    return {"n": len(olcumler), "n_ucretli": len(secilen),
            "girdi": statistics.mean(o["girdi"] for o in olcumler),
            "cikti": statistics.mean(o["cikti"] for o in olcumler),
            "ucretli": statistics.mean(ucretli), "ucretli_min": min(ucretli), "ucretli_max": max(ucretli),
            "dusunme_olculdu": secilen[0]["dusunme_olculdu"]}


def para(x: float) -> str:
    isaret, x = ("−" if x < 0 else ""), abs(x)
    return isaret + (f"${x:.4f}" if x < 0.1 else f"${x:.2f}" if x < 10 else f"${x:,.0f}")


# ROI varsayımları (ÖLÇÜM DEĞİL; komut satırından değiştirilebilir). Uygulama ücretsiz bir prototip;
# bu bölüm "ürünleşirse kendini ne zaman öder?" sorusuna kaba bir cevap verir.
ROI_VARSAYILAN = {
    "abonelik_usd": 1.99,        # Aylık premium abonelik fiyatı
    "donusum": 0.05,             # Kullanıcıların premium'a geçen oranı
    "gelistirme_saat": 120,      # Bu projeye harcanan yaklaşık süre
    "saat_ucreti_usd": 10.0,     # Geliştirme saatinin değeri
    "sabit_aylik_usd": 0.0,      # Barındırma (Streamlit Community Cloud ücretsiz)
    "manuel_dk": 2.0,            # Bir etiketi elle, alerjen adlarını bilerek okuma süresi (dk)
    "vitacheck_dk": 0.5,         # Fotoğraf + onay + sonuç süresi (dk)
}


def roi_bolumu(maliyetler: dict, kullanici: int, etiket: int, v: dict) -> list[str]:
    """Kullanıcının kazandığı zaman ve işletme açısından geri ödeme ayı (varsayımlarla)."""
    istek_ay = kullanici * etiket
    gelir = kullanici * v["donusum"] * v["abonelik_usd"]
    yatirim = v["gelistirme_saat"] * v["saat_ucreti_usd"]
    kazanilan_dk = etiket * (v["manuel_dk"] - v["vitacheck_dk"])
    s = ["## 6. ROI ve geri ödeme (varsayımlarla)", "",
         f"Varsayımlar: premium ${v['abonelik_usd']}/ay, dönüşüm %{v['donusum'] * 100:.0f}, geliştirme "
         f"{v['gelistirme_saat']} saat × ${v['saat_ucreti_usd']:.0f} = **${yatirim:,.0f}** yatırım, barındırma "
         f"${v['sabit_aylik_usd']:.0f}/ay. Kullanıcı tarafı: etiket başına {v['manuel_dk']:.1f} dk → "
         f"{v['vitacheck_dk']:.1f} dk, yani kullanıcı başına ayda **≈ {kazanilan_dk:.0f} dk** kazanç.", "",
         "| Model | Aylık gelir | Aylık maliyet | Aylık net | **Geri ödeme** |", "|---|---|---|---|---|"]
    for (model, dusunme), (istek, _) in sorted(maliyetler.items()):
        gider = istek * istek_ay + istek_ay * RAG_TOKEN_KONTROL_BASI * GOMME_FIYATI / 1e6 + v["sabit_aylik_usd"]
        net = gelir - gider
        geri = f"{yatirim / net:.1f} ay" if net > 0 else "ödemez (zarar)"
        s.append(f"| `{model}` · {dusunme} | {para(gelir)} | {para(gider)} | {para(net)} | **{geri}** |")
    s += ["", "**Yorum:** Model kademesi ROI'yi belirliyor: Bu varsayımlarla Groq ile ürün kendini öderken Gemini "
          "varsayılan ayarla aynı gelir maliyeti bile karşılamıyor; düşük düşünmeyle de geri ödeme pratikte yok. Varsayımlar kaba tahmindir (dönüşüm ve fiyat "
          "pazar araştırmasıyla doğrulanmadı); amaç kaldıraçların ROI'ye etkisini göstermektir.", ""]
    return s


def rapor(kullanici: int, etiket: int, onbellek_orani: float, roi: dict | None = None) -> str:
    gruplar = olcumleri_topla()
    istek_ay = kullanici * etiket
    gomme_ay = istek_ay * RAG_TOKEN_KONTROL_BASI * GOMME_FIYATI / 1_000_000
    s = [f"# VitaCheck maliyet raporu ({date.today():%d.%m.%Y})", "",
         f"Üretildi: `python maliyet_hesapla.py` · Varsayım: {kullanici:,} kullanıcı × {etiket} etiket/ay = "
         f"**{istek_ay:,} okuma isteği/ay** · Token sayıları eval koşularından ölçüldü (`evals/sonuclar/`).", ""]

    # 1) İstek başı ve aylık maliyet
    s += ["## 1. İstek başı ve aylık maliyet", "",
          "| Model · düşünme | Ölçülen istek | Girdi token | Ücretli çıktı² (ort. / min–max) | Fiyat girdi/çıktı (1M) "
          "| İstek başı | Aylık okuma | Aylık RAG | **Aylık toplam** |",
          "|---|---|---|---|---|---|---|---|---|"]
    maliyetler = {}
    for (model, dusunme), olcumler in sorted(gruplar.items()):
        o = ozet(olcumler)
        istek = istek_maliyeti(model, o["girdi"], o["ucretli"])
        maliyetler[(model, dusunme)] = (istek, o)
        not_ = "" if o["dusunme_olculdu"] else " ¹"
        f_girdi, f_cikti = FIYATLAR[model]
        s.append(f"| `{model}` · {dusunme} | {o['n']} | {o['girdi']:,.0f} | {o['ucretli']:,.0f} "
                 f"({o['ucretli_min']}–{o['ucretli_max']}; n={o['n_ucretli']}){not_} | ${f_girdi:.2f} / ${f_cikti:.2f} | {para(istek)} "
                 f"| {para(istek * istek_ay)} | {para(gomme_ay)} | **{para(istek * istek_ay + gomme_ay)}** |")
    s += ["", "¹ Bu koşularda toplam token kaydedilmiyordu; varsa düşünme tokenı sayılmamış olabilir.",
          "² Ücretli çıktı = cevap + düşünme. Düşünmesi ölçülmüş istek varsa yalnızca onlar kullanılır (n).",
          f"RAG gömme: kontrol başına ≈ {RAG_TOKEN_KONTROL_BASI} token × ${GOMME_FIYATI}/1M "
          "(gemini-embedding-001).", ""]

    gemini = maliyetler.get(("gemini-4-hydrogen", "varsayılan"))
    groq = maliyetler.get(("qwen/qwen3.8-27b", "varsayılan"))

    # 2) Model kademesi
    s += ["## 2. Model kademesi (gerekçe)", ""]
    if gemini and groq:
        fark = 1 - groq[0] / gemini[0]
        s += [f"- Görev **yalnızca okuma** (fotoğraftaki metni JSON'a dökmek); karar kural katmanında. "
              "Bu yüzden büyük/akıllı bir model gerekmez: en ucuz kademe, eval'i geçtiği sürece yeterlidir.",
              f"- Aynı 27 fotoğraflı vakada Groq · Qwen 3.8 27B, Gemini 4 Hydrogen'a göre doğrulukta eşit ya da daha iyi "
              f"(etiket vakaları 17/17'ye 16/17) ve istek başına **%{fark * 100:.0f} daha ucuz** "
              f"({para(groq[0])} / {para(gemini[0])}).",
              "- **Seçim:** canlı demo Groq · Qwen ile çalışır; Gemini ikinci sağlayıcı (yedek) olarak kalır. "
              "Daha küçük kademeler (ör. Flash-Lite sınıfı) ölçülmedi; seçim yalnızca ölçülen iki model arasındadır.", ""]

    # 3) max_tokens
    s += ["## 3. `max_tokens` (cevap tavanı)", ""]
    if gemini:
        olcumler = ucretli_olcumler(gruplar[("gemini-4-hydrogen", "varsayılan")])
        s += ["`max_tokens` ortalama maliyeti düşürmez: ödenen, modelin gerçekte ürettiği tokendır. "
              "Yalnızca **en kötü durumu** sınırlar. Düşünen modellerde düşünme tokenları da bu tavana sayılabildiği için "
              "düşük tavan JSON cevabını yarıda kesip okuma hatasına yol açar.", "",
              "| Tavan | Gemini en kötü istek maliyeti | Ölçülen isteklerden kesilecek olan |", "|---|---|---|",
              f"| yok | {para(istek_maliyeti('gemini-4-hydrogen', gemini[1]['girdi'], gemini[1]['ucretli_max']))} | 0/{len(olcumler)} |"]
        for tavan in (256, 512, 1024):
            kesilen = sum(o["ucretli"] > tavan for o in olcumler)
            en_kotu = istek_maliyeti("gemini-4-hydrogen", gemini[1]["girdi"], min(gemini[1]["ucretli_max"], tavan))
            s.append(f"| {tavan} | {para(en_kotu)} | {kesilen}/{len(olcumler)} |")
        s += ["", f"Cevap JSON'u ≈ {gemini[1]['cikti']:.0f} token. **Değerlendirme:** 256–512 tavanı ölçülen isteklerin "
              "bir kısmını keserdi (okuma hatası). 1024 hiçbirini kesmeden kontrolsüz uzun düşünmeye tavan koyar; "
              "maliyete etkisi bu ölçümlerde sıfırdır. Kodda şu an tavan yok; ölçek büyürse güvenlik tavanı olarak 1024 önerilir.", ""]

    # 4) Önbellek
    s += ["## 4. Önbellek", "", "| Önbellek türü | Hesap | Aylık etkisi | Değerlendirme |", "|---|---|---|---|"]
    if gemini:
        istem_token = gemini[1]["girdi"] - GORSEL_TOKEN["gemini-4-hydrogen"]
        tasarruf = istem_token * FIYATLAR["gemini-4-hydrogen"][0] * ISTEM_ONBELLEGI_INDIRIMI / 1e6 * istek_ay
        s.append(f"| İstem önbelleği (sistem istemi) | Sabit önek ≈ {istem_token:.0f} token < ≈ {ISTEM_ONBELLEGI_ESIGI} token eşiği; "
                 f"görsel her istekte farklı | En iyimser hâliyle −{para(tasarruf)} (Gemini) | Önek çok kısa; büyük olasılıkla "
                 "hiç devreye girmez. **Etkisiz** |")
    if groq:
        temel = groq[0] * istek_ay
        s.append(f"| Sonuç önbelleği (aynı ürün) | Popüler ürünler tekrar okunmaz; isabet oranı %{onbellek_orani * 100:.0f} "
                 f"(varsayım) | Groq: {para(temel)} → {para(temel * (1 - onbellek_orani))} | Aynı ürünün iki fotoğrafı "
                 "hiçbir zaman bayt olarak aynı değildir; barkod ile anahtarlanmalı. **Uygulanmadı** (barkod okuma yok) |")
    s.append(f"| Gömme önbelleği (RAG) | Bileşen adları çok tekrar eder ('süt tozu', 'fındık') | {para(gomme_ay)} → ≈ $0 "
             "| Toplamın < %1'i. **Gereksiz** |")
    s += ["", "## 5. Sonuç", "",
          "Ölçülen en etkili kaldıraç **model kademesi / sağlayıcı seçimidir**. Düşünme seviyesi orta etkilidir. "
          "`max_tokens` maliyet değil risk kaldıracıdır. Önbelleklerden yalnızca barkodla anahtarlanmış sonuç önbelleği "
          "anlamlı tasarruf sağlar ve ileride yapılacak işler arasındadır.",
          "Örneklem küçüktür (Gemini'de ücretsiz katman kotası nedeniyle istek sayısı az); sonuçlar yön gösterir.", ""]
    s += roi_bolumu(maliyetler, kullanici, etiket, roi or ROI_VARSAYILAN)
    return "\n".join(s)


def main() -> None:
    ayr = argparse.ArgumentParser(description="VitaCheck maliyet hesabı (ölçülen token sayılarından)")
    ayr.add_argument("--kullanici", type=int, default=1000, help="Aylık kullanıcı sayısı (varsayılan 1000)")
    ayr.add_argument("--etiket", type=int, default=20, help="Kullanıcı başına aylık etiket (varsayılan 20)")
    ayr.add_argument("--onbellek-orani", type=float, default=0.3, help="Sonuç önbelleği isabet oranı varsayımı")
    ayr.add_argument("--abonelik", type=float, default=ROI_VARSAYILAN["abonelik_usd"], help="ROI: aylık abonelik (USD)")
    ayr.add_argument("--donusum", type=float, default=ROI_VARSAYILAN["donusum"], help="ROI: premium'a geçiş oranı")
    ayr.add_argument("--md", type=Path, help="Raporu bu Markdown dosyasına da yaz")
    a = ayr.parse_args()
    roi = {**ROI_VARSAYILAN, "abonelik_usd": a.abonelik, "donusum": a.donusum}
    metin = rapor(a.kullanici, a.etiket, a.onbellek_orani, roi)
    print(metin)
    if a.md:
        a.md.write_text(metin, encoding="utf-8")
        print(f"Yazıldı: {a.md}")


if __name__ == "__main__":
    main()
