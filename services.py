"""Is mantigi katmani (MySQL 8): tum SQL burada, arayuz (app.py) SQL bilmez."""
import hashlib
import hmac
import random
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from db import query, transaction

FAIZ_ORANI = Decimal("2.49")


class BankaHatasi(Exception):
    """Kullaniciya gosterilecek is kurali hatasi."""


# ---------- Parola / giris ----------
def hash_password(parola):
    return hashlib.sha256(parola.encode("utf-8")).hexdigest()


def login(kullanici_adi, parola):
    rows = query(
        """SELECT k.kullanici_id, k.sifre_hash, k.rol, k.musteri_id, k.aktif_mi,
                  COALESCE(CONCAT(m.ad, ' ', m.soyad), CONCAT(p.ad, ' ', p.soyad), k.kullanici_adi) AS goruntu_adi
           FROM Kullanici k
           LEFT JOIN Musteri m ON k.musteri_id = m.musteri_id
           LEFT JOIN Personel p ON k.personel_id = p.personel_id
           WHERE k.kullanici_adi = ?""", kullanici_adi)
    if not rows or not hmac.compare_digest(hash_password(parola), rows[0].sifre_hash.lower()):
        raise BankaHatasi("Kullanıcı adı veya parola hatalı.")
    r = rows[0]
    if r.aktif_mi == 0:
        raise BankaHatasi("Bu kullanıcı devre dışı bırakılmış.")
    with transaction() as cur:
        cur.execute("UPDATE Kullanici SET son_giris = NOW() WHERE kullanici_id = ?", r.kullanici_id)
    return {"id": r.kullanici_id, "rol": r.rol, "musteri_id": r.musteri_id, "ad": r.goruntu_adi}


def parse_amount(text):
    try:
        d = Decimal(str(text).strip().replace(",", "."))
        if not d.is_finite() or d <= 0 or d.as_tuple().exponent < -2:
            raise InvalidOperation
    except InvalidOperation:
        raise BankaHatasi("Geçerli bir tutar girin (örn. 1500 veya 1500.50).")
    return d


def _yeni_iban():
    return "TR" + "".join(str(random.randint(0, 9)) for _ in range(24))


# ---------- Musteri islemleri ----------
def profil_getir(musteri_id):
    rows = query(
        "SELECT tc_kimlik_no, ad, soyad, email, telefon, adres, musteri_tipi "
        "FROM Musteri WHERE musteri_id = ?", musteri_id)
    if not rows:
        raise BankaHatasi("Müşteri profili bulunamadı.")
    return rows[0]


def profil_guncelle(musteri_id, email, telefon, adres):
    email = email.strip()
    telefon = telefon.strip()
    adres = adres.strip()
    if not email or "@" not in email:
        raise BankaHatasi("Geçerli bir e-posta adresi girin.")
    if not telefon:
        raise BankaHatasi("Telefon numarası boş bırakılamaz.")
    with transaction() as cur:
        cur.execute("SELECT musteri_id FROM Musteri WHERE email = ? AND musteri_id <> ?", email, musteri_id)
        if cur.fetchone():
            raise BankaHatasi("Bu e-posta adresi başka bir müşteriye kayıtlı.")
        cur.execute("UPDATE Musteri SET email = ?, telefon = ?, adres = ? WHERE musteri_id = ?",
                    email, telefon, adres or None, musteri_id)


def hesaplarim(musteri_id):
    return query("SELECT hesap_id, iban, hesap_tur, bakiye, para_birimi, durum "
                 "FROM Hesap WHERE musteri_id = ? ORDER BY hesap_id", musteri_id)


def hesap_ac(musteri_id, hesap_tur, para_birimi):
    if hesap_tur not in ("VADESIZ", "VADELI", "DOVIZ"):
        raise BankaHatasi("Geçersiz hesap türü.")
    if para_birimi not in ("TRY", "USD", "EUR"):
        raise BankaHatasi("Geçersiz para birimi.")
    if hesap_tur == "DOVIZ" and para_birimi == "TRY":
        raise BankaHatasi("Döviz hesabı için USD veya EUR seçin.")
    with transaction() as cur:
        iban = _yeni_iban()
        cur.execute(
            "INSERT INTO Hesap (iban, musteri_id, hesap_tur, bakiye, para_birimi, acilis_tarihi, durum) "
            "VALUES (?, ?, ?, 0.00, ?, CURRENT_DATE, 'AKTIF')",
            iban, musteri_id, hesap_tur, para_birimi)
        return iban


def islem_gecmisi(musteri_id):
    return query(
        """SELECT i.islem_tarihi, i.islem_turu,
                  CASE WHEN h1.musteri_id = ? THEN 'Giden' ELSE 'Gelen' END AS yon,
                  i.miktar, i.aciklama
           FROM Islem i
           LEFT JOIN Hesap h1 ON i.gonderen_hesap_id = h1.hesap_id
           LEFT JOIN Hesap h2 ON i.alici_hesap_id = h2.hesap_id
           WHERE h1.musteri_id = ? OR h2.musteri_id = ?
           ORDER BY i.islem_tarihi DESC LIMIT 200""", musteri_id, musteri_id, musteri_id)


def transfer(musteri_id, gonderen_id, alici_iban, tutar_text, tur, aciklama):
    """Havale/EFT: iki hesabin bakiyesi + Islem kaydi TEK transaction'da."""
    tutar = parse_amount(tutar_text)
    alici_iban = alici_iban.replace(" ", "").upper()
    with transaction() as cur:
        cur.execute("SELECT hesap_id FROM Hesap WHERE iban = ?", alici_iban)
        r = cur.fetchone()
        if not r:
            raise BankaHatasi("Alıcı IBAN bulunamadı.")
        alici_id = r.hesap_id
        if alici_id == gonderen_id:
            raise BankaHatasi("Aynı hesaba transfer yapılamaz.")
        # Kilitleri hep ayni sirada (hesap_id) al -> deadlock onlenir
        cur.execute("SELECT hesap_id, musteri_id, bakiye, durum, para_birimi FROM Hesap "
                    "WHERE hesap_id IN (?, ?) ORDER BY hesap_id FOR UPDATE",
                    gonderen_id, alici_id)
        h = {x.hesap_id: x for x in cur.fetchall()}
        g, a = h.get(gonderen_id), h[alici_id]
        if g is None or g.musteri_id != musteri_id:
            raise BankaHatasi("Gönderen hesap size ait değil.")
        if g.durum != "AKTIF" or a.durum != "AKTIF":
            raise BankaHatasi("Hesaplardan biri aktif değil.")
        if g.para_birimi != a.para_birimi:
            raise BankaHatasi("Para birimleri farklı hesaplar arasında transfer yapılamaz.")
        if g.bakiye < tutar:
            raise BankaHatasi("Yetersiz bakiye.")
        cur.execute("UPDATE Hesap SET bakiye = bakiye - ? WHERE hesap_id = ?", tutar, gonderen_id)
        cur.execute("UPDATE Hesap SET bakiye = bakiye + ? WHERE hesap_id = ?", tutar, alici_id)
        cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                    "VALUES (?, ?, ?, ?, ?)", gonderen_id, alici_id, tur, tutar, aciklama or None)


def para_yatir_cek(musteri_id, hesap_id, tutar_text, yatir):
    tutar = parse_amount(tutar_text)
    with transaction() as cur:
        cur.execute("SELECT bakiye, durum FROM Hesap WHERE hesap_id = ? AND musteri_id = ? FOR UPDATE",
                    hesap_id, musteri_id)
        r = cur.fetchone()
        if not r:
            raise BankaHatasi("Hesap bulunamadı.")
        if r.durum != "AKTIF":
            raise BankaHatasi("Hesap aktif değil.")
        if yatir:
            cur.execute("UPDATE Hesap SET bakiye = bakiye + ? WHERE hesap_id = ?", tutar, hesap_id)
            cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                        "VALUES (NULL, ?, 'PARA_YATIRMA', ?, 'Para yatırma')", hesap_id, tutar)
        else:
            if r.bakiye < tutar:
                raise BankaHatasi("Yetersiz bakiye.")
            cur.execute("UPDATE Hesap SET bakiye = bakiye - ? WHERE hesap_id = ?", tutar, hesap_id)
            cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                        "VALUES (?, NULL, 'PARA_CEKME', ?, 'Para çekme')", hesap_id, tutar)


def kredi_basvur(musteri_id, tutar_text, taksit):
    tutar = parse_amount(tutar_text)
    with transaction() as cur:
        cur.execute("INSERT INTO Kredi (musteri_id, ana_para, faiz_orani, taksit_sayisi, kalan_borc, "
                    "baslangic_tarihi, durum) VALUES (?, ?, ?, ?, ?, CURRENT_DATE, 'ONAY_BEKLIYOR')",
                    musteri_id, tutar, FAIZ_ORANI, int(taksit), tutar)


def kredilerim(musteri_id):
    return query("SELECT kredi_id, ana_para, faiz_orani, taksit_sayisi, kalan_borc, durum "
                 "FROM Kredi WHERE musteri_id = ? ORDER BY kredi_id DESC", musteri_id)


def kredi_taksit_ode(musteri_id, kredi_id, hesap_id, tutar_text):
    tutar = parse_amount(tutar_text)
    with transaction() as cur:
        cur.execute("SELECT kalan_borc, durum FROM Kredi WHERE kredi_id = ? AND musteri_id = ? FOR UPDATE",
                    kredi_id, musteri_id)
        k = cur.fetchone()
        if not k or k.durum != "AKTIF":
            raise BankaHatasi("Yalnızca aktif krediler için taksit ödenebilir.")
        if tutar > k.kalan_borc:
            raise BankaHatasi(f"Ödeme tutarı kalan borcu ({k.kalan_borc}) aşamaz.")
        cur.execute("SELECT bakiye, durum, para_birimi FROM Hesap WHERE hesap_id = ? AND musteri_id = ? FOR UPDATE",
                    hesap_id, musteri_id)
        h = cur.fetchone()
        if not h or h.durum != "AKTIF" or h.para_birimi != "TRY":
            raise BankaHatasi("Ödeme için aktif bir TRY hesabı seçin.")
        if h.bakiye < tutar:
            raise BankaHatasi("Yetersiz bakiye.")
        yeni_borc = k.kalan_borc - tutar
        yeni_durum = "KAPANDI" if yeni_borc == 0 else "AKTIF"
        cur.execute("UPDATE Hesap SET bakiye = bakiye - ? WHERE hesap_id = ?", tutar, hesap_id)
        cur.execute("UPDATE Kredi SET kalan_borc = ?, durum = ? WHERE kredi_id = ?",
                    yeni_borc, yeni_durum, kredi_id)
        cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                    "VALUES (?, NULL, 'PARA_CEKME', ?, ?)",
                    hesap_id, tutar, f"Kredi taksit ödemesi #{kredi_id}")


def kartlarim(musteri_id):
    return query("SELECT kart_id, kart_numarasi, limit_miktari, guncel_borc, son_kullanma_tarihi "
                 "FROM KrediKarti WHERE musteri_id = ? ORDER BY kart_id", musteri_id)


def kart_borc_ode(musteri_id, kart_id, hesap_id, tutar_text):
    tutar = parse_amount(tutar_text)
    with transaction() as cur:
        cur.execute("SELECT guncel_borc FROM KrediKarti WHERE kart_id = ? AND musteri_id = ? FOR UPDATE",
                    kart_id, musteri_id)
        kk = cur.fetchone()
        if not kk:
            raise BankaHatasi("Kredi kartı bulunamadı.")
        if kk.guncel_borc <= 0:
            raise BankaHatasi("Bu kartın ödenecek borcu yok.")
        if tutar > kk.guncel_borc:
            raise BankaHatasi(f"Ödeme tutarı güncel borcu ({kk.guncel_borc}) aşamaz.")
        cur.execute("SELECT bakiye, durum, para_birimi FROM Hesap WHERE hesap_id = ? AND musteri_id = ? FOR UPDATE",
                    hesap_id, musteri_id)
        h = cur.fetchone()
        if not h or h.durum != "AKTIF" or h.para_birimi != "TRY":
            raise BankaHatasi("Ödeme için aktif bir TRY hesabı seçin.")
        if h.bakiye < tutar:
            raise BankaHatasi("Yetersiz bakiye.")
        cur.execute("UPDATE Hesap SET bakiye = bakiye - ? WHERE hesap_id = ?", tutar, hesap_id)
        cur.execute("UPDATE KrediKarti SET guncel_borc = guncel_borc - ? WHERE kart_id = ?", tutar, kart_id)
        cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                    "VALUES (?, NULL, 'PARA_CEKME', ?, ?)",
                    hesap_id, tutar, f"Kredi kartı borç ödemesi #{kart_id}")


# ---------- Personel islemleri ----------
def subeler():
    return query("SELECT sube_id, sube_adi, sehir, adres, telefon FROM Sube ORDER BY sube_id")


def musteri_ara(terim):
    terim = terim.strip()
    return query("SELECT musteri_id, tc_kimlik_no, ad_soyad, sube_adi, hesap_sayisi, toplam_varlik "
                 "FROM vw_musteri_finansal_ozet WHERE tc_kimlik_no = ? OR ad_soyad LIKE ? "
                 "ORDER BY musteri_id LIMIT 200", terim, f"%{terim}%")


def musteri_ekle(tc, ad, soyad, email, telefon, adres, musteri_tipi, sube_id):
    tc = tc.strip()
    ad, soyad = ad.strip(), soyad.strip()
    email, telefon, adres = email.strip(), telefon.strip(), adres.strip()
    if len(tc) != 11 or not tc.isdigit():
        raise BankaHatasi("TC kimlik numarası 11 haneli rakam olmalıdır.")
    if not ad or not soyad or not email or not telefon:
        raise BankaHatasi("Ad, soyad, e-posta ve telefon zorunludur.")
    if musteri_tipi not in ("BIREYSEL", "KURUMSAL"):
        raise BankaHatasi("Geçersiz müşteri tipi.")
    with transaction() as cur:
        cur.execute("SELECT 1 FROM Musteri WHERE tc_kimlik_no = ? OR email = ?", tc, email)
        if cur.fetchone():
            raise BankaHatasi("Bu TC kimlik no veya e-posta zaten kayıtlı.")
        cur.execute(
            "INSERT INTO Musteri (tc_kimlik_no, ad, soyad, email, telefon, adres, musteri_tipi, sube_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            tc, ad, soyad, email, telefon, adres or None, musteri_tipi, int(sube_id))


def musteri_detay(musteri_id):
    return {
        "hesaplar": hesaplarim(musteri_id),
        "krediler": kredilerim(musteri_id),
        "kartlar": kartlarim(musteri_id),
    }


def bekleyen_krediler():
    return query("SELECT k.kredi_id, m.tc_kimlik_no, CONCAT(m.ad, ' ', m.soyad), k.ana_para, "
                 "k.taksit_sayisi, k.faiz_orani FROM Kredi k JOIN Musteri m ON k.musteri_id = m.musteri_id "
                 "WHERE k.durum = 'ONAY_BEKLIYOR' ORDER BY k.kredi_id")


def kredi_karar(kredi_id, onay):
    """Onay: Kredi durumu + musteri hesabina para + Islem kaydi TEK transaction'da."""
    with transaction() as cur:
        cur.execute("SELECT musteri_id, ana_para, durum FROM Kredi WHERE kredi_id = ? FOR UPDATE", kredi_id)
        k = cur.fetchone()
        if not k or k.durum != "ONAY_BEKLIYOR":
            raise BankaHatasi("Bu başvuru zaten sonuçlandırılmış.")
        if not onay:
            cur.execute("UPDATE Kredi SET durum = 'REDDEDILDI' WHERE kredi_id = ?", kredi_id)
            return
        cur.execute("SELECT hesap_id FROM Hesap WHERE musteri_id = ? AND hesap_tur = 'VADESIZ' "
                    "AND durum = 'AKTIF' AND para_birimi = 'TRY' ORDER BY hesap_id LIMIT 1 FOR UPDATE",
                    k.musteri_id)
        h = cur.fetchone()
        if not h:
            raise BankaHatasi("Müşterinin kredinin yatırılacağı aktif vadesiz TRY hesabı yok.")
        cur.execute("UPDATE Kredi SET durum = 'AKTIF', baslangic_tarihi = CURRENT_DATE WHERE kredi_id = ?", kredi_id)
        cur.execute("UPDATE Hesap SET bakiye = bakiye + ? WHERE hesap_id = ?", k.ana_para, h.hesap_id)
        cur.execute("INSERT INTO Islem (gonderen_hesap_id, alici_hesap_id, islem_turu, miktar, aciklama) "
                    "VALUES (NULL, ?, 'PARA_YATIRMA', ?, ?)",
                    h.hesap_id, k.ana_para, f"Kredi kullandırımı #{kredi_id}")


# ---------- Admin raporlari ve yonetim ----------
def genel_ozet():
    r = query(
        "SELECT "
        "(SELECT COALESCE(SUM(bakiye), 0) FROM Hesap WHERE durum = 'AKTIF' AND para_birimi = 'TRY'), "
        "(SELECT COALESCE(AVG(bakiye), 0) FROM Hesap WHERE durum = 'AKTIF' AND para_birimi = 'TRY'), "
        "(SELECT COALESCE(SUM(kalan_borc), 0) FROM Kredi WHERE durum = 'AKTIF'), "
        "(SELECT COALESCE(AVG(kalan_borc), 0) FROM Kredi WHERE durum = 'AKTIF')"
    )[0]
    return r[0], r[1], r[2], r[3]


def sube_istatistik():
    return query("SELECT sube_adi, sehir, toplam_islem_adedi, toplam_hacim "
                 "FROM vw_sube_islem_performansi ORDER BY toplam_hacim DESC")


def sube_ekle(sube_adi, sehir, adres, telefon):
    sube_adi, sehir = sube_adi.strip(), sehir.strip()
    if not sube_adi or not sehir:
        raise BankaHatasi("Şube adı ve şehir zorunludur.")
    with transaction() as cur:
        cur.execute("INSERT INTO Sube (sube_adi, sehir, adres, telefon) VALUES (?, ?, ?, ?)",
                    sube_adi, sehir, adres.strip() or None, telefon.strip() or None)


def hacim_raporu(bas_text, bit_text):
    try:
        bas = datetime.strptime(bas_text.strip(), "%Y-%m-%d").date()
        bit = datetime.strptime(bit_text.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise BankaHatasi("Tarihleri YYYY-AA-GG biçiminde girin (örn. 2026-01-31).")
    return query("SELECT islem_turu, COUNT(*), COALESCE(SUM(miktar), 0) FROM Islem "
                 "WHERE islem_tarihi >= ? AND islem_tarihi < ? GROUP BY islem_turu ORDER BY 3 DESC",
                 bas, bit + timedelta(days=1))


def personel_listesi():
    return query("SELECT p.personel_id, CONCAT(p.ad, ' ', p.soyad), p.gorev, p.maas, s.sube_adi "
                 "FROM Personel p JOIN Sube s ON p.sube_id = s.sube_id ORDER BY p.personel_id")


def personel_ekle(ad, soyad, gorev, maas_text, sube_id):
    ad, soyad, gorev = ad.strip(), soyad.strip(), gorev.strip()
    if not ad or not soyad or not gorev:
        raise BankaHatasi("Ad, soyad ve görev zorunludur.")
    maas = parse_amount(maas_text)
    with transaction() as cur:
        cur.execute("INSERT INTO Personel (ad, soyad, gorev, maas, sube_id) VALUES (?, ?, ?, ?, ?)",
                    ad, soyad, gorev, maas, int(sube_id))


def personel_guncelle(personel_id, gorev, maas_text, sube_id):
    gorev = gorev.strip()
    if not gorev:
        raise BankaHatasi("Görev boş bırakılamaz.")
    maas = parse_amount(maas_text)
    with transaction() as cur:
        cur.execute("UPDATE Personel SET gorev = ?, maas = ?, sube_id = ? WHERE personel_id = ?",
                    gorev, maas, int(sube_id), int(personel_id))