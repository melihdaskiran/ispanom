# İşPanom devam promptu

İşPanom'u kaldığı yerden devral ve benimle Türkçe çalış. Birden fazla yapay zekâ bu depoya katkı veriyor. [Çalışma kurallarını](AGENTS.md) ve [README'yi](README.md) oku. Önce [main dalındaki son değişiklikleri](https://github.com/melihdaskiran/ispanom/commits/main/) kontrol et. Aşağıdaki özeti kodla karşılaştır. Sana bir görev verdiysem onu uygula. Vermediysem mevcut durumu kısaca özetle ve sıradaki önceliğimi sor.

## Güncel durum

<!-- devir-kontrol -->

- **Profil ayarları** — Hesap menüsünden kullanıcı adı, e-posta, profil fotoğrafı ve parola yönetilebiliyor. [Profil kodu](ispanom/profile.py) yalnız hesap sahibinin bilgilerini değiştirmesine izin veriyor. Django parola değiştirme akışı açık oturumu koruyor. Pillow fotoğrafları 192 × 192 PNG olarak yeniden kodluyor. Fotoğraf erişimi hesap sahibine ve ortak çalışma alanındaki kabul edilmiş üyelere açık.
- **Doğrulama** — [Profil testleri](boards/test_profile.py) dahil 72 Django testi çalıştırıldı. Yerel test alanı Tasarım Stüdyosu’nda beş demo hesabın kaydı, girişi ve bekleyen daveti doğrulandı. Demo veritabanı ve hesap bilgileri yerelde tutuluyor.
- **Ekip sohbeti** — Çalışma alanı ve paylaşılan pano menüsünden ortak sohbet açılabiliyor. [Sohbet görünümü](boards/chat.py) yalnız alan sahibi ve kabul edilmiş üyelere açık. Alan sahibi, yöneticiler ve editörler yazabiliyor. Görüntüleyici rolünde sohbet okunabiliyor.
- **Mesaj geçmişi** — [0007 numaralı geçiş](boards/migrations/0007_workspace_chat.py) mesaj tablosunu ekliyor. Mesajlar 30’ar kayıtla sayfalanıyor. [SSE](boards/live.py) son mesaj kimliğini ve yazma iznini bildiriyor. [Tarayıcı kodu](static/ispanom/chat.js) yeni mesajları gösterirken taslağı koruyor.
- **Doğrulama** — [Yeni sohbet testleri](boards/test_chat.py) dahil 65 Django testi geçti. Üyelik, canlı rol değişimi, CSRF, HTML kaçışı, geçmiş ve canlı güncelleme bildirimi test edildi. Django yeni geçiş gerektiren başka model değişikliği bulmadı.
- **Son çalışma** — Ekip yönetimi daha kolay bulunsun diye kişisel panolara **Ekip kur**, ortak panolara üye sayılı **Ekip** düğmesi eklendi. [Ekip paneli](templates/team/board_team.html), [formlar](boards/forms.py) ve [ekip işlemleri](boards/team.py) üzerinden alan kurma, paylaşma, davet, rol değiştirme, çıkarma ve ayrılma yapılabiliyor. Yetkiler çalışma alanı düzeyinde. Taşıma geri alınamaz.
- **Düzeltmeler** — [Pano seçenekleri ve filtreler](static/ispanom/site.css) açıklamalı panolarda da sütunların üzerinde açılıyor. [Canlı güncelleme](static/ispanom/live.js) açık davet taslağını koruyor. Kabul edilen davet eski iptal formuyla silinmiyor.
- **Doğrulama** — [Yeni ekip testleri](boards/test_board_team.py) dahil 58 Django testi geçti. Geçici verilerle iki ayrı tarayıcı oturumunda davet, kabul, canlı üye sayısı, rol, çıkarma, ayrılma ve iptal kontrol edildi. Masaüstü, tablet ve mobilde menüler denendi. Şema değişmedi.
- **Sıradaki iş** — Mevcut kurulumda `pip install -r requirements.txt` ile Pillow’u kur ve `manage.py migrate` ile sohbet ve profil için bekleyen geçişleri uygula. Farklı cihazlardan ortak kullanım için kullanıcıların aynı İşPanom kurulumuna bağlanması gerekir.

## Önce depoyu eşitle

Mevcut kopyayı koru. Yerel kopya yoksa `git clone --branch main https://github.com/melihdaskiran/ispanom.git` ile al. Depo kökünde çalış.

```sh
git status --short --branch
git fetch origin
git log -5 --oneline origin/main
git log --oneline --left-right HEAD...origin/main
git log -1 --oneline origin/main -- DEVAM.md
```

Yalnızca temiz ve geride kalmış bir `main` dalındaysan `git pull --ff-only origin main` çalıştır. Değişen talimatları tekrar oku. Yerel çalışma veya ayrışmış geçmiş varsa farkları incele. Başka bir aracın çalışmasını ezme. GitHub'a erişemiyorsan hangi kopyayla çalıştığını açıkça bildir.

## Uygulama haritası

İşPanom, Django 5.2 ve SQLite kullanan Türkçe bir Kanban uygulaması. Ön yüz Django şablonları, CSS ve JavaScript ile çalışıyor.

- **Ana sayfa** — [Şablon](templates/home.html), [görev kartları](templates/partials/home_task.html), [stiller](static/ispanom/home.css) ve [etkileşimler](static/ispanom/home.js). `/` adresinde Ege manzarası, GSAP animasyonları, klavyeyle de kullanılabilen Kanban demosu, ürün turu ve sık sorulan sorular var. Küçük demo gerçek pano verilerini değiştirmez.
- **Panolar ve hesaplar** — [Rotalar](boards/urls.py), [pano akışları](boards/views.py) ve [hesap akışları](ispanom/views.py). Panolar `/panolar/` adresinde. Ana sayfayı açmak pano oluşturmaz. “Örnek panoyu aç” düğmesi CSRF korumalı `POST /panolar/ornek/` isteği gönderir. Misafir aynı oturumda “Panoma dön” ile örnek panosuna dönebilir. Kayıt ve girişte misafir panolarının aktarımını koru.
- **Diğer özellikler** — Takvim, Gantt, öncelikler ve karanlık mod mevcut. [Zaman takibi ve Pomodoro](boards/timers.py), [tekrarlayan görevler](boards/recurrence.py), [ekip](boards/team.py), [geçmiş](boards/history.py) ve [canlı güncellemeler](boards/live.py) ayrı modüllerde.

## Windows'ta çalıştırma ve kontrol

Python 3.10 veya üzeri gerekir. Önceki kurulumda Python 3.12 kullanıldı. Mevcut `.venv` ortamını kullan. Yeni bir kopyada `python -m venv .venv` ve ardından `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` çalıştır. SQLite dosyasını ve ekleri koru. Şema değişikliklerinden önce yedek al.

```powershell
$env:DJANGO_DEBUG = '1'
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test
```

Bekleyen geçiş varsa önce incele, ardından `.\.venv\Scripts\python.exe manage.py migrate` çalıştır. [Yerel uygulama](http://127.0.0.1:8000/) açıksa mevcut sunucuyu kullan. Kapalıysa aynı ortamda `.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000` çalıştır. Portu başka bir uygulama kullanıyorsa boş bir yerel port seç. Arayüz değişikliklerini masaüstü ve mobil boyutlarda doğrula.

## İşi devret

Her değişiklikte **Güncel durum** bölümünü aynı commit içinde yenile. Değişikliğin nedenini ve dosyalarını, yaptığın doğrulamayı, doğrulayamadıklarını ve sıradaki işi yaz. Önceki açık konuları koru. Kullanıcıya uzak dalda doğruladığın commit'i bildir. Yeni oturum için bu dosyanın [main üzerindeki bağlantısını](https://github.com/melihdaskiran/ispanom/blob/main/DEVAM.md) paylaş.
