# vitacheck/iz.py: YEREL İZ (trace) KAYDI
# Her kontrol akışı bir "iz"dir; izin içinde adımlar vardır: okuma → kontrol → rag.
# Her adım için süre (ms), durum (tamam/hata) ve birkaç SAYISAL bilgi tutulur (model, token, güven, renk...).
#
# Neden Langfuse değil? Dış servis + ek anahtar gerektirmeden aynı bilgiyi JSON Lines dosyasında tutuyoruz;
# ders belgesi "Langfuse projesi ya da yerel iz" diyor. Her satır bir izdir, Langfuse'a da aktarılabilir.
#
# GİZLİLİK (KVKK): İze fotoğraf, içindekiler metni, profil (alerji) adları ve anahtarlar YAZILMAZ.
# Bu alanlar YASAK_ALANLAR ile engellenir; yanlışlıkla eklenirse ValueError verir (testle doğrulanır).

import json
import os
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from vitacheck.maliyet import istek_maliyeti, ucretli_cikti
from vitacheck.okuma import ISTEM_SURUMU

PROJE = Path(__file__).resolve().parent.parent
# Varsayılan: data/izler/izler.jsonl (.gitignore'da). Eval koşucusu kendi dosyasını verir.
VARSAYILAN_DOSYA = Path(os.getenv("IZ_DOSYASI", PROJE / "data" / "izler" / "izler.jsonl"))

# İze asla yazılmaması gereken bilgiler (sağlık verisi, kişisel veri, gizli anahtar)
YASAK_ALANLAR = {"profil", "profil_adlari", "foto", "fotograf", "icindekiler_metni", "metin",
                 "icerik", "api_key", "anahtar"}


class Iz:
    """Bir kontrol akışının izi. Kullanım:

        iz = Iz("etiket_kontrolu")
        with iz.adim("okuma", model="...") as adim:
            okuma = etiketi_oku(...)
            adim["okuma_guveni"] = okuma.okuma_guveni
        iz.kaydet()
    """

    def __init__(self, ad: str, **bilgi):
        self._yasak_kontrol(bilgi)
        self.iz_id = uuid.uuid4().hex[:12]          # Rastgele kimlik; kullanıcıyla ilişkilendirilemez
        self.ad = ad
        self.zaman = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.bilgi = bilgi
        self.adimlar: list[dict] = []

    @staticmethod
    def _yasak_kontrol(alanlar: dict) -> None:
        yasak = YASAK_ALANLAR & set(alanlar)
        if yasak:
            raise ValueError(f"İze yazılamaz (gizlilik): {sorted(yasak)}")

    @contextmanager
    def adim(self, ad: str, **bilgi):
        """Bir adımı ölçer. with bloğu içinde dönen sözlüğe bilgi eklenebilir.

        Hata olursa adım 'hata' olarak kaydedilir ve hata YUKARI iletilir (akış değişmez).
        """
        self._yasak_kontrol(bilgi)
        kayit = {"ad": ad, **bilgi}
        baslangic = time.perf_counter()
        try:
            yield kayit
            kayit["durum"] = "tamam"
        except Exception as hata:
            kayit["durum"] = "hata"
            kayit["hata_turu"] = type(hata).__name__   # Mesajın kendisi değil, sadece türü
            raise
        finally:
            kayit["sure_ms"] = round((time.perf_counter() - baslangic) * 1000, 1)
            self._yasak_kontrol(kayit)              # with içinde eklenen alanlar da denetlenir
            self.adimlar.append(kayit)

    def sozluk(self) -> dict:
        return {"iz_id": self.iz_id, "ad": self.ad, "zaman": self.zaman, **self.bilgi,
                "toplam_ms": round(sum(a["sure_ms"] for a in self.adimlar), 1),
                "adimlar": self.adimlar}

    def kaydet(self, dosya: Path | None = None) -> Path | None:
        """İzi JSON Lines dosyasına bir satır olarak ekler. Yazılamazsa uygulamayı durdurmaz."""
        dosya = Path(dosya or VARSAYILAN_DOSYA)
        try:
            dosya.parent.mkdir(parents=True, exist_ok=True)
            with dosya.open("a", encoding="utf-8") as f:
                f.write(json.dumps(self.sozluk(), ensure_ascii=False) + "\n")
            return dosya
        except OSError:
            return None


def okuma_bilgisi(okuma) -> dict:
    """EtiketOkuma nesnesinden ize yazılabilecek SAYISAL/teknik alanları seçer (metin hariç)."""
    ucretli = ucretli_cikti(okuma.girdi_token, okuma.cikti_token, okuma.toplam_token)
    maliyet = istek_maliyeti(okuma.model, okuma.girdi_token, ucretli)
    return {"model": okuma.model, "istem_surumu": ISTEM_SURUMU, "girdi_token": okuma.girdi_token, "cikti_token": okuma.cikti_token,
            "toplam_token": okuma.toplam_token,
            "maliyet_usd": None if maliyet is None else round(maliyet, 6), "okuma_guveni": okuma.okuma_guveni,
            "etiket_mi": okuma.etiket_mi, "guvenilir": okuma.guvenilir_mi(),
            "e_kodu_sayisi": len(okuma.e_kodlari), "karakter_sayisi": len(okuma.icindekiler_metni)}
