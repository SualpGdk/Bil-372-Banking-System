"""Is mantigi katmani (MySQL 8): tum SQL burada, arayuz (app.py) SQL bilmez."""
import hashlib
import hmac
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from db import query, transaction

FAIZ_ORANI = Decimal("2.49")


class BankaHatasi(Exception):
    """Kullaniciya gosterilecek is kurali hatasi."""


# ---------- Parola / giris ----------
def hash_password(parola):
    # Bankacilik_Sistemi_1.sql'deki SHA2(parola, 256) ile ayni sonucu uretir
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


# ---------- Musteri islemleri ----------
def hesaplarim(musteri_id):
    return query("SELECT hesap_id, iban, hesap_tur, bakiye, para_birimi, durum "
                 "FROM Hesap WHERE musteri_id = ? ORDER BY hesap_id", musteri_id)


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


# ---------- Personel islemleri ----------
def musteri_ara(terim):
    terim = terim.strip()
    return query("SELECT musteri_id, tc_kimlik_no, ad_soyad, sube_adi, hesap_sayisi, toplam_varlik "
                 "FROM vw_musteri_finansal_ozet WHERE tc_kimlik_no = ? OR ad_soyad LIKE ? "
                 "ORDER BY musteri_id LIMIT 200", terim, f"%{terim}%")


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


# ---------- Admin raporlari ----------
def genel_ozet():
    r = query("SELECT (SELECT COALESCE(SUM(bakiye), 0) FROM Hesap WHERE durum = 'AKTIF'), "
              "(SELECT COALESCE(SUM(kalan_borc), 0) FROM Kredi WHERE durum = 'AKTIF')")[0]
    return r[0], r[1]


def sube_istatistik():
    return query("SELECT sube_adi, sehir, toplam_islem_adedi, toplam_hacim "
                 "FROM vw_sube_islem_performansi ORDER BY toplam_hacim DESC")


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
