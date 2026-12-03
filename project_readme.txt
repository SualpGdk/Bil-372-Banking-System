BIL372 VERİ TABANI YÖNETİM SİSTEMLERİ – DÖNEM PROJESİ
BANKACILIK YÖNETİM SİSTEMİ (Banking Management System)

Grup Üyeleri:
- 241101053 Ramazan Emir Keleş
- 241101003 Ahmet Sualp Gedikli
- 231401016 Mustafa Berk Gedikli

1. GEREKSİNİMLER
- MySQL 8.0.18 veya üzeri
- MySQL ODBC Unicode Driver
- Python 3.x ve pyodbc kütüphanesi (kurulum: pip install pyodbc)

2. KURULUM VE ÇALIŞTIRMA
1) Veri Tabanı Kurulumu:
   MySQL üzerinde "bankacilik_sistemi_db.sql" dosyasını çalıştırın.
   Bu betik; bankacilik_db veri tabanını, tabloları, görünümleri (view),
   örnek verileri, 300.000 satırlık sentetik işlem verisini, indeksleri
   ve rol bazlı kullanıcı yetkilerini (GRANT/REVOKE) oluşturur.

2) Bağlantı Ayarları:
   Uygulama varsayılan olarak 127.0.0.1:3306 (kullanıcı: root, parola: 123456)
   üzerinden bağlanır. Farklı ayarlar için aşağıdaki ortam değişkenlerini
   tanımlayabilir veya db.py dosyasını düzenleyebilirsiniz:
   - BANKA_ODBC_DRIVER  (varsayılan: MySQL ODBC 26.10 Unicode Driver)
   - BANKA_DB_HOST      (varsayılan: 127.0.0.1)
   - BANKA_DB_PORT      (varsayılan: 3306)
   - BANKA_DB_NAME      (varsayılan: bankacilik_db)
   - BANKA_DB_USER      (varsayılan: root)
   - BANKA_DB_PASSWORD  (varsayılan: 123456)

3) Uygulamayı Başlatma:
   Terminalde proje klasörüne gidip aşağıdaki komutu çalıştırın:
   python app.py

3. ÖRNEK GİRİŞ BİLGİLERİ (DEMO)
- Admin    -> Kullanıcı adı: admin_emir     | Parola: 123456
- Personel -> Kullanıcı adı: personel_sualp | Parola: 123456
- Müşteri  -> Kullanıcı adı: 11111111111    | Parola: 123456

4. DOSYA YAPISI
- bankacilik_sistemi_db.sql : DDL, görünümler, toplu veri, sorgular, indeksler, roller
- app.py                    : Sunum katmanı (Tkinter arayüzü)
- services.py               : İş mantığı, SQL sorguları ve transaction yönetimi
- db.py                     : ODBC bağlantısı ve COMMIT/ROLLBACK bağlam yöneticisi