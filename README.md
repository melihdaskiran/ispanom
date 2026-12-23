# İşPanom

İşPanom, Python ve Django ile geliştirilen Türkçe bir Kanban uygulaması. Görevlerini pano veya liste görünümünde takip edebilir, kartları sorumluya, etikete, önceliğe ve son tarihe göre filtreleyebilirsin.

**Projeyi devralacak yapay zekâlar** önce [devam promptunu ve güncel durumu](DEVAM.md), ardından [çalışma kurallarını](AGENTS.md) okuyun. Her değişiklikle birlikte `DEVAM.md` dosyasını güncelleyin.

![Tasarım Stüdyosu örnek panosunda dört sütun ve görsel kapaklı görev kartları](pano.webp)

## İlk kullanım

Ana sayfada **Örnek panoyu aç** düğmesine basarak misafir oturumuna ait **Tasarım Stüdyosu** panosunu açabilirsin. Kayıt olursan misafir panoların yeni hesabına taşınır. Mevcut bir hesaba giriş yaparken panolarını korumak için **Misafir panolarımı hesabıma aktar** seçeneğini işaretle. Aktarılmayan panolar oturumla birlikte silinir.

- Kartı açarak kapak, etiket, son tarih, sorumlu adı ve kontrol listesi ekleyebilirsin. Kişisel panolar yalnızca sana görünür. İsim yazmak o kişiye erişim vermez.
- Kartları sürükleyerek taşıyabilirsin. Dokunmatik ekranda sürüklemek için kartı kısa süre basılı tut. Klavyede kartın taşıma tutamacına odaklanıp yön tuşlarını kullan.
- Kart aramak için **Ctrl + K** veya **⌘ + K**, yeni kart açmak için **N** tuşunu kullan.
- Pano başlığının yanındaki menüden sütun ekleyebilir ve sade arka plana geçebilirsin.
- Üst çubuktaki ay veya güneş simgesiyle açık ve karanlık mod arasında geçiş yapabilirsin. Tarayıcı tercihini hatırlar ve açık sekmelerine uygular.

[Karanlık modda örnek pano](docs/karanlik.webp)

## Profil ayarları

Sağ üstteki hesap menüsünden **Profil ayarları** sayfasını aç. Kullanıcı adını ve e-postanı güncelleyebilir, mevcut parolanı doğrulayarak yeni parola belirleyebilirsin. Girişte kullanıcı adını kullan.

Profil fotoğrafı için en fazla 5 MB boyutunda JPEG, PNG veya WebP seç. Fotoğraf sunucuda 192 × 192 boyutunda kare PNG olarak saklanır. Kendi fotoğrafını ve ortak çalışma alanındaki kabul edilmiş üyelerin fotoğraflarını görebilirsin.

## Görev planlama

- **Özet** açık, tamamlanmış ve gecikmiş görevleri, sütun dağılımını ve yaklaşan teslimleri gösterir. Tamamlanma oranı, “Tamamlandı” adlı sütunlardaki kartların görünen kartlara oranıdır. Bu sütunun adını değiştirirsen kartlar açık sayılır.
- **Takvim** kartları son tarihlerine göre gösterir. Telefonda tarihleri liste halinde görebilirsin. Ay değiştirmek için okları, geçerli aya dönmek için **Bugün** düğmesini kullan.
- **Gantt** başlangıç ve son tarih arasındaki günleri gösterir. Tek tarih verilen kartlar bir günlük görünür. Görev adına dokunarak tarihleri değiştirebilirsin.
- Kart düzenleyicisinden **Acil**, **Yüksek**, **Normal** veya **Düşük** öncelik seçebilirsin. Arama ve öncelik filtresi tüm görünümlerde çalışır.

[Özet](docs/ozet.webp) · [Takvim](docs/takvim.webp) · [Gantt](docs/gantt.webp) · [Mobil Gantt](docs/mobil.webp)

### Tekrarlayan görevler

Kartta bir son tarih seçip **Tekrar** alanını **Her gün**, **Her hafta** veya **Her ay** olarak ayarla. Kartı sürükleyerek, klavyeyle veya düzenleyiciden **Tamamlandı** sütununa taşıdığında bir sonraki kart ilk açık sütunun sonuna eklenir. Yeni kartın kontrol listesi sıfırlanır. Görev süresi, sorumlu ve öncelik korunur. Yorumlar, ekler ve çalışma kayıtları eski kartta kalır.

- Yeni kartı oluşturmak için önceki görevi tamamlaman gerekir. Tarih geçtiğinde kaçırılan tekrarlar atlanır ve sıradaki gelecek tarih kullanılır.
- Aylık plan, kısa aylarda son güne denk gelir. Örneğin 31 Ocak tarihinden sonra şubatın son günü, ardından 31 Mart gelir.
- Seriyi durdurmak için açık kartta **Tekrar yok** seçip kaydet.

### Zaman takibi ve Pomodoro

Kayıtlı bir kartı açıp **Zaman takibi** düğmesine bas. **Kronometre** serbest çalışma süreni ölçer. **Pomodoro** 25 dakikalık bir odak turu başlatır. Tur bitince istersen 5 dakikalık **Mola** başlatabilirsin. Erken bitirdiğin süre toplam çalışmana eklenir. Sadece tam turlar sayılır ve molalar çalışma süresine eklenmez.

- Tek seferde bir zamanlayıcı kullanabilirsin. Pencereyi kapatıp panoya dönersen sağ alttan zamanlayıcıya ulaşabilirsin. **Duraklat** ve **Devam et** ile ara verebilir, **Bitir** ile kaydedebilirsin.
- Süreyi sunucu hesaplar. Sekmeyi kapatsan da kronometre çalışmaya devam eder. Geri sayım, uygulamayı tekrar açtığında en fazla tur süresi kadar kaydedilir.
- Her kartın toplam çalışma süresi, tamamladığın tur sayısı ve son üç çalışma kaydın sana özeldir. Misafir panolarını hesabına aktardığında açık misafir zamanlayıcısı bitirilip kayıtların taşınır. Kart silinirse ona ait çalışma kayıtları da silinir.

[Pomodoro](docs/pomodoro.webp) · [Mobil görünüm](docs/mobil-pomodoro.webp) · [Tekrar ayarı](docs/tekrar.webp)

### Aktivite geçmişi

Pano başlığının yanındaki **… → Aktivite geçmişi** menüsünden değişiklikleri inceleyebilirsin. Bu sürümden itibaren pano, sütun ve kart işlemleri ile yorum ve ek hareketleri kaydedilir. Silinen kartların başlıkları geçmişte görünür. Yorum metinleri, dosya adları ve çalışma süreleri geçmişe eklenmez. Kişisel bir panoyu çalışma alanına taşıdığında paylaşım öncesi geçmişi yalnızca sen görürsün.

[Örnek ekip geçmişi](docs/gecmis.webp)

## Ekiple çalışma

1. Giriş yapıp kişisel panonda **Ekip kur** düğmesine bas. Yeni bir ekip kurarken ilk üyeyi davet edebilir veya **Mevcut ekibimle paylaş** ile sahibi olduğun bir çalışma alanını seçebilirsin. Misafirsen önce kayıt ol veya girişte panolarını aktar.
2. Paylaşmadan önce ekip üyelerini kontrol et. **Taşıma geri alınamaz.** Kartlar, yorumlar ve dosyalar alanın tüm üyelerine açılır. Birine yalnızca bu panoyu göstermek için ayrı bir ekip kur.
3. Paylaşılan panoda **Ekip** düğmesi alan sahibi ve daveti kabul etmiş üyelerin sayısını gösterir. Düğmeye basıp kayıtlı bir kullanıcı adı ve rol seç. Davet, aynı İşPanom kurulumundaki kullanıcının **Bildirimler** ekranına gelir. Kabul edince alanın tüm panolarına erişebilir.
4. **Yönet** ile rolü değiştir, bekleyen daveti iptal et veya **Üyeyi çıkar** işlemini onayla. Alan sahibi dışındaki üyeler **Ekipten ayrıl** seçeneğini kullanabilir.
5. Kartta **Sorumlu** listesinden bir üye seç. Taşınmış panolardaki eski isimler otomatik olarak herhangi bir hesapla eşleştirilmez. **Yorumlar ve dosyalar** bölümünde **Gönder** yalnızca yorumu ve eki kaydeder. Kart değişikliklerini ayrıca **Kaydet** ile onayla.

**Panolarım → Çalışma alanları** bölümünden boş bir ekip oluşturabilir veya yeni bir ekip panosu açabilirsin. `127.0.0.1` adresindeki sunucuya yalnızca aynı bilgisayardan erişilebilir. Farklı bilgisayarlara klonlanan depoların SQLite verileri birbirinden bağımsızdır.

![Örnek çalışma alanı, davet formu ve üye rolleri](ekip.png)

| Rol | Yetkiler |
| --- | --- |
| Görüntüleyici | Panoları, aktivite geçmişini ve yorumları okur, arama yapar, dosyaları indirir. |
| Editör | Ayrıca kart ve sütunları yönetir, görev atar, tekrar planlar, zaman takibi yapar, yorum ve dosya ekler. |
| Yönetici | Ayrıca pano oluşturur, düzenler ve siler. Editörleri, görüntüleyicileri ve davetlerini yönetir. |
| Alan sahibi | Yönetici yetkilerine ek olarak diğer yöneticileri belirler ve kişisel panolarını paylaşır. |

Üyelik kaldırıldığında kullanıcının o alandaki kart atamaları ve bildirimleri temizlenir. Eski yorumlar ve dosyalar kartlarda kalır. Atama bildirimleri görevi alan kişiye, yorum ve ek bildirimleri işlemi yapan dışındaki üyelere gider. Bildirim merkezi son 100 hareketi ve bekleyen davetleri gösterir.

### Ekip sohbeti

Çalışma alanındaki **Ekip sohbeti** düğmesiyle ortak sohbete gir. Paylaşılan panonun üç nokta menüsünden de sohbeti açabilirsin. Alan sahibi, yöneticiler ve editörler metin mesajı gönderebilir. Görüntüleyiciler mesajları okuyabilir. Bekleyen davetliler, daveti kabul edene kadar sohbete erişemez.

Yeni mesajlar açık sohbette otomatik görünür. Önceki mesajları **Daha eski mesajlar** bağlantısından açabilirsin. Sohbet geçmişi çalışma alanına bağlıdır ve aynı İşPanom kurulumunu kullanan üyeler arasında paylaşılır.

### Canlı güncellemeler ve dosyalar

- Oturum açmış kullanıcılar için çalışma alanı, pano ve bildirim güncellemeleri sunucudan gönderilen olaylarla (SSE) iletilir. Sunucu değişiklikleri yaklaşık 1,5 saniyede bir kontrol eder. Akışı desteklemeyen bağlantılarda tarayıcı 3,5 saniye aralıkla sorgular.
- Açık kart düzenleyicisinde yorumlar yenilenirken taslak korunur. Başkası kartı değiştirirse eski sürümün kaydedilmesi engellenir. Taslağı kopyalayıp güncel kart üzerinde tekrar uygula.
- Dosya başına sınır 5 MB. Ekler veritabanında tutulur ve indirme isteğinde pano yetkisi kontrol edilir. Yalnızca güvendiğin dosyaları aç. Otomatik zararlı yazılım taraması yoktur.
- Üretimde eşzamanlı bağlantı sayısına uygun bir ASGI sunucusu kullan ve `/canli/` için ters vekil sunucuda yanıt tamponlamasını kapat. Veritabanı yedekleri dosyaları da içerir.

## Yerel geliştirme

Python 3.10 veya üzeri gerekir. Uygulama varsayılan olarak SQLite kullanır. Tekrar tarihleri ve aktivite geçmişi için varsayılan saat dilimi `Europe/Istanbul` olarak ayarlıdır. Farklı bir saat dilimi için `DJANGO_TIME_ZONE` ortam değişkenini ayarlayabilirsin. Mevcut bir kurulumda yeni sürüme geçerken `python manage.py migrate` komutuyla veritabanını güncelle.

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
