# İşPanom

Python ve Django ile geliştirilen Türkçe bir Kanban uygulaması. İlk sürümde kayıt, giriş ve çıkış akışları var. Pano, sütun ve kart yönetimi bir sonraki aşama.

## Yerel geliştirme

Python 3.10 veya üzeri gerekir. SQLite ayrıca kurulum gerektirmez.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Tarayıcıda [İşPanom'u aç](http://127.0.0.1:8000/). Django, oturum açmadan ana sayfaya gelen kullanıcıları giriş ekranına yönlendirir.
