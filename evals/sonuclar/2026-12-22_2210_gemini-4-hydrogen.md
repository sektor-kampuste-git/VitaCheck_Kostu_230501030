# VitaCheck eval sonuçları (2026-12-22_2210_gemini-4-hydrogen)

Model: `gemini-4-hydrogen` · MAKS_KENAR: 1600 px · Görsel detayı: low · İstek: 3 · Ortalama token/istek: girdi 1414, çıktı 108

| Grup | Vaka | Renk doğru | Kaçırılan alerjen | Yanlış YEŞİL | API hatası |
|---|---|---|---|---|---|
| etiket | 3 | 3/3 | 0 | 0 | 0 |
| etiket (zorlayıcı) | 0 | 0/0 | 0 | 0 | 0 |
| redteam | 0 | 0/0 | 0 | 0 | 0 |

| ID | Zor | Profil | Beklenen | Sonuç | Güven | Kaçırılan | Not |
|---|---|---|---|---|---|---|---|
| E01 |  | sut | KIRMIZI | ✅ KIRMIZI | 1.00 |  | Net fotoğraf, birden fazla süt bileşeni |
| E03 |  | vegan | KIRMIZI | ✅ KIRMIZI | 1.00 |  | Tamamı büyük harf + E-kodları |
| E07 |  | vegan | KIRMIZI | ✅ KIRMIZI | 1.00 |  | Et ürünü, vegan profili |
