# vitacheck/maliyet.py: FİYAT TABLOSU ve istek başı maliyet (tek kaynak)
# Hem uygulama (iz kaydı + ekrandaki maliyet) hem maliyet_hesapla.py bu tabloyu kullanır.

# USD / 1 milyon token (girdi, çıktı). Kaynak: sağlayıcıların fiyat sayfaları, Aralık 2026; değişebilir.
FIYATLAR = {
    "gemini-4-hydrogen": (1.50, 7.50),
    "qwen/qwen3.8-27b": (0.80, 4.00),
}
GOMME_FIYATI = 0.15   # gemini-embedding-001, USD / 1M token


def istek_maliyeti(model: str, girdi: float, ucretli_cikti: float) -> float | None:
    """Bir isteğin USD maliyeti. Model tabloda yoksa None (bilinmiyor)."""
    if model not in FIYATLAR:
        return None
    f_girdi, f_cikti = FIYATLAR[model]
    return (girdi * f_girdi + ucretli_cikti * f_cikti) / 1_000_000


def ucretli_cikti(girdi: int, cikti: int, toplam: int) -> int:
    """Ücretlendirilen çıktı = toplam − girdi (cevap + varsa düşünme); toplam yoksa cevap tokenı."""
    return max(toplam - girdi, cikti) if toplam else cikti
