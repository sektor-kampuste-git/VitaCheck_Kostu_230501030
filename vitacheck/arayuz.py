# vitacheck/arayuz.py
# GÖRSEL KİMLİK: VitaCheck'e özgü renkler, ikonlar ve sonuç kartları.
# app.py ekran AKIŞINI, bu dosya ekranın GÖRÜNÜMÜNÜ yönetir.
#
# Renk paleti (ilham: koyu yeşil doku, lacivert, buğday/ekmek tonları, taze yeşil):
#   ORMAN   #2F4A2C  ana renk: düğmeler, başlık şeridi
#   LACIVERT#0B1A4A  yazı ve başlıklar
#   FILIZ   #8FD14F  taze yeşil vurgu (logo yaprağı)
#   BUGDAY  #C98A3E  sıcak vurgu (adım numaraları, ince çizgiler)
#   KREM    #F8F4EA  sayfa zemini (etiket kâğıdı gibi)
#
# İkonlar emoji değil, bu dosyada çizilmiş SVG'ler: hepsi bir "etiket" (tag) biçimi üzerine
# kurulu; ürünün işi etiket okumak olduğu için görsel dil de etiketten geliyor.

import html

PALET = {
    "orman": "#2F4A2C",
    "lacivert": "#0B1A4A",
    "filiz": "#8FD14F",
    "bugday": "#C98A3E",
    "krem": "#F8F4EA",
}

# --- SVG ikonlar ---
# Ortak etiket gövdesi: sol tarafı sivri, delikli bir fiyat/ürün etiketi.
_ETIKET = ('<path d="M3 12 L8 5 H20 a1.5 1.5 0 0 1 1.5 1.5 V17.5 A1.5 1.5 0 0 1 20 19 H8 Z" '
           'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'
           '<circle cx="8.6" cy="12" r="1.2" fill="currentColor"/>')

_ISARETLER = {
    "YESIL": '<path d="M12 12.2 l2.4 2.4 l4.4 -4.6" fill="none" stroke="currentColor" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round"/>',
    "SARI": '<path d="M15.6 8.6 V12.8" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"/>'
            '<circle cx="15.6" cy="15.7" r="1.15" fill="currentColor"/>',
    "KIRMIZI": '<path d="M13 9.6 l5.2 5.2 M18.2 9.6 l-5.2 5.2" stroke="currentColor" stroke-width="2.1" '
               'stroke-linecap="round"/>',
    "GRI": '<path d="M13.6 10.4 a2.1 2.1 0 1 1 2.9 1.9 c-.6 .3 -.9 .7 -.9 1.4" fill="none" '
           'stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>'
           '<circle cx="15.6" cy="16.2" r="1.05" fill="currentColor"/>',
}


def durum_ikonu(renk: str, boyut: int = 30) -> str:
    """Sonuç rengine göre etiket ikonu (tik, ünlem, çarpı, soru işareti)."""
    return (f'<svg width="{boyut}" height="{boyut}" viewBox="0 0 24 24" aria-hidden="true">'
            f'{_ETIKET}{_ISARETLER[renk]}</svg>')


# Logo: etiket + üstünde taze bir yaprak
LOGO_SVG = f"""<svg width="46" height="46" viewBox="0 0 48 48" aria-hidden="true">
  <rect width="48" height="48" rx="12" fill="{PALET['orman']}" stroke="{PALET['filiz']}" stroke-opacity=".55" stroke-width="2"/>
  <path d="M9 26 L15 18 H36 a2 2 0 0 1 2 2 V33 a2 2 0 0 1 -2 2 H15 Z"
        fill="{PALET['krem']}"/>
  <circle cx="16" cy="26.5" r="1.9" fill="{PALET['orman']}"/>
  <path d="M22 31 C22 23 27 18.5 35 18 C35 26 30 31 22 31 Z" fill="{PALET['filiz']}"/>
  <path d="M22.5 30.5 C26 27 29 24 33 20" stroke="{PALET['orman']}" stroke-width="1.4"
        fill="none" stroke-linecap="round"/>
</svg>"""


# --- Sonuç kartları ---
# Her renk: (başlık, kart zemini, kenar/ikon rengi). Başlıklar kural katmanının mesajını özetler.
SONUC_GORUNUMU = {
    "YESIL":   ("Sözlükte eşleşme bulunamadı", "#E7F0DC", "#3E6B35"),
    "SARI":    ("Dikkat",                      "#FBF0D9", "#9A6215"),
    "KIRMIZI": ("Profilinle çelişiyor",        "#F8E1DC", "#A3302A"),
    "GRI":     ("Karar verilemedi",            "#ECEDF0", "#4F5868"),
}


def sonuc_karti(renk: str, mesaj: str) -> str:
    """Sonucu ürüne özgü bir kart olarak döndürür (HTML).

    html.escape: mesajda "<" gibi karakterler olsa bile sayfaya kod olarak karışmasın
    (etiket metninden gelen yazılar güvenilmez veri sayılır).
    """
    baslik, zemin, vurgu = SONUC_GORUNUMU[renk]
    return f"""
<div class="vc-sonuc" style="background:{zemin}; border-left:6px solid {vurgu};">
  <div class="vc-sonuc-ikon" style="color:{vurgu};">{durum_ikonu(renk, 34)}</div>
  <div>
    <div class="vc-sonuc-baslik" style="color:{vurgu};">{html.escape(baslik)}</div>
    <div class="vc-sonuc-mesaj">{html.escape(mesaj)}</div>
  </div>
</div>"""


def baslik_html() -> str:
    """Sayfanın üstündeki marka şeridi: logo, ad, slogan."""
    return f"""
<div class="vc-baslik">
  {LOGO_SVG}
  <div>
    <div class="vc-ad">VitaCheck</div>
    <div class="vc-slogan">Etiketi oku, sağlığını koru.</div>
  </div>
</div>"""


def adim_html(numara: int, metin: str) -> str:
    """Numaralı adım başlığı: buğday renginde daire + lacivert başlık."""
    return (f'<div class="vc-adim"><span class="vc-adim-no">{numara}</span>'
            f'<span>{html.escape(metin)}</span></div>')


# --- Sayfa stili (CSS) ---
# Tema renkleri .streamlit/config.toml dosyasında; burada sadece kendi bileşenlerimizin
# görünümü ve Streamlit'in varsayılan "şablon" parçalarının (menü, alt bilgi) gizlenmesi var.
CSS = f"""
<style>
  /* Streamlit'in varsayılan menüsünü, Deploy düğmesini ve alt bilgisini gizle */
  #MainMenu, footer, [data-testid="stToolbar"] {{ display: none !important; }}
  [data-testid="stHeader"] {{ background: transparent; }}
  .block-container {{ padding-top: 2rem; max-width: 760px; }}

  .vc-baslik {{
    display: flex; align-items: center; gap: 14px;
    padding: 16px 20px; border-radius: 16px; margin-bottom: 8px;
    background: {PALET['orman']};
    background-image: radial-gradient(circle at 85% 20%, rgba(143,209,79,.22), transparent 55%);
  }}
  .vc-ad {{ color: {PALET['krem']}; font-size: 1.7rem; font-weight: 800; letter-spacing: .3px; line-height: 1.1; }}
  .vc-slogan {{ color: {PALET['filiz']}; font-size: .95rem; font-weight: 600; }}

  .vc-adim {{
    display: flex; align-items: center; gap: 10px;
    margin: 1.6rem 0 .4rem; font-size: 1.25rem; font-weight: 750; color: {PALET['lacivert']};
  }}
  .vc-adim-no {{
    display: inline-flex; align-items: center; justify-content: center;
    width: 30px; height: 30px; border-radius: 50%;
    background: {PALET['bugday']}; color: white; font-size: 1rem; font-weight: 800;
  }}

  .vc-sonuc {{
    display: flex; gap: 14px; align-items: flex-start;
    padding: 16px 18px; border-radius: 14px; margin: 12px 0 10px;
  }}
  .vc-sonuc-ikon {{ flex: 0 0 auto; margin-top: 2px; }}
  .vc-sonuc-baslik {{ font-size: 1.15rem; font-weight: 800; margin-bottom: 2px; }}
  .vc-sonuc-mesaj {{ color: {PALET['lacivert']}; line-height: 1.45; }}

  /* Düğmeler: yuvarlak köşe; ana düğme kalın yazı */
  [data-testid^="stBaseButton"] {{ border-radius: 12px; }}
  [data-testid="stBaseButton-primary"] {{ font-weight: 700; padding: .65rem 1rem; }}
  /* Tıkladıktan sonra düğme siyaha dönmesin; marka yeşilinde kalsın */
  [data-testid="stBaseButton-primary"]:focus:not(:hover) {{
    background: {PALET['orman']}; border-color: {PALET['orman']}; color: white;
  }}
  [data-testid="stExpander"] details {{ border-radius: 12px; background: white; }}
</style>
"""
