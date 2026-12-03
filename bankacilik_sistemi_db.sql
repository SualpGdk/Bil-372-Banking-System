-- =====================================================================
-- BIL372 Bankacılık Sistemi - MySQL 8.0.18+
-- =====================================================================
DROP DATABASE IF EXISTS bankacilik_db;
CREATE DATABASE IF NOT EXISTS bankacilik_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE bankacilik_db;

-- =====================================================================
-- 1. TABLOLAR
-- (SERIAL yerine INT AUTO_INCREMENT, sütun içi REFERENCES yerine FOREIGN KEY)
-- =====================================================================
CREATE TABLE Sube (
    sube_id   INT AUTO_INCREMENT PRIMARY KEY,
    sube_adi  VARCHAR(100) NOT NULL,
    sehir     VARCHAR(50) NOT NULL,
    adres     TEXT,
    telefon   VARCHAR(20)
);

CREATE TABLE Musteri (
    musteri_id    INT AUTO_INCREMENT PRIMARY KEY,
    tc_kimlik_no  VARCHAR(11) UNIQUE NOT NULL CHECK (CHAR_LENGTH(tc_kimlik_no) = 11),
    ad            VARCHAR(50) NOT NULL,
    soyad         VARCHAR(50) NOT NULL,
    email         VARCHAR(100) UNIQUE NOT NULL,
    telefon       VARCHAR(20) NOT NULL,
    adres         TEXT,
    musteri_tipi  ENUM('BIREYSEL','KURUMSAL') NOT NULL,
    kayit_tarihi  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sube_id       INT NOT NULL,
    FOREIGN KEY (sube_id) REFERENCES Sube(sube_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE Personel (
    personel_id  INT AUTO_INCREMENT PRIMARY KEY,
    ad           VARCHAR(50) NOT NULL,
    soyad        VARCHAR(50) NOT NULL,
    gorev        VARCHAR(50) NOT NULL,
    maas         DECIMAL(10,2) CHECK (maas > 0),
    sube_id      INT NOT NULL,
    FOREIGN KEY (sube_id) REFERENCES Sube(sube_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE Kullanici (
    kullanici_id   INT AUTO_INCREMENT PRIMARY KEY,
    kullanici_adi  VARCHAR(50) UNIQUE NOT NULL,
    sifre_hash     VARCHAR(255) NOT NULL,
    rol            ENUM('MUSTERI','PERSONEL','ADMIN') NOT NULL,
    musteri_id     INT UNIQUE NULL,
    personel_id    INT UNIQUE NULL,
    aktif_mi       BOOLEAN DEFAULT TRUE,
    son_giris      TIMESTAMP NULL,
    FOREIGN KEY (musteri_id)  REFERENCES Musteri(musteri_id)   ON DELETE CASCADE,
    FOREIGN KEY (personel_id) REFERENCES Personel(personel_id) ON DELETE CASCADE
);

CREATE TABLE Hesap (
    hesap_id       INT AUTO_INCREMENT PRIMARY KEY,
    iban           VARCHAR(34) UNIQUE NOT NULL,
    musteri_id     INT NOT NULL,
    hesap_tur      ENUM('VADESIZ','VADELI','DOVIZ') NOT NULL,
    bakiye         DECIMAL(15,2) DEFAULT 0.00 CHECK (bakiye >= 0),
    para_birimi    VARCHAR(3) DEFAULT 'TRY',
    acilis_tarihi  DATE NOT NULL,
    durum          ENUM('AKTIF','PASIF','BLOKE') DEFAULT 'AKTIF',
    FOREIGN KEY (musteri_id) REFERENCES Musteri(musteri_id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE Islem (
    islem_id           BIGINT AUTO_INCREMENT PRIMARY KEY,
    gonderen_hesap_id  INT NULL,
    alici_hesap_id     INT NULL,
    islem_turu         ENUM('HAVALE','EFT','PARA_YATIRMA','PARA_CEKME','KART_HARCAMA') NOT NULL,
    miktar             DECIMAL(15,2) NOT NULL CHECK (miktar > 0),
    islem_tarihi       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    aciklama           VARCHAR(255),
    FOREIGN KEY (gonderen_hesap_id) REFERENCES Hesap(hesap_id) ON DELETE SET NULL,
    FOREIGN KEY (alici_hesap_id)    REFERENCES Hesap(hesap_id) ON DELETE SET NULL
);

CREATE TABLE Kredi (
    kredi_id          INT AUTO_INCREMENT PRIMARY KEY,
    musteri_id        INT NOT NULL,
    ana_para          DECIMAL(15,2) NOT NULL CHECK (ana_para > 0),
    faiz_orani        DECIMAL(5,2) NOT NULL CHECK (faiz_orani >= 0),
    taksit_sayisi     INT NOT NULL CHECK (taksit_sayisi > 0),
    kalan_borc        DECIMAL(15,2) NOT NULL CHECK (kalan_borc >= 0),
    baslangic_tarihi  DATE NOT NULL,
    durum             ENUM('ONAY_BEKLIYOR','AKTIF','KAPANDI','REDDEDILDI') DEFAULT 'ONAY_BEKLIYOR',
    FOREIGN KEY (musteri_id) REFERENCES Musteri(musteri_id) ON DELETE RESTRICT
);

CREATE TABLE KrediKarti (
    kart_id              INT AUTO_INCREMENT PRIMARY KEY,
    musteri_id           INT NOT NULL,
    kart_numarasi        VARCHAR(16) UNIQUE NOT NULL,
    limit_miktari        DECIMAL(15,2) NOT NULL CHECK (limit_miktari > 0),
    guncel_borc          DECIMAL(15,2) DEFAULT 0.00 CHECK (guncel_borc >= 0),
    son_kullanma_tarihi  VARCHAR(5) NOT NULL,
    cvv                  VARCHAR(3) NOT NULL,
    FOREIGN KEY (musteri_id) REFERENCES Musteri(musteri_id) ON DELETE CASCADE
);

-- =====================================================================
-- 2. GÖRÜNÜMLER (|| yerine CONCAT)
-- =====================================================================
CREATE VIEW vw_musteri_finansal_ozet AS
SELECT m.musteri_id, m.tc_kimlik_no, CONCAT(m.ad, ' ', m.soyad) AS ad_soyad,
       s.sube_adi, COUNT(DISTINCT h.hesap_id) AS hesap_sayisi,
       COALESCE(SUM(h.bakiye), 0) AS toplam_varlik
FROM Musteri m
JOIN Sube s ON m.sube_id = s.sube_id
LEFT JOIN Hesap h ON m.musteri_id = h.musteri_id AND h.durum = 'AKTIF'
GROUP BY m.musteri_id, m.tc_kimlik_no, m.ad, m.soyad, s.sube_adi;

CREATE VIEW vw_sube_islem_performansi AS
SELECT s.sube_id, s.sube_adi, s.sehir,
       COUNT(i.islem_id) AS toplam_islem_adedi,
       COALESCE(SUM(i.miktar), 0) AS toplam_hacim
FROM Sube s
LEFT JOIN Musteri m ON s.sube_id = m.sube_id
LEFT JOIN Hesap h ON m.musteri_id = h.musteri_id
LEFT JOIN Islem i ON h.hesap_id = i.gonderen_hesap_id
GROUP BY s.sube_id, s.sube_adi, s.sehir;

-- =====================================================================
-- 3. ÖRNEK VERİ
-- =====================================================================
INSERT INTO Sube (sube_id, sube_adi, sehir, adres, telefon) VALUES
(1, 'Çankaya Merkez Şube', 'Ankara', 'Atatürk Bulvarı No:102', '03124440001'),
(2, 'Kadıköy Şube', 'İstanbul', 'Bağdat Caddesi No:45', '02164440002');

INSERT INTO Musteri (musteri_id, tc_kimlik_no, ad, soyad, email, telefon, adres, musteri_tipi, sube_id) VALUES
(1, '11111111111', 'Ahmet', 'Yılmaz', 'ahmet@mail.com', '05321111111', 'Çankaya/Ankara', 'BIREYSEL', 1),
(2, '22222222222', 'Ayşe', 'Kaya', 'ayse@mail.com', '05322222222', 'Yenimahalle/Ankara', 'BIREYSEL', 1),
(3, '33333333333', 'Mehmet', 'Demir', 'mehmet@mail.com', '05323333333', 'Etimesgut/Ankara', 'KURUMSAL', 1);

INSERT INTO Hesap (hesap_id, iban, musteri_id, hesap_tur, bakiye, para_birimi, acilis_tarihi, durum) VALUES
(101, 'TR100001000000000000000101', 1, 'VADESIZ', 850000.00, 'TRY', '2025-05-10', 'AKTIF'),
(102, 'TR100001000000000000000102', 2, 'VADESIZ', 420000.00, 'TRY', '2025-06-15', 'AKTIF'),
(103, 'TR100001000000000000000103', 3, 'VADESIZ', 150000.00, 'TRY', '2025-08-20', 'AKTIF');

-- Sorgu 1: Çankaya 2026 HAVALE hacmi 600.000 (> 500.000)
-- Sorgu 3: 3 numaralı müşterinin son 6 ayda KART_HARCAMA işlemi yok
INSERT INTO Islem (islem_id, gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, islem_tarihi, aciklama) VALUES
(1001, 101, 102, 'HAVALE', 350000.00, '2026-04-10 10:30:00', 'Araç Alım Ödemesi'),
(1002, 102, 101, 'HAVALE', 250000.00, '2026-07-15 14:20:00', 'Ticari Transfer'),
(1003, 101, NULL, 'KART_HARCAMA', 12000.00, '2026-10-05 18:45:00', 'Elektronik Alışverişi'),
(1004, 103, NULL, 'KART_HARCAMA', 5000.00, '2025-11-10 12:00:00', 'Eski Tarihli Harcama');

-- Sorgu 2: Şube 1 ortalaması 250.000 -> Ahmet (400.000) görünür
INSERT INTO Kredi (kredi_id, musteri_id, ana_para, faiz_orani, taksit_sayisi, kalan_borc, baslangic_tarihi, durum) VALUES
(201, 1, 500000.00, 2.49, 24, 400000.00, '2026-01-15', 'AKTIF'),
(202, 2, 150000.00, 2.49, 12, 100000.00, '2026-02-20', 'AKTIF');

INSERT INTO KrediKarti (kart_id, musteri_id, kart_numarasi, limit_miktari, guncel_borc, son_kullanma_tarihi, cvv) VALUES
(301, 1, '4543600000000001', 60000.00, 12000.00, '09/29', '123'),
(302, 3, '4543600000000003', 75000.00, 0.00, '11/29', '456');

INSERT INTO Personel (personel_id, ad, soyad, gorev, maas, sube_id) VALUES
(1, 'Sualp', 'Gedikli', 'Kredi Uzmanı', 45000.00, 1);

INSERT INTO Kullanici (kullanici_adi, sifre_hash, rol, musteri_id, personel_id) VALUES
('admin_emir', SHA2('123456', 256), 'ADMIN', NULL, NULL),
('personel_sualp', SHA2('123456', 256), 'PERSONEL', NULL, 1),
('11111111111', SHA2('123456', 256), 'MUSTERI', 1, NULL);

-- =====================================================================
-- 4. TOPLU VERİ YÜKLEME (Islem tablosuna 300.000 satır, INSERT ... SELECT)
-- =====================================================================
SET SESSION cte_max_recursion_depth = 1000000;

CREATE TABLE sayilar (n INT PRIMARY KEY);
INSERT INTO sayilar
WITH RECURSIVE s(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM s WHERE n < 300000)
SELECT n FROM s;

-- 1000 müşteri (id 1001-2000)
INSERT INTO Musteri (musteri_id, tc_kimlik_no, ad, soyad, email, telefon, adres, musteri_tipi, sube_id)
SELECT 1000 + n, CAST(20000000000 + n AS CHAR),
       ELT(1 + MOD(n,5), 'Ali', 'Veli', 'Zeynep', 'Elif', 'Can'),
       ELT(1 + MOD(n,5), 'Yıldız', 'Şahin', 'Çelik', 'Aydın', 'Arslan'),
       CONCAT('musteri', n, '@mail.com'), CONCAT('05', LPAD(n, 9, '0')),
       'Ankara', IF(MOD(n,10) = 0, 'KURUMSAL', 'BIREYSEL'), 1 + MOD(n,2)
FROM sayilar WHERE n <= 1000;

-- 2000 hesap (id 1001-3000)
INSERT INTO Hesap (hesap_id, iban, musteri_id, hesap_tur, bakiye, para_birimi, acilis_tarihi, durum)
SELECT 1000 + n, CONCAT('TR33', LPAD(n, 22, '0')), 1001 + MOD(n - 1, 1000),
       'VADESIZ', ROUND(RAND() * 200000, 2), 'TRY', '2025-01-01', 'AKTIF'
FROM sayilar WHERE n <= 2000;

-- 300.000 işlem
-- MOD(n,5): 0=HAVALE (gonderen+alici), 1=EFT (gonderen+alici),
--           2=PARA_YATIRMA (NULL->alici), 3=PARA_CEKME (gonderen->NULL), 4=KART_HARCAMA (gonderen->NULL)
INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, islem_tarihi, aciklama)
SELECT IF(MOD(n,5) = 2, NULL, 1001 + MOD(n * 7919, 2000)),
       IF(MOD(n,5) <= 2, 1001 + MOD(n * 104729, 2000), NULL),
       ELT(1 + MOD(n,5), 'HAVALE', 'EFT', 'PARA_YATIRMA', 'PARA_CEKME', 'KART_HARCAMA'),
       ROUND(10 + RAND() * 50000, 2),
       DATE_ADD('2025-01-01', INTERVAL FLOOR(RAND() * 700) DAY),
       'Sentetik islem'
FROM sayilar;

DROP TABLE sayilar;

-- =====================================================================
-- 5. ANALİTİK SORGULAR
-- =====================================================================

-- 1. 2026'dan beri 500.000 TL üzeri hacme ulaşan şubeler ve işlem türleri
--    (4 tablo JOIN + GROUP BY / HAVING)
SELECT s.sehir, s.sube_adi, i.islem_turu,
       COUNT(i.islem_id) AS islem_sayisi,
       SUM(i.miktar) AS toplam_tutar,
       ROUND(AVG(i.miktar), 2) AS ortalama_tutar
FROM Sube s
JOIN Musteri m ON s.sube_id = m.sube_id
JOIN Hesap h ON m.musteri_id = h.musteri_id
JOIN Islem i ON h.hesap_id = i.gonderen_hesap_id
WHERE i.islem_tarihi >= '2026-01-01'
GROUP BY s.sehir, s.sube_adi, i.islem_turu
HAVING SUM(i.miktar) > 500000
ORDER BY toplam_tutar DESC;

-- 2. Şube ortalamasından fazla aktif kredi borcu olan "yüksek riskli" müşteriler
--    (4 tablo JOIN + ilişkili alt sorgu)
SELECT s.sube_adi, m.tc_kimlik_no, m.ad, m.soyad,
       k.kalan_borc, COALESCE(kk.guncel_borc, 0) AS kart_borcu
FROM Musteri m
JOIN Sube s ON m.sube_id = s.sube_id
JOIN Kredi k ON m.musteri_id = k.musteri_id
LEFT JOIN KrediKarti kk ON m.musteri_id = kk.musteri_id
WHERE k.durum = 'AKTIF'
  AND k.kalan_borc > (
      SELECT AVG(k2.kalan_borc)
      FROM Kredi k2
      JOIN Musteri m2 ON k2.musteri_id = m2.musteri_id
      WHERE m2.sube_id = m.sube_id AND k2.durum = 'AKTIF'
  );

-- 3. Kart limiti yüksek olup son 6 ayda kart harcaması yapmayan müşteriler
--    (3 tablo JOIN + NOT EXISTS)
SELECT m.musteri_id, m.ad, m.soyad, s.sube_adi, kk.limit_miktari
FROM Musteri m
JOIN Sube s ON m.sube_id = s.sube_id
JOIN KrediKarti kk ON m.musteri_id = kk.musteri_id
WHERE kk.limit_miktari >= 50000
  AND NOT EXISTS (
      SELECT 1
      FROM Hesap h
      JOIN Islem i ON h.hesap_id = i.gonderen_hesap_id
      WHERE h.musteri_id = m.musteri_id
        AND i.islem_turu = 'KART_HARCAMA'
        AND i.islem_tarihi >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
  );

-- 4. En az 2 işlem yapmış aktif müşteriler ve toplam tutarları
--    (4 tablo JOIN + GROUP BY / HAVING)
SELECT s.sube_adi, m.ad, m.soyad,
       COUNT(i.islem_id) AS toplam_islem_sayisi,
       SUM(i.miktar) AS toplam_islem_tutari
FROM Sube s
JOIN Musteri m ON s.sube_id = m.sube_id
JOIN Hesap h ON m.musteri_id = h.musteri_id
JOIN Islem i ON h.hesap_id = i.gonderen_hesap_id
WHERE h.durum = 'AKTIF'
GROUP BY s.sube_adi, m.musteri_id, m.ad, m.soyad
HAVING COUNT(i.islem_id) >= 2
ORDER BY toplam_islem_tutari DESC
LIMIT 100;

-- 5. Banka ortalamasının üzerinde bakiyesi olan müşteriler
--    (3 tablo JOIN + alt sorgu)
SELECT s.sube_adi, m.ad, m.soyad, m.musteri_tipi, h.iban, h.bakiye
FROM Sube s
JOIN Musteri m ON s.sube_id = m.sube_id
JOIN Hesap h ON m.musteri_id = h.musteri_id
WHERE h.durum = 'AKTIF'
  AND h.bakiye > (SELECT AVG(bakiye) FROM Hesap WHERE durum = 'AKTIF')
ORDER BY h.bakiye DESC
LIMIT 100;

-- =====================================================================
-- 6. İNDEKSLER + EXPLAIN ANALYZE (önce / sonra)
-- (FK sütunlarına MySQL otomatik indeks açtığı için sadece bileşik indeksler yazıldı)
-- =====================================================================
-- ÖNCE
EXPLAIN ANALYZE
SELECT islem_turu, COUNT(*), SUM(miktar) FROM Islem
WHERE islem_tarihi >= '2026-01-01' AND islem_tarihi < '2026-02-01' AND islem_turu = 'HAVALE'
GROUP BY islem_turu;

CREATE INDEX idx_islem_gonderen_tarih ON Islem (gonderen_hesap_id, islem_tarihi);
CREATE INDEX idx_islem_tarih_tur ON Islem (islem_tarihi, islem_turu);

-- SONRA
EXPLAIN ANALYZE
SELECT islem_turu, COUNT(*), SUM(miktar) FROM Islem
WHERE islem_tarihi >= '2026-01-01' AND islem_tarihi < '2026-02-01' AND islem_turu = 'HAVALE'
GROUP BY islem_turu;

-- =====================================================================
-- 7. ROL BAZLI YETKİLER (GRANT / REVOKE)
-- =====================================================================
CREATE ROLE IF NOT EXISTS 'rol_admin', 'rol_personel', 'rol_musteri';

-- Admin: tam yetki
GRANT ALL PRIVILEGES ON bankacilik_db.* TO 'rol_admin';

-- Personel: müşteri ekleyip güncelleyebilir, silemez; kredi kullandırabilir
GRANT SELECT, INSERT, UPDATE, DELETE ON bankacilik_db.Musteri TO 'rol_personel';
REVOKE DELETE ON bankacilik_db.Musteri FROM 'rol_personel';   -- personel müşteri silemez
GRANT SELECT, INSERT, UPDATE ON bankacilik_db.Hesap TO 'rol_personel';
GRANT SELECT, INSERT, UPDATE ON bankacilik_db.Kredi TO 'rol_personel';
GRANT SELECT, INSERT, UPDATE ON bankacilik_db.KrediKarti TO 'rol_personel';
GRANT SELECT ON bankacilik_db.Sube TO 'rol_personel';
GRANT SELECT, INSERT ON bankacilik_db.Islem TO 'rol_personel';
GRANT SELECT ON bankacilik_db.vw_musteri_finansal_ozet TO 'rol_personel';
GRANT SELECT, UPDATE (son_giris) ON bankacilik_db.Kullanici TO 'rol_personel';

-- Müşteri: yalnızca kendi işlemleri için gereken tablo/sütun yetkileri
GRANT SELECT ON bankacilik_db.Musteri TO 'rol_musteri';
GRANT UPDATE (email, telefon, adres) ON bankacilik_db.Musteri TO 'rol_musteri';
GRANT SELECT, INSERT, UPDATE (bakiye) ON bankacilik_db.Hesap TO 'rol_musteri';
GRANT SELECT, INSERT ON bankacilik_db.Islem TO 'rol_musteri';
GRANT SELECT, INSERT, UPDATE (kalan_borc, durum) ON bankacilik_db.Kredi TO 'rol_musteri';
GRANT SELECT, UPDATE (guncel_borc) ON bankacilik_db.KrediKarti TO 'rol_musteri';
GRANT SELECT, UPDATE (son_giris) ON bankacilik_db.Kullanici TO 'rol_musteri';

CREATE USER IF NOT EXISTS 'app_admin'@'localhost' IDENTIFIED BY 'AdminSifre123!';
CREATE USER IF NOT EXISTS 'app_personel'@'localhost' IDENTIFIED BY 'PersonelSifre123!';
CREATE USER IF NOT EXISTS 'app_musteri'@'localhost' IDENTIFIED BY 'MusteriSifre123!';

GRANT 'rol_admin' TO 'app_admin'@'localhost';
GRANT 'rol_personel' TO 'app_personel'@'localhost';
GRANT 'rol_musteri' TO 'app_musteri'@'localhost';

SET DEFAULT ROLE 'rol_admin' TO 'app_admin'@'localhost';
SET DEFAULT ROLE 'rol_personel' TO 'app_personel'@'localhost';
SET DEFAULT ROLE 'rol_musteri' TO 'app_musteri'@'localhost';

-- =====================================================================
-- 8. TRANSACTION ÖRNEKLERİ
-- =====================================================================
-- Atomik havale: 101 -> 102
START TRANSACTION;
UPDATE Hesap SET bakiye = bakiye - 5000.00 WHERE hesap_id = 101 AND bakiye >= 5000.00;
UPDATE Hesap SET bakiye = bakiye + 5000.00 WHERE hesap_id = 102;
INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama)
VALUES (101, 102, 'HAVALE', 5000.00, 'Transaction Test Transferi');
COMMIT;

-- Hata durumunda geri alma
START TRANSACTION;
UPDATE Hesap SET bakiye = bakiye - 1000.00 WHERE hesap_id = 101;
ROLLBACK;

