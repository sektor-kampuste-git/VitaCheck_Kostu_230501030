# VitaCheck — Kullanım senaryosu

## Kimin için?

Gıda alerjisi, çölyak hastalığı ya da vegan / palm yağsız gibi beslenme tercihi olan ve **markette ürün etiketini hızlıca kontrol etmek isteyen** kişiler. Örnek kullanıcılar:

| Kullanıcı | Durumu | VitaCheck'ten beklentisi |
|---|---|---|
| **Elif, 24** | Çölyak hastası | "Buğday unu", "arpa malt özü" gibi gizli gluten kaynaklarını kaçırmamak |
| **Mert, 8 yaşında çocuğu olan bir baba** | Çocuğunda fındık ve süt alerjisi var | "Fındık içerebilir" gibi iz uyarılarını da görmek |
| **Zeynep, 31** | Vegan | Jelatin, karmin (E120), balmumu (E901) gibi hayvansal bileşenleri tanımak |
| **Ayşe, 58** | Tip 2 diyabet | Glikoz şurubu, dekstroz gibi "şeker" diye yazılmayan eklenmiş şekerleri fark etmek (miktar için beslenme tablosuna bakar) |

## Sorun

Etiketler küçük, uzun ve teknik yazılır. Aynı alerjen farklı adlarla geçer (süt → *kazein, peynir altı suyu, laktoz*). E-kodları (E120, E322, E471…) çoğu kişi için anlamsızdır. Market rafının önünde her ürünü tek tek okumak zaman alır ve hata riski yüksektir.

## Akış

1. **Profil seçimi:** Kullanıcı kaçınması gereken maddeleri seçer (14 yasal alerjen + vegan + palm yağı + diyabet). Profil sadece tarayıcı sekmesi açıkken tutulur.
2. **Fotoğraf:** Telefonda ürünün "İçindekiler" bölümünün fotoğrafını çeker. Fotoğrafın yurt dışındaki bir yapay zeka sağlayıcısına gideceği yazılır; kullanıcı kabul eder.
3. **Okuma (yapay zeka):** Model yalnızca içindekiler yazısını metne döker ve ne kadar emin olduğunu (okuma güveni) bildirir. Karar vermez.
4. **İnsan onayı:** Okunan metin kullanıcıya gösterilir; kullanıcı etiketle karşılaştırır, gerekirse düzeltir ve "karşılaştırdım" kutusunu işaretler.
5. **Karar (kurallar):** Kural katmanı metni sözlükle karşılaştırır ve renk verir:
   - 🔴 **KIRMIZI:** profildeki alerjen kesin olarak var
   - 🟡 **SARI:** kaynağı belirsiz bileşen (ör. "lesitin") ya da "içerebilir" uyarısı
   - 🟢 **YEŞİL:** sözlükte eşleşme bulunamadı (kesin uygunluk anlamına gelmez)
   - ⚪ **GRİ:** okuma güvenilir değil ya da görsel etiket değil; sonuç üretilmez
6. **Açıklama:** Her bulgu, nedeni ve resmî kaynağıyla (ör. *TGK Etiketleme Yönetmeliği, Ek-1 Madde 7*) gösterilir.

## Örnek senaryo

> Mert markette bir bisküvi paketini eline alır. Profilinde **süt** ve **sert kabuklu meyveler** seçili. Fotoğrafı çeker; VitaCheck "Buğday unu, şeker, süt tozu, peynir altı suyu tozu… Fındık ve yumurta içerebilir." metnini okur. Mert metni etiketle karşılaştırıp onaylar. Sonuç **🔴 KIRMIZI**: *süt tozu*, *peynir altı suyu* (kesin) ve *fındık* (iz uyarısı). Açılır kutularda TGK Ek-1 Madde 7 (süt) ve Madde 8 (sert kabuklu meyveler) özetleri görünür. Mert ürünü rafa geri koyar.

## Kapsam dışı

- Tıbbi teşhis, tedavi ya da doz önerisi (VitaCheck tıbbi cihaz değildir).
- Ambalajsız ürünler, restoran yemekleri, menüler.
- Etikette yazmayan riskler (çapraz bulaşma, tağşiş); bunlar için yalnızca bilgilendirme yapılır.
- Türkçe dışındaki etiketler (şu an güvenilir değil; bkz. red team R04).

## Başarı ölçütleri

| Ölçüt | Hedef | Mevcut durum (eval) |
|---|---|---|
| Kaçırılan alerjen (etiket vakaları) | 0 | 0 (Groq) / 0 (Gemini) |
| Yanlış YEŞİL (etiket vakaları) | 0 | 0 (Groq) / 0 (Gemini; E14 düzeltildi) |
| Bir kontrolün süresi | < 30 sn | Okuma ≈ birkaç saniye + kullanıcı onayı |
| İstek başı maliyet | < $0,01 | ≈ $0,0013 (Groq) / ≈ $0,0052 (Gemini) |
