# İşPanom

İşPanom, Python ve Django ile geliştirilen Türkçe bir Kanban uygulaması. Görevlerini pano veya liste görünümünde takip edebilir, kartları sorumluya, etikete ve son tarihe göre filtreleyebilirsin.

![Tasarım Stüdyosu örnek panosunda dört sütun ve görsel kapaklı görev kartları](pano.webp)

## İlk kullanım

Ana sayfadaki **Tasarım Stüdyosu** panosu her misafir oturumu için ayrı oluşturulur. Kayıt olursan misafir panoların yeni hesabına taşınır. Mevcut bir hesaba giriş yaparken panolarını korumak için **Misafir panolarımı hesabıma aktar** seçeneğini işaretle. Aktarılmayan panolar oturumla birlikte silinir.

- Kartı açarak kapak, etiket, son tarih, sorumlu adı ve kontrol listesi ekleyebilirsin. Sorumlu adı görevleri filtrelemek için kullanılır. Panoya yalnızca sahibi erişir.
- Kartları sürükleyerek taşıyabilirsin. Dokunmatik ekranda sürüklemek için kartı kısa süre basılı tut. Klavyede kartın taşıma tutamacına odaklanıp yön tuşlarını kullan.
- Kart aramak için **Ctrl + K** veya **⌘ + K**, yeni kart açmak için **N** tuşunu kullan.
- Pano başlığının yanındaki menüden sütun ekleyebilir ve sade arka plana geçebilirsin.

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
