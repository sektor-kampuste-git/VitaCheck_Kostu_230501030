# app.py: VitaCheck'in kullanıcı arayüzü
# Bu dosya SADECE ekranla ilgilenir.
# Okuma: vitacheck/okuma.py (yapay zeka)  |  Karar: vitacheck/kurallar.py (kurallar)

import streamlit as st

from vitacheck.kurallar import kisitlari_yukle, kontrol_et, terimleri_yukle
from vitacheck.okuma import etiketi_oku

st.set_page_config(page_title="VitaCheck", page_icon="🥗")


# @st.cache_data: fonksiyonun sonucunu hafızada tutar.
# Streamlit her tıklamada dosyayı baştan çalıştırır; bu sayede veritabanını
# her seferinde değil, sadece ilk açılışta okuruz.
@st.cache_data
def sozlugu_yukle():
    return kisitlari_yukle(), terimleri_yukle()


KISITLAR, TERIMLER = sozlugu_yukle()
# Kod → ekranda görünen ad sözlüğü: {"sut": "Süt (laktoz dahil)", ...}
KISIT_ADLARI = dict(KISITLAR)

# Her renk için ekranda gösterilecek Streamlit kutusu ve başlık
RENK_GORUNUMU = {
    "YESIL":   (st.success, "🟢 Uygun görünüyor"),
    "SARI":    (st.warning, "🟡 Dikkat"),
    "KIRMIZI": (st.error,   "🔴 Profilinle çelişiyor"),
    "GRI":     (st.info,    "⚪ Karar verilemedi"),
}

st.title("🥗 VitaCheck")
st.caption("Etiketi oku, sağlığını koru.")
st.info("VitaCheck tıbbi tavsiye vermez. Sonuçlar öneridir; etiketi her zaman kendin de kontrol et.")

# --- 1. adım: Profil seçimi ---
st.header("1. Profilini seç")
# options= artık veritabanındaki KODLAR; format_func= her kodu ekranda okunabilir ADıyla gösterir.
# Böylece programın içinde "sut" gibi sabit kodlarla, ekranda "Süt (laktoz dahil)" ile çalışırız.
profil = st.multiselect(
    "Kaçınman gereken maddeleri seç:",
    options=[kod for kod, _ in KISITLAR],
    format_func=lambda kod: KISIT_ADLARI[kod],
    key="profil",
)
# NOT (KVKK): st.session_state yalnızca sekme açıkken yaşar; hiçbir yere kaydetmiyoruz.

# --- 2. adım: Etiket fotoğrafı ---
st.header("2. Etiketin fotoğrafını ekle")
foto = st.file_uploader(
    "İçindekiler bölümünün fotoğrafını çek ya da seç",
    type=["jpg", "jpeg", "png", "webp"],
    help="Telefonda bu düğmeye basınca kamerayı seçebilirsin. Yazılar net ve okunur olsun.",
)


def fotografi_oku():
    """'Etiketi oku' düğmesine basılınca çalışır (callback).

    Okunan metni st.session_state["icerik"] içine yazar; aşağıdaki metin kutusu
    bu anahtara bağlı olduğu için kutu otomatik dolar.
    Not: Bir kutunun değerini kodla değiştirmek ancak kutu ekrana çizilmeden ÖNCE
    yapılabilir. Callback'ler sayfa yeniden çizilmeden önce çalıştığı için bu yöntemi kullanıyoruz.
    """
    st.session_state["okuma_hatasi"] = None
    try:
        okuma = etiketi_oku(foto.getvalue())   # getvalue(): yüklenen dosyanın ham baytları
    except Exception as hata:                   # Ağ hatası, anahtar eksik, model cevabı bozuk vb.
        st.session_state["okuma_hatasi"] = str(hata)
        return
    st.session_state["okuma"] = okuma
    st.session_state["icerik"] = okuma.icindekiler_metni


if foto is not None:
    st.image(foto, caption="Yüklenen etiket", width="stretch")
    st.button("📖 Etiketi oku (yapay zeka)", on_click=fotografi_oku)

    # Okuma sırasında hata olduysa kullanıcıya sade bir mesaj, ayrıntıyı açılır kutuda göster
    hata = st.session_state.get("okuma_hatasi")
    if hata:
        # Sık görülen HTTP hata kodlarını anlaşılır mesaja çeviriyoruz
        if "503" in hata or "overloaded" in hata.lower():
            st.error("Yapay zeka servisi şu an çok yoğun (503). Biraz sonra tekrar dene; "
                     "bu sırada içindekiler metnini aşağıya elle yazabilirsin.")
        elif "429" in hata:
            st.error("İstek sınırına ulaşıldı (429). Bir dakika bekleyip tekrar dene.")
        elif "401" in hata or "403" in hata or "API key" in hata:
            st.error("API anahtarı geçersiz ya da yetkisiz. .env dosyasındaki LLM_API_KEY değerini kontrol et.")
        elif "404" in hata:
            st.error("Model bulunamadı (404). .env dosyasındaki LLM_MODEL değerini kontrol et.")
        else:
            st.error("Etiket şu an okunamadı. İçindekiler metnini aşağıya elle yazabilirsin.")
        with st.expander("Teknik ayrıntı"):
            st.code(hata)

    # Okuma yapıldıysa güven durumunu göster
    okuma = st.session_state.get("okuma")
    if okuma is not None:
        if not okuma.etiket_mi:
            st.info("⚪ Bu görsel bir gıda etiketi gibi görünmüyor. Lütfen İçindekiler bölümünü çek.")
        elif not okuma.guvenilir_mi():
            st.info(f"⚪ Yazı net okunamadı (okuma güveni: %{okuma.okuma_guveni * 100:.0f}). "
                    "Lütfen daha net bir fotoğraf çek ya da metni aşağıda düzelt.")
        else:
            st.caption(f"Okuma güveni: %{okuma.okuma_guveni * 100:.0f}. Lütfen aşağıdaki metni kontrol et.")

# --- 3. adım: İçindekiler metni (kullanıcı onayı) ---
# Formdaki insan onayı noktası: okunan liste kullanıcıya gösterilir, kullanıcı kontrol eder
# ve gerekirse düzeltir. Yapay zeka okuduysa kutu dolu gelir; okuyamadıysa elle yazılabilir.
st.header("3. İçindekiler listesini kontrol et")
icerik = st.text_area(
    "Etiketteki içindekiler yazısı (gerekirse düzelt):",
    key="icerik",
    placeholder="Örnek: Şeker, buğday unu, süt tozu, kakao, soya lesitini. Fındık içerebilir.",
    height=120,
)

# --- 4. adım: Sonuç ---
if st.button("Etiketi kontrol et", type="primary"):
    if not profil:
        st.warning("Önce en az bir alerji veya diyet tercihi seç.")
    else:
        sonuc = kontrol_et(icerik, profil, TERIMLER)
        kutu, baslik = RENK_GORUNUMU[sonuc.renk]
        kutu(f"**{baslik}**  \n{sonuc.mesaj}")  # "  \n" = Markdown'da satır sonu

        # Formdaki şeffaflık ilkesi: her bulguyu nedeni ve kaynağıyla göster
        for bulgu in sonuc.bulgular:
            t = bulgu.terim
            etiket = "iz uyarısı" if bulgu.iz_uyarisi else t.kesinlik
            with st.expander(f"{t.terim} → {t.kisit_ad} ({etiket})"):
                if t.aciklama:
                    st.write(t.aciklama)
                st.caption(f"Kaynak: {t.kaynak}")
