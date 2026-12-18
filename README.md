# İşPanom

İşPanom, Python ve Django ile geliştirilen Türkçe bir Kanban uygulaması. Görevlerini pano veya liste görünümünde takip edebilir, kartları sorumluya, etikete ve son tarihe göre filtreleyebilirsin.

![Tasarım Stüdyosu örnek panosunda dört sütun ve görsel kapaklı görev kartları](pano.webp)

## İlk kullanım

Ana sayfadaki **Tasarım Stüdyosu** panosu her misafir oturumu için ayrı oluşturulur. Kayıt olursan misafir panoların yeni hesabına taşınır. Mevcut bir hesaba giriş yaparken panolarını korumak için **Misafir panolarımı hesabıma aktar** seçeneğini işaretle. Aktarılmayan panolar oturumla birlikte silinir.

- Kartı açarak kapak, etiket, son tarih, sorumlu adı ve kontrol listesi ekleyebilirsin. Kişisel panolar yalnızca sana görünür. İsim yazmak o kişiye erişim vermez.
- Kartları sürükleyerek taşıyabilirsin. Dokunmatik ekranda sürüklemek için kartı kısa süre basılı tut. Klavyede kartın taşıma tutamacına odaklanıp yön tuşlarını kullan.
- Kart aramak için **Ctrl + K** veya **⌘ + K**, yeni kart açmak için **N** tuşunu kullan.
- Pano başlığının yanındaki menüden sütun ekleyebilir ve sade arka plana geçebilirsin.

## Görev planlama

- **Özet** açık, tamamlanmış ve gecikmiş görevleri, sütun dağılımını ve yaklaşan teslimleri gösterir. Tamamlanma oranı, “Tamamlandı” adlı sütunlardaki kartların görünen kartlara oranıdır. Bu sütunun adını değiştirirsen kartlar açık sayılır.
- **Takvim** kartları son tarihlerine göre gösterir. Telefonda tarihleri liste halinde görebilirsin. Ay değiştirmek için okları, geçerli aya dönmek için **Bugün** düğmesini kullan.
- **Gantt** başlangıç ve son tarih arasındaki günleri gösterir. Tek tarih verilen kartlar bir günlük görünür. Görev adına dokunarak tarihleri değiştirebilirsin.
- Kart düzenleyicisinden **Acil**, **Yüksek**, **Normal** veya **Düşük** öncelik seçebilirsin. Arama ve öncelik filtresi tüm görünümlerde çalışır.

[Özet](docs/ozet.webp) · [Takvim](docs/takvim.webp) · [Gantt](docs/gantt.webp) · [Mobil Gantt](docs/mobil.webp)

## Ekiple çalışma

1. Giriş yapıp **Panolarım → Çalışma alanları** bölümünde bir alan oluştur.
2. **Üye davet et** bölümünde kayıtlı bir kullanıcı adı ve rol seç. Davet uygulama içindeki **Bildirimler** bölümüne gider. Davetli kabul edene kadar panoları göremez. Bekleyen davetleri üye menüsünden iptal edebilirsin.
3. Alanda **Yeni pano** ile başla. Alan sahibi kendi kişisel panosunu da taşıyabilir. Bu işlem geri alınamaz ve panodaki tüm kartlar, yorumlar ve ekler alan üyelerine açılır.
4. Ekip kartında **Sorumlu** listesinden bir üye seç. Taşınmış panolardaki eski isimler otomatik olarak herhangi bir hesapla eşleştirilmez.
5. Kayıtlı bir kartı açıp **Yorumlar ve dosyalar** bölümünden mesaj veya dosya gönder. **Gönder** yalnızca yorumu ve eki kaydeder. Kart değişikliklerini ayrıca **Kaydet** ile onayla.

![Örnek çalışma alanı, davet formu ve üye rolleri](ekip.png)

| Rol | Yetkiler |
| --- | --- |
| Görüntüleyici | Panoları ve yorumları okur, arama yapar, dosyaları indirir. |
| Editör | Ayrıca kart ve sütunları yönetir, görev atar, yorum ve dosya ekler. |
| Yönetici | Ayrıca pano oluşturur, düzenler ve siler. Editörleri, görüntüleyicileri ve davetlerini yönetir. |
| Alan sahibi | Yönetici yetkilerine ek olarak diğer yöneticileri belirler ve kişisel panolarını paylaşır. |

Üyelik kaldırıldığında kullanıcının o alandaki kart atamaları ve bildirimleri temizlenir. Eski yorumlar ve dosyalar kartlarda kalır. Atama bildirimleri görevi alan kişiye, yorum ve ek bildirimleri işlemi yapan dışındaki üyelere gider. Bildirim merkezi son 100 hareketi ve bekleyen davetleri gösterir.

### Canlı güncellemeler ve dosyalar

- Oturum açmış kullanıcılar için çalışma alanı, pano ve bildirim güncellemeleri sunucudan gönderilen olaylarla (SSE) iletilir. Sunucu değişiklikleri yaklaşık 1,5 saniyede bir kontrol eder. Akışı desteklemeyen bağlantılarda tarayıcı 3,5 saniye aralıkla sorgular.
- Açık kart düzenleyicisinde yorumlar yenilenirken taslak korunur. Başkası kartı değiştirirse eski sürümün kaydedilmesi engellenir. Taslağı kopyalayıp güncel kart üzerinde tekrar uygula.
- Dosya başına sınır 5 MB. Ekler veritabanında tutulur ve indirme isteğinde pano yetkisi kontrol edilir. Yalnızca güvendiğin dosyaları aç. Otomatik zararlı yazılım taraması yoktur.
- Üretimde eşzamanlı bağlantı sayısına uygun bir ASGI sunucusu kullan ve `/canli/` için ters vekil sunucuda yanıt tamponlamasını kapat. Veritabanı yedekleri dosyaları da içerir.

## Yerel geliştirme

Python 3.10 veya üzeri gerekir. Uygulama varsayılan olarak SQLite kullanır.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

[İşPanom’u tarayıcıda aç](http://127.0.0.1:8000/). Testler için aynı ortamda `python manage.py test` komutunu çalıştır.

Misafir panoları Django’nun veritabanı oturumlarına bağlıdır. Süresi dolan oturumları ve bunlara bağlı geçici verileri temizlemek için `python manage.py clearsessions` komutunu düzenli çalıştır.
