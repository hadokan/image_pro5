# Maktech | Ürün ve koli fotoğraf kontrolü

DINOv2 Small, mağaza fotoğrafını 10 ürünün 120 referansıyla karşılaştırır. EasyOCR Türkçe ve İngilizce etiket metnini arar. Sonuçta seçilen ürün, en yakın iki farklı ürün, bağımsız benzerlik yüzdeleri, üç referansın dosya adı ve okunan metin yer alır.

## Google Colab

1. ZIP’i açıp proje içeriğini GitHub deponuza yükleyin. Dosya ve klasörlerin dizilimini koruyun. GitHub web arayüzünde referans klasörlerini parça parça veya Git ile yükleyebilirsiniz.
2. [Colab](https://colab.research.google.com/) üzerinden Maktech_Colab.ipynb dosyasını açın. İlk hücrede GITHUB_DEPOSU alanına herkese açık deponun kök adresini yazın. Özel depolar için depoyu paylaşmadan indirip ZIP olarak kullanabilirsiniz. Bu durumda GITHUB_DEPOSU boş kalır ve ikinci kod hücresi ZIP ister.
3. Tümünü çalıştırın. İlk kullanımda DINOv2 ve EasyOCR ağırlıkları indirilir. GPU isteğe bağlıdır. Üç denemeyi çalıştırmak için ilk hücrede ORNEKLERI_CALISTIR = True seçin.
4. Yeni kontrolde ilk hücrede URUN_ADI ve RESIM_LINKI alanlarını değiştirip ilk ve son kod hücresini çalıştırın. Boş bağlantı bilgisayardan dosya seçtirir. Adres girerseniz doğrudan erişilebilir görsel bağlantısı kullanın.

## Bilgisayarda Python

Python 3.12 ile test edildi. Proje dizininde aşağıdaki komutları çalıştırın.

```bash
python -m pip install -r requirements.txt
python uc_test.py
python urun_kontrol.py
```

Tekil deneme için urun_kontrol.py başındaki RESIM_LINKI ve URUN_ADI değerlerini düzenleyin. Yerel dosya yolu bu dosyanın klasörüne göredir. İsterseniz ürün adı yerine Maktech kodunu metin olarak yazabilirsiniz. Test komutu sonuclar.json dosyasını yeniler.

## Referanslar ve karar

- urunler.json ürün adını Maktech numarasına bağlar. 120090104 kullanıcı tarafından verilen koddur. 99 ile başlayan kodlar deneme içindir.
- Her ürünün referans/NUMARA klasörüne NUMARA_urun_on.jpg veya NUMARA_koli_arka.jpg düzeninde dosyalar koyun. İki türde de on, arka, sol, sag, ust, alt görünümleri gerekir. JPG, JPEG, PNG ve WebP kabul edilir. Arşivdeki görseller temsilidir. Ürün değişiminden sonra kodu yeniden başlatın. Referans içeriği değiştiğinde vektörler yeniden hesaplanır.
- Dört yönde döndürülen sorgu için her ürünün en yüksek kosinüs benzerliği alınır. Örnek eşikler 0,78 ve diğer en yakın ürüne karşı 0,06 farktır. EasyOCR tarafından tanınan farklı bir ürün adı görsel kararla çelişirse sonuç incelemeye düşer. Metin okunamazsa karar görsel puanlara bağlıdır. OCR ürün adı sözcüklerini arar. Gramajı, adedi ve stok miktarını doğrulamaz.
- Bu pilotta stok işlemi yapılmaz. Benzerliği doğruluk olasılığı olarak yorumlamayın. Gerçek ambalajlarla ve farklı mağazalardan bağımsız fotoğraflarla eşikleri ölçün.

## Deneme verisi

İlk iki test fotoğrafı, referans tasarımlarından üretilmiş farklı sahnelerdir. Üçüncü dosya kullanıcı tarafından sağlanan gerçek mağaza fotoğrafıdır. Herkese açık depoda test/03.webp de görünür. Colab oturumunda görüntüler Google’ın çalışma ortamında işlenir.
