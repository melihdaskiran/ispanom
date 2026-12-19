# İşPanom için çalışma kuralları

- Türkçe iletişim kur. Başlamadan önce [DEVAM.md](DEVAM.md) dosyasını, [README'yi](README.md) ve ilgili kodu incele. GitHub'daki `origin/main` ortak kaynaktır. Önce `git status --short --branch` ve `git fetch origin` ile yerel ve uzak durumu karşılaştır.
- Başka oturumların çalışmalarını koru. Paralel işlerde ayrı dal kullan. Yerel değişiklikleri silme, geçmişi zorla değiştirme. SQLite verilerini, sanal ortamı, kişisel bilgileri ve sırları depoya ekleme.
- Her değişiklikte, belgeler dahil, [DEVAM.md](DEVAM.md) içindeki **Güncel durum** bölümünü aynı commit'te güncelle. Ne değiştiğini, nedenini, ilgili dosyaları, gerçekten yapılan kontrolleri, açık riskleri ve sıradaki somut adımı yaz. Bekleyen bir iş yoksa bunu belirt. Önceki oturumun açık işlerini kaybetme.
- Devir notunu kısa tut. Ayrıntılı geçmiş Git'te kalır. Henüz oluşmamış commit'in kimliğini yazma. Otomatik uyarı varsa ilgili değişiklikleri inceleyip özete ekle ve uyarıyı kaldırırken `<!-- devir-kontrol -->` işaretini ayrı satırda koru.
- Göndermeden önce tekrar `git fetch origin` çalıştır. Yeni işler varsa önce bunları incele, iki tarafın devir notlarını birleştir ve ilgili kontrolleri tekrarla. `git diff --cached --check` ve `git diff --cached --name-only` ile kapsamı doğrula.
- Yalnızca kullanıcının açıkça yetkilendirdiği commit, push, PR, birleştirme ve yayınlama işlemlerini yap. Gönderimden sonra uzak dalı doğrula. Dalı, commit bağlantısını, test sonuçlarını ve kalan riskleri bildir. Gönderilemeyen işi yerel olarak belirt.
