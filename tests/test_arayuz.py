# tests/test_arayuz.py
# Görsel kimlik bileşenlerinin temel testleri.

import pytest

from vitacheck.arayuz import SONUC_GORUNUMU, sonuc_karti


@pytest.mark.parametrize("renk", ["YESIL", "SARI", "KIRMIZI", "GRI"])
def test_her_renk_icin_kart_uretilir(renk):
    kart = sonuc_karti(renk, "Deneme mesajı")
    assert SONUC_GORUNUMU[renk][0] in kart     # başlık kartta
    assert "<svg" in kart                       # emoji değil, kendi ikonumuz


def test_mesajdaki_html_kacislanir():
    # Güvenlik: etiket metninden gelen "<script>" sayfaya kod olarak karışmamalı
    kart = sonuc_karti("KIRMIZI", "<script>alert(1)</script>")
    assert "<script>" not in kart
    assert "&lt;script&gt;" in kart
