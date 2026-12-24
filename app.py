# app.py: VitaCheck'in kullanıcı arayüzü
# Bu dosya SADECE ekranla ilgilenir.
# Okuma: vitacheck/okuma.py (yapay zeka)  |  Karar: vitacheck/kurallar.py (kurallar)

from pathlib import Path

import pandas as pd   # streamlit ile birlikte kurulur; iz tablosu için
import streamlit as st

from vitacheck import arayuz, rag
from vitacheck.iz import Iz, okuma_bilgisi
from vitacheck.kurallar import Sonuc, kisitlari_yukle, kontrol_et, terimleri_yukle
from vitacheck.okuma import etiketi_oku, hata_mesaji, saglayici_adi

# Sekme ikonu: logodan üretilmiş PNG (emoji yerine ürüne özgü ikon)
st.set_page_config(page_title="VitaCheck", page_icon=str(Path(__file__).parent / "assets" / "favicon.png"))
st.markdown(arayuz.CSS, unsafe_allow_html=True)   # Görsel kimlik: vitacheck/arayuz.py


# @st.cache_data: fonksiyonun sonucunu hafızada tutar.
# Streamlit her tıklamada dosyayı baştan çalıştırır; bu sayede veritabanını
# her seferinde değil, sadece ilk açılışta okuruz.
@st.cache_data
def sozlugu_yukle():
    return kisitlari_yukle(), terimleri_yukle()


KISITLAR, TERIMLER = sozlugu_yukle()
# Kod → ekranda görünen ad sözlüğü: {"sut": "Süt (laktoz dahil)", ...}
KISIT_ADLARI = dict(KISITLAR)


# @st.cache_resource: veritabanı bağlantısı gibi "kaynakları" bir kez açıp saklar.
# RAG indeksi yoksa (ör. Streamlit Cloud'da ilk açılış; data/qdrant GitHub'a gitmiyor)
# derlemden BİR KEZ kurulur (36 parça, tek gömme isteği). Kurulamazsa (anahtar yok, kota dolu)
# None döner; uygulama RAG açıklamaları olmadan çalışmaya devam eder, renk etkilenmez.
@st.cache_resource
def rag_istemcisi():
    try:
        istemci = rag.qdrant_ac()
        if not istemci.collection_exists(rag.KOLEKSIYON):
            rag.indeksi_olustur(istemci, rag.parcalari_oku())
        return istemci
    except Exception:
        return None

# Sonuç kartlarının renk/ikon/başlıkları artık vitacheck/arayuz.py içinde (SONUC_GORUNUMU).
# unsafe_allow_html=True: kendi yazdığımız HTML'i göstermek için; içine giren metinler arayuz.py'de kaçışlanıyor.
st.markdown(arayuz.baslik_html(), unsafe_allow_html=True)
st.info("VitaCheck tıbbi tavsiye vermez. Sonuçlar öneridir; etiketi her zaman kendin de kontrol et.",
        icon=":material/health_and_safety:")

# --- 1. adım: Profil seçimi ---
st.markdown(arayuz.adim_html(1, "Profilini seç"), unsafe_allow_html=True)
# options= artık veritabanındaki KODLAR; format_func= her kodu ekranda okunabilir ADıyla gösterir.
# Böylece programın içinde "sut" gibi sabit kodlarla, ekranda "Süt (laktoz dahil)" ile çalışırız.
profil = st.multiselect(
    "Kaçınman gereken maddeleri seç:",
    options=[kod for kod, _ in KISITLAR],
    format_func=lambda kod: KISIT_ADLARI[kod],
    key="profil",
    placeholder="Alerji ya da diyet tercihi seç",
)
# NOT (KVKK): st.session_state yalnızca sekme açıkken yaşar; hiçbir yere kaydetmiyoruz.

# --- 2. adım: Etiket fotoğrafı ---
st.markdown(arayuz.adim_html(2, "Etiketin fotoğrafını ekle"), unsafe_allow_html=True)


def onceki_okumayi_temizle():
    """Yeni fotoğraf seçilince / kaldırılınca / okuma başlarken çalışır.

    Önceki ürünün okumasını, metnini, hatasını ve onayını siler.
    Böylece kutuda başka bir ürünün yazısı kalmaz.
    """
    st.session_state["okuma"] = None          # önceki yapay zeka okuması
    st.session_state["icerik"] = ""           # metin kutusu (key="icerik")
    st.session_state["okuma_hatasi"] = None   # önceki hata mesajı
    st.session_state["onay"] = False          # onay kutusu (key="onay") yeniden işaretlenmeli
    st.session_state["okuma_adimlari"] = []   # önceki okumanın iz adımları (vitacheck/iz.py)

foto = st.file_uploader(
    "İçindekiler bölümünün fotoğrafını çek ya da seç",
    type=["jpg", "jpeg", "png", "webp"],
    help="Telefonda bu düğmeye basınca kamerayı seçebilirsin. Yazılar net ve okunur olsun.",
    on_change=onceki_okumayi_temizle,   # Yeni fotoğraf seçilince ya da ✕ ile kaldırılınca çalışır
)

# KVKK (md. 9 yurt dışına aktarım, md. 10 aydınlatma) + EU AI Act md. 50 (şeffaflık):
# Kullanıcıya fotoğrafın nereye gittiği, neyin GİTMEDİĞİ ve yapay zeka kullanıldığı söylenir;
# kabul etmeden okuma düğmesi çalışmaz.
st.caption(
    f":material/public: Fotoğraf, yazısının okunması için **yurt dışındaki** bir yapay zeka sağlayıcısına "
    f"(**{saglayici_adi()}**) gönderilir. Fotoğraf VitaCheck'te saklanmaz; **alerji profilin gönderilmez**. "
    "Fotoğrafta yüz, isim ya da adres gibi kişisel bilgi olmasın."
)
aktarim_onayi = st.checkbox(
    "Fotoğrafın okunmak üzere yurt dışındaki yapay zeka sağlayıcısına gönderileceğini anladım ve kabul ediyorum.",
    key="aktarim_onayi",
)



def fotografi_oku():
    """'Etiketi oku' düğmesine basılınca çalışır (callback).

    Okunan metni st.session_state["icerik"] içine yazar; aşağıdaki metin kutusu
    bu anahtara bağlı olduğu için kutu otomatik dolar.
    Not: Bir kutunun değerini kodla değiştirmek ancak kutu ekrana çizilmeden ÖNCE
    yapılabilir. Callback'ler sayfa yeniden çizilmeden önce çalıştığı için bu yöntemi kullanıyoruz.
    """
    onceki_okumayi_temizle()   # Okuma başlamadan eskisini sil; hata çıkarsa kutu boş kalsın
    # İZ: okuma adımının süresi, modeli, token'ları ve güveni kaydedilir (fotoğraf ve metin kaydedilmez).
    iz = Iz("etiket_okuma", saglayici=saglayici_adi())
    try:
        with iz.adim("okuma") as adim:
            okuma = etiketi_oku(foto.getvalue())   # getvalue(): yüklenen dosyanın ham baytları
            adim.update(okuma_bilgisi(okuma))
    except Exception as hata:                   # Ağ hatası, anahtar eksik, model cevabı bozuk vb.
        st.session_state["okuma_hatasi"] = hata   # Hata NESNESİNİ saklıyoruz; türüne göre mesaj seçilecek
        iz.kaydet()                               # Hatalı okuma da izlenir (hata türüyle)
        st.session_state["son_iz"] = iz.sozluk()
        return
    st.session_state["okuma"] = okuma
    # Okuma adımı saklanır; "Etiketi kontrol et"e basılınca karar ve RAG adımlarıyla aynı ize eklenir.
    st.session_state["okuma_adimlari"] = iz.adimlar
    # Metni kutuya SADECE güvenilir okumada yaz; bulanık okumanın metni kullanıcıyı yanıltabilir.
    if okuma.etiket_mi and okuma.guvenilir_mi():
        st.session_state["icerik"] = okuma.icindekiler_metni


if foto is not None:
    st.image(foto, caption="Yüklenen etiket", width="stretch")
    # disabled=: kullanıcı aktarımı kabul etmeden düğme tıklanamaz
    st.button("Etiketi oku (yapay zeka)", on_click=fotografi_oku, icon=":material/document_scanner:",
              disabled=not aktarim_onayi)
    if not aktarim_onayi:
        st.caption("Okuma için yukarıdaki aktarım onayını işaretle ya da içindekiler metnini aşağıya elle yaz.")

    # Okuma sırasında hata olduysa kullanıcıya sade bir mesaj, ayrıntıyı açılır kutuda göster.
    # hata_mesaji(): hatanın TÜRÜNE (openai.RateLimitError vb.) göre Türkçe mesaj seçer (okuma.py).
    hata = st.session_state.get("okuma_hatasi")
    if hata:
        st.error(hata_mesaji(hata))
        with st.expander("Teknik ayrıntı"):
            st.code(f"{type(hata).__name__}: {hata}")

    # Okuma yapıldıysa güven durumunu göster
    okuma = st.session_state.get("okuma")
    if okuma is not None:
        if not okuma.etiket_mi:
            st.info("Bu görsel bir gıda etiketi gibi görünmüyor. Lütfen İçindekiler bölümünü çek.",
                    icon=":material/image_not_supported:")
        elif not okuma.guvenilir_mi():
            st.info(f"Yazı net okunamadı (okuma güveni: %{okuma.okuma_guveni * 100:.0f}). "
                    "Bu okumayla sonuç üretilmez. Daha net bir fotoğraf yükle "
                    "ya da fotoğrafı kaldırıp (✕) metni elle yaz.", icon=":material/blur_on:")
        else:
            st.caption(f"Okuma güveni: %{okuma.okuma_guveni * 100:.0f}. Lütfen aşağıdaki metni kontrol et.")
        # Ölçümler ekranda: süre, token ve tahmini maliyet (iz kaydındaki okuma adımından)
        adimlar = st.session_state.get("okuma_adimlari") or []
        if adimlar:
            a = adimlar[0]
            maliyet = f" · ≈ ${a['maliyet_usd']:.4f}" if a.get("maliyet_usd") is not None else ""
            st.caption(f":material/speed: Okuma {a['sure_ms'] / 1000:.1f} sn · "
                       f"{a.get('toplam_token') or a.get('girdi_token', 0) + a.get('cikti_token', 0)} token{maliyet}")

# --- 3. adım: İçindekiler metni (kullanıcı onayı) ---
# Formdaki insan onayı noktası: okunan liste kullanıcıya gösterilir, kullanıcı kontrol eder
# ve gerekirse düzeltir. Yapay zeka okuduysa kutu dolu gelir; okuyamadıysa elle yazılabilir.
st.markdown(arayuz.adim_html(3, "İçindekiler listesini kontrol et"), unsafe_allow_html=True)
icerik = st.text_area(
    "Etiketteki içindekiler yazısı (gerekirse düzelt):",
    key="icerik",
    placeholder="Örnek: Şeker, buğday unu, süt tozu, kakao, soya lesitini. Fındık içerebilir.",
    height=120,
    max_chars=3000,   # Çok uzun girdiye sınır (gerçek içindekiler listeleri birkaç yüz karakterdir)
)

# İnsan onayı: kullanıcı okunan metni etiketle karşılaştırdığını onaylamadan sonuç verilmez.
onay = st.checkbox("Okunan metni etiketle karşılaştırdım", key="onay")
# --- 4. adım: Sonuç ---
if st.button("Etiketi kontrol et", type="primary", icon=":material/fact_check:", width="stretch"):
    if not profil:
        st.warning("Önce en az bir alerji veya diyet tercihi seç.")
    elif not onay:
        st.warning("Önce metni etiketle karşılaştırıp onay kutusunu işaretle.")
    else:
        okuma = st.session_state.get("okuma")
        # İZ: bu kontrolün izi. Yapay zeka okuması yapıldıysa okuma adımı başa eklenir.
        iz = Iz("etiket_kontrolu", saglayici=saglayici_adi(),
                kaynak="yapay_zeka" if okuma is not None else "elle")
        iz.adimlar.extend(st.session_state.get("okuma_adimlari") or [])
        # Yapay zeka okuması var AMA etiket değil ya da güven eşiğin altındaysa → GRİ, sonuç üretme.
        # (Okuma yoksa kullanıcı metni elle yazmıştır; o zaman normal kontrol yapılır.)
        # kisit_sayisi: profilde KAÇ madde seçildiği; hangileri olduğu ize yazılmaz (KVKK).
        with iz.adim("karar", kisit_sayisi=len(profil)) as adim:
            if okuma is not None and not (okuma.etiket_mi and okuma.guvenilir_mi()):
                sonuc = Sonuc("GRI", "Etiket güvenilir şekilde okunamadı; sonuç üretilmedi. "
                                     "Daha net bir fotoğraf yükle ya da fotoğrafı kaldırıp metni elle yaz.")
            else:
                # Yapay zeka okuması varsa E-kod listesini de karara kat; elle yazılmışsa liste yok.
                e_kodlari = okuma.e_kodlari if okuma is not None else None
                sonuc = kontrol_et(icerik, profil, TERIMLER, e_kodlari)
            adim.update(renk=sonuc.renk, bulgu_sayisi=len(sonuc.bulgular))
        st.markdown(arayuz.sonuc_karti(sonuc.renk, sonuc.mesaj), unsafe_allow_html=True)

        
        # RAG: renk YUKARIDA belirlendi ve ekrana yazıldı; RAG sadece açıklama/uyarı ekler.
        # Hata olursa (API, indeks yok vb.) sonuç yine gösterilir, sadece açıklamalar eksik kalır.
        aciklamalar, uyarilar = {}, []
        istemci = rag_istemcisi()
        if istemci is not None and sonuc.renk != "GRI":
            try:
                with iz.adim("rag") as adim:
                    aciklamalar = rag.bulgu_aciklamalari(istemci, sonuc)
                    uyarilar = rag.tagsis_uyarilari(istemci, icerik)
                    skorlar = [b.skor for liste in aciklamalar.values() for b in liste]
                    adim.update(sorgu_sayisi=len(aciklamalar) + 1,
                                bulunan_parca=len(skorlar) + len(uyarilar),
                                en_yuksek_skor=round(max(skorlar), 3) if skorlar else None)
            except Exception:
                st.caption("Mevzuat açıklamaları şu an yüklenemedi.")
        iz.kaydet()                                  # data/izler/izler.jsonl (yerel iz dosyası)
        st.session_state["son_iz"] = iz.sozluk()

        # Formdaki şeffaflık ilkesi: her bulguyu nedeni ve kaynağıyla göster
        for bulgu in sonuc.bulgular:
            t = bulgu.terim
            etiket = "iz uyarısı" if bulgu.iz_uyarisi else t.kesinlik
            # Açılır kutunun ikonu bulgunun türünü gösterir: kesin / belirsiz / iz uyarısı
            ikon = (":material/blur_on:" if bulgu.iz_uyarisi
                    else ":material/block:" if t.kesinlik == "kesin" else ":material/help:")
            with st.expander(f"{t.terim} → {t.kisit_ad} ({etiket})", icon=ikon):
                if t.aciklama:
                    st.write(t.aciklama)
                st.caption(f"Kaynak: {t.kaynak}")
                # RAG'in getirdiği mevzuat parçaları: belge adı + madde + özet + bağlantı
                for bulunan in aciklamalar.get(t.terim, []):
                    p = bulunan.parca
                    st.markdown(f":material/menu_book: **{p.belge}** — *{p.madde}*  \n{p.metin}")
                    st.caption(f"Kaynak: {p.kaynak}")

        # Taklit/tağşiş bilgisi: renkten bağımsız, sadece bilgilendirme
        for bulunan in uyarilar:
            p = bulunan.parca
            st.info(f"**{p.madde}** ({p.belge})  \n{p.metin}  \nKaynak: {p.kaynak}", icon=":material/policy:")


# --- Gizlilik ve yapay zeka bilgilendirmesi (KVKK md. 10 aydınlatma, EU AI Act md. 50) ---
st.divider()
# İzler görünür: son kontrolün adımları, süreleri, modeli ve token'ları (metin, fotoğraf ve profil yok).
son_iz = st.session_state.get("son_iz")
if son_iz:
    with st.expander("İz (trace): son işlemin adımları", icon=":material/timeline:"):
        st.caption(f"İz kimliği `{son_iz['iz_id']}` · toplam {son_iz['toplam_ms']} ms · "
                   "fotoğraf, içindekiler metni ve profil ize yazılmaz.")
        # Her adımın alanları farklı; o adımda olmayan alan boş görünsün ("None" yerine)
        sutunlar = list(dict.fromkeys(k for a in son_iz["adimlar"] for k in a))   # sırayı koruyarak birleşim
        satirlar = [{k: "" if a.get(k) is None else str(a[k]) for k in sutunlar} for a in son_iz["adimlar"]]
        st.dataframe(pd.DataFrame(satirlar, columns=sutunlar), hide_index=True)
        st.json(son_iz, expanded=False)
with st.expander("Gizlilik ve yapay zeka bilgilendirmesi", icon=":material/shield:"):
    st.markdown(
        f"""
- **Yapay zeka nerede kullanılıyor?** Etiket fotoğrafındaki yazıyı okumak için bir yapay zeka modeli
  (**{saglayici_adi()}**) kullanılır. **Uygun / uygun değil kararını yapay zeka vermez**; kararı, kaynağı
  belli bir sözlük ve test edilmiş kurallar verir.
- **Alerji profilin** sağlık verisidir (KVKK md. 6). Sadece bu tarayıcı sekmesi açıkken bellekte tutulur;
  hiçbir yere kaydedilmez ve yapay zeka sağlayıcısına gönderilmez. Sekmeyi kapatınca silinir.
- **Fotoğraf** yalnızca okuma için yurt dışındaki sağlayıcıya gönderilir, VitaCheck'te saklanmaz.
  Fotoğrafa kişisel bilgi girmemesine dikkat et.
- **Mevzuat açıklamaları** için etikette bulunan bileşen adı (ör. "süt tozu") gömme servisine gönderilir;
  profilin adı gönderilmez.
- VitaCheck tıbbi tavsiye vermez. Ciddi alerjin varsa etiketi her zaman kendin de kontrol et.
"""
    )
