# BİL372 – Veri Tabanı Yönetim Sistemleri
## Dönem Projesi: Bankacılık Yönetim Sistemi
**Banking Management System**

---

## Grup Üyeleri

| Öğrenci No | Ad Soyad |
|:---:|---|
| 241101053 | Ramazan Emir Keleş |
| 241101003 | Ahmet Sualp Gedikli |
| 231401016 | Mustafa Berk Gedikli |

---

## 1. Gereksinimler

Projeyi çalıştırabilmek için aşağıdaki yazılımların kurulu olması gerekmektedir:

- **MySQL 8.0.18** veya üzeri
- **MySQL ODBC Unicode Driver**
- **Python 3.x**
- **pyodbc** Python kütüphanesi

Python bağımlılığını yüklemek için:

```bash
pip install pyodbc
```

## 2. Kurulum ve Çalıştırma

### 2.1. Veritabanı Kurulumu

MySQL üzerinde `bankacilik_sistemi_db.sql` dosyasını çalıştırın.

Bu SQL betiği aşağıdaki bileşenleri otomatik olarak oluşturur:

- `bankacilik_db` veritabanı
- Gerekli tablolar ve ilişkiler
- SQL Views (Görünümler)
- Örnek veriler
- **300.000 satırlık sentetik işlem verisi**
- Performans optimizasyonu için indeksler
- Rol tabanlı kullanıcı yetkilendirmeleri (`GRANT` / `REVOKE`)

### 2.2. Veritabanı Bağlantı Ayarları

Uygulama varsayılan olarak aşağıdaki bağlantı bilgilerini kullanır:

| Parametre | Varsayılan Değer |
|---|---|
| Host | `127.0.0.1` |
| Port | `3306` |
| Database | `bankacilik_db` |
| Username | `root` |
| Password | `123456` |
| ODBC Driver | `MySQL ODBC 26.10 Unicode Driver` |

Bağlantı ayarları ortam değişkenleri üzerinden özelleştirilebilir:

| Ortam Değişkeni | Açıklama |
|---|---|
| `BANKA_ODBC_DRIVER` | ODBC sürücüsü |
| `BANKA_DB_HOST` | Veritabanı sunucusu |
| `BANKA_DB_PORT` | Bağlantı portu |
| `BANKA_DB_NAME` | Veritabanı adı |
| `BANKA_DB_USER` | Kullanıcı adı |
| `BANKA_DB_PASSWORD` | Kullanıcı parolası |

Alternatif olarak bağlantı ayarları doğrudan `db.py` dosyası üzerinden düzenlenebilir.

### 2.3. Uygulamayı Başlatma

Terminal üzerinden proje klasörüne gidin ve aşağıdaki komutu çalıştırın:

```bash
python app.py
```

## 3. Demo Giriş Bilgileri

Uygulamayı farklı kullanıcı rolleriyle test etmek için aşağıdaki demo hesapları kullanılabilir:

| Kullanıcı Rolü | Kullanıcı Adı | Parola |
|---|---|---|
| Admin | `admin_emir` | `123456` |
| Personel | `personel_sualp` | `123456` |
| Müşteri | `11111111111` | `123456` |

## 4. Proje Dosya Yapısı

| Dosya | Açıklama |
|---|---|
| `bankacilik_sistemi_db.sql` | Veritabanı şeması (DDL), görünümler, sentetik veri üretimi, sorgular, indeksler ve rol tabanlı yetkilendirmeler |
| `app.py` | Sunum katmanı ve Tkinter grafik kullanıcı arayüzü |
| `services.py` | İş mantığı, SQL sorguları ve transaction yönetimi |
| `db.py` | ODBC bağlantısı ve COMMIT / ROLLBACK işlemlerini yöneten bağlam yöneticisi |

---

**Ders:** BİL372 – Veri Tabanı Yönetim Sistemleri  
**Proje:** Bankacılık Yönetim Sistemi  
**Akademik Yıl:** 2026–2027
