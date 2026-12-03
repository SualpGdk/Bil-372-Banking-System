"""Sunum katmani: Tkinter arayuzu. SQL icermez, yalnizca services.py'yi cagirir."""
import tkinter as tk
from decimal import Decimal
from tkinter import messagebox, ttk

import services as sv
from services import BankaHatasi


# ---------- Yardimcilar ----------
def fmt(v):
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return f"{v:,.2f}"
    return str(v)


def make_tree(parent, cols, widths, height=12):
    wrap = ttk.Frame(parent)
    wrap.pack(fill="both", expand=True)
    t = ttk.Treeview(wrap, columns=cols, show="headings", height=height)
    for c, w in zip(cols, widths):
        t.heading(c, text=c)
        t.column(c, width=w, anchor="w")
    sb = ttk.Scrollbar(wrap, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    return t


def fill(tree, rows):
    tree.delete(*tree.get_children())
    for r in rows:
        tree.insert("", "end", values=[fmt(v) for v in r])


def selected_id(tree):
    sel = tree.selection()
    if not sel:
        messagebox.showinfo("Seçim", "Önce listeden bir satır seçin.")
        return None
    return int(tree.item(sel[0])["values"][0])


def guard(fn, *args):
    """Servis cagrisini hata yakalayarak calistirir -> (basarili_mi, sonuc)."""
    try:
        return True, fn(*args)
    except BankaHatasi as e:
        messagebox.showwarning("Uyarı", str(e))
    except Exception as e:
        messagebox.showerror("Hata", f"Beklenmeyen hata (işlem geri alındı):\n{e}")
    return False, None


# ---------- Musteri sekmeleri ----------
def customer_tabs(nb, user):
    mid = user["musteri_id"]
    hesap_map = {}
    try_hesap_map = {}

    # 1. Hesaplarim
    f = ttk.Frame(nb, padding=10)
    nb.add(f, text="Hesaplarım")
    acc = make_tree(f, ("ID", "IBAN", "Tür", "Bakiye", "PB", "Durum"), (50, 250, 90, 130, 50, 80), 9)

    bar = ttk.Frame(f)
    bar.pack(fill="x", pady=6)
    ttk.Label(bar, text="Tutar:").pack(side="left")
    amt = ttk.Entry(bar, width=14)
    amt.pack(side="left", padx=5)

    def move(yatir):
        hid = selected_id(acc)
        if hid is None:
            return
        ok, _ = guard(sv.para_yatir_cek, mid, hid, amt.get(), yatir)
        if ok:
            amt.delete(0, "end")
            refresh()
            messagebox.showinfo("Başarılı", "İşlem tamamlandı.")

    ttk.Button(bar, text="Para Yatır", command=lambda: move(True)).pack(side="left", padx=3)
    ttk.Button(bar, text="Para Çek", command=lambda: move(False)).pack(side="left", padx=3)

    open_bar = ttk.Frame(f)
    open_bar.pack(fill="x", pady=4)
    ttk.Label(open_bar, text="Yeni Hesap — Tür:").pack(side="left")
    y_tur = ttk.Combobox(open_bar, state="readonly", values=("VADESIZ", "VADELI", "DOVIZ"), width=10)
    y_tur.current(0)
    y_tur.pack(side="left", padx=5)
    ttk.Label(open_bar, text="PB:").pack(side="left")
    y_pb = ttk.Combobox(open_bar, state="readonly", values=("TRY", "USD", "EUR"), width=6)
    y_pb.current(0)
    y_pb.pack(side="left", padx=5)

    def yeni_hesap():
        ok, iban_no = guard(sv.hesap_ac, mid, y_tur.get(), y_pb.get())
        if ok:
            refresh()
            messagebox.showinfo("Başarılı", f"Yeni hesap açıldı.\nIBAN: {iban_no}")

    ttk.Button(open_bar, text="Hesap Aç", command=yeni_hesap).pack(side="left", padx=6)

    # 2. Havale / EFT
    t = ttk.Frame(nb, padding=20)
    nb.add(t, text="Havale / EFT")
    ttk.Label(t, text="Gönderen hesap").grid(row=0, column=0, sticky="w", pady=5)
    src = ttk.Combobox(t, state="readonly", width=48)
    src.grid(row=0, column=1, pady=5)
    ttk.Label(t, text="Alıcı IBAN").grid(row=1, column=0, sticky="w", pady=5)
    iban = ttk.Entry(t, width=50)
    iban.grid(row=1, column=1, pady=5)
    ttk.Label(t, text="Tutar").grid(row=2, column=0, sticky="w", pady=5)
    tutar = ttk.Entry(t, width=20)
    tutar.grid(row=2, column=1, sticky="w", pady=5)
    ttk.Label(t, text="İşlem türü").grid(row=3, column=0, sticky="w", pady=5)
    tur = ttk.Combobox(t, state="readonly", values=("HAVALE", "EFT"), width=12)
    tur.current(0)
    tur.grid(row=3, column=1, sticky="w", pady=5)
    ttk.Label(t, text="Açıklama").grid(row=4, column=0, sticky="w", pady=5)
    acik = ttk.Entry(t, width=50)
    acik.grid(row=4, column=1, pady=5)

    def gonder():
        if not src.get():
            messagebox.showinfo("Seçim", "Gönderen hesap seçin.")
            return
        ok, _ = guard(sv.transfer, mid, hesap_map[src.get()], iban.get(), tutar.get(), tur.get(), acik.get())
        if ok:
            for e in (iban, tutar, acik):
                e.delete(0, "end")
            refresh()
            messagebox.showinfo("Başarılı", "Transfer tamamlandı.")

    ttk.Button(t, text="Gönder", command=gonder).grid(row=5, column=1, sticky="w", pady=15)

    # 3. Islem gecmisi
    h = ttk.Frame(nb, padding=10)
    nb.add(h, text="İşlem Geçmişi")
    hist = make_tree(h, ("Tarih", "Tür", "Yön", "Tutar", "Açıklama"), (160, 120, 70, 120, 300))

    # 4. Krediler
    k = ttk.Frame(nb, padding=10)
    nb.add(k, text="Kredi")
    form = ttk.Frame(k)
    form.pack(fill="x", pady=6)
    ttk.Label(form, text="Tutar:").pack(side="left")
    k_tutar = ttk.Entry(form, width=14)
    k_tutar.pack(side="left", padx=5)
    ttk.Label(form, text="Taksit:").pack(side="left")
    k_taksit = ttk.Combobox(form, state="readonly", values=(6, 12, 24, 36), width=5)
    k_taksit.current(1)
    k_taksit.pack(side="left", padx=5)

    def basvur():
        ok, _ = guard(sv.kredi_basvur, mid, k_tutar.get(), k_taksit.get())
        if ok:
            k_tutar.delete(0, "end")
            refresh()
            messagebox.showinfo("Başarılı", "Başvurunuz alındı, personel onayı bekleniyor.")

    ttk.Button(form, text="Kredi Başvurusu Yap", command=basvur).pack(side="left", padx=8)
    loans = make_tree(k, ("ID", "Ana Para", "Faiz %", "Taksit", "Kalan Borç", "Durum"),
                      (50, 130, 70, 70, 130, 130), 9)

    pay_k = ttk.Frame(k)
    pay_k.pack(fill="x", pady=6)
    ttk.Label(pay_k, text="Ödeme Hesabı (TRY):").pack(side="left")
    k_hesap = ttk.Combobox(pay_k, state="readonly", width=40)
    k_hesap.pack(side="left", padx=5)
    ttk.Label(pay_k, text="Tutar:").pack(side="left")
    k_ode_tutar = ttk.Entry(pay_k, width=12)
    k_ode_tutar.pack(side="left", padx=5)

    def taksit_ode():
        kid = selected_id(loans)
        if kid is None or not k_hesap.get():
            return
        ok, _ = guard(sv.kredi_taksit_ode, mid, kid, try_hesap_map[k_hesap.get()], k_ode_tutar.get())
        if ok:
            k_ode_tutar.delete(0, "end")
            refresh()
            messagebox.showinfo("Başarılı", "Kredi taksit ödemesi yapıldı.")

    ttk.Button(pay_k, text="Seçili Krediye Öde", command=taksit_ode).pack(side="left", padx=6)

    # 5. Kredi Kartlari
    cc = ttk.Frame(nb, padding=10)
    nb.add(cc, text="Kredi Kartları")
    cards = make_tree(cc, ("ID", "Kart Numarası", "Limit", "Güncel Borç", "SKT"),
                      (50, 180, 130, 130, 80), 9)
    pay_cc = ttk.Frame(cc)
    pay_cc.pack(fill="x", pady=8)
    ttk.Label(pay_cc, text="Ödeme Hesabı (TRY):").pack(side="left")
    cc_hesap = ttk.Combobox(pay_cc, state="readonly", width=40)
    cc_hesap.pack(side="left", padx=5)
    ttk.Label(pay_cc, text="Tutar:").pack(side="left")
    cc_tutar = ttk.Entry(pay_cc, width=12)
    cc_tutar.pack(side="left", padx=5)

    def kart_ode():
        cid = selected_id(cards)
        if cid is None or not cc_hesap.get():
            return
        ok, _ = guard(sv.kart_borc_ode, mid, cid, try_hesap_map[cc_hesap.get()], cc_tutar.get())
        if ok:
            cc_tutar.delete(0, "end")
            refresh()
            messagebox.showinfo("Başarılı", "Kart borç ödemesi tamamlandı.")

    ttk.Button(pay_cc, text="Seçili Kart Borcunu Öde", command=kart_ode).pack(side="left", padx=6)

    # 6. Profilim
    pr = ttk.Frame(nb, padding=20)
    nb.add(pr, text="Profilim")
    p_info = ttk.Label(pr, text="", font=("Segoe UI", 10, "bold"))
    p_info.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
    ttk.Label(pr, text="E-posta").grid(row=1, column=0, sticky="w", pady=5)
    p_email = ttk.Entry(pr, width=40)
    p_email.grid(row=1, column=1, pady=5)
    ttk.Label(pr, text="Telefon").grid(row=2, column=0, sticky="w", pady=5)
    p_tel = ttk.Entry(pr, width=40)
    p_tel.grid(row=2, column=1, pady=5)
    ttk.Label(pr, text="Adres").grid(row=3, column=0, sticky="w", pady=5)
    p_adr = ttk.Entry(pr, width=40)
    p_adr.grid(row=3, column=1, pady=5)

    def kaydet_profil():
        ok, _ = guard(sv.profil_guncelle, mid, p_email.get(), p_tel.get(), p_adr.get())
        if ok:
            refresh()
            messagebox.showinfo("Başarılı", "İletişim bilgileriniz güncellendi.")

    ttk.Button(pr, text="Bilgileri Güncelle", command=kaydet_profil).grid(row=4, column=1, sticky="w", pady=12)

    def refresh():
        rows = sv.hesaplarim(mid)
        fill(acc, rows)
        hesap_map.clear()
        try_hesap_map.clear()
        for r in rows:
            if r.durum == "AKTIF":
                label = f"{r.iban}  ({fmt(r.bakiye)} {r.para_birimi})"
                hesap_map[label] = r.hesap_id
                if r.para_birimi == "TRY":
                    try_hesap_map[label] = r.hesap_id
        src["values"] = list(hesap_map)
        if hesap_map:
            src.current(0)
        for cb in (k_hesap, cc_hesap):
            cb["values"] = list(try_hesap_map)
            if try_hesap_map:
                cb.current(0)
        fill(hist, sv.islem_gecmisi(mid))
        fill(loans, sv.kredilerim(mid))
        fill(cards, sv.kartlarim(mid))
        prof = sv.profil_getir(mid)
        p_info.config(text=f"{prof.ad} {prof.soyad}  |  TC: {prof.tc_kimlik_no}  |  Tip: {prof.musteri_tipi}")
        for entry, val in ((p_email, prof.email), (p_tel, prof.telefon), (p_adr, prof.adres or "")):
            entry.delete(0, "end")
            entry.insert(0, val)

    guard(refresh)


# ---------- Personel sekmeleri ----------
def personel_tabs(nb):
    f = ttk.Frame(nb, padding=10)
    nb.add(f, text="Müşteri Arama")
    bar = ttk.Frame(f)
    bar.pack(fill="x", pady=6)
    ttk.Label(bar, text="TC veya Ad Soyad:").pack(side="left")
    q = ttk.Entry(bar, width=28)
    q.pack(side="left", padx=5)
    res = make_tree(f, ("ID", "TC", "Ad Soyad", "Şube", "Hesap Sayısı", "Toplam Varlık"),
                    (50, 110, 180, 170, 90, 130))

    def ara():
        ok, rows = guard(sv.musteri_ara, q.get())
        if ok:
            fill(res, rows)

    def detay():
        mid = selected_id(res)
        if mid is None:
            return
        ok, d = guard(sv.musteri_detay, mid)
        if not ok:
            return
        win = tk.Toplevel(nb)
        win.title(f"Müşteri #{mid} — Hesap ve Borç Detayı")
        win.geometry("760x480")
        dnb = ttk.Notebook(win)
        dnb.pack(fill="both", expand=True, padx=8, pady=8)

        t1 = ttk.Frame(dnb, padding=8)
        dnb.add(t1, text="Hesaplar")
        fill(make_tree(t1, ("ID", "IBAN", "Tür", "Bakiye", "PB", "Durum"), (50, 240, 80, 120, 50, 80)), d["hesaplar"])

        t2 = ttk.Frame(dnb, padding=8)
        dnb.add(t2, text="Krediler")
        fill(make_tree(t2, ("ID", "Ana Para", "Faiz %", "Taksit", "Kalan Borç", "Durum"),
                       (50, 120, 70, 70, 120, 120)), d["krediler"])

        t3 = ttk.Frame(dnb, padding=8)
        dnb.add(t3, text="Kredi Kartları")
        fill(make_tree(t3, ("ID", "Kart No", "Limit", "Güncel Borç", "SKT"),
                       (50, 180, 120, 120, 80)), d["kartlar"])

    def yeni_musteri_pencere():
        ok, s_rows = guard(sv.subeler)
        if not ok or not s_rows:
            return
        sube_map = {f"{r.sube_id} - {r.sube_adi} ({r.sehir})": r.sube_id for r in s_rows}
        win = tk.Toplevel(nb)
        win.title("Yeni Müşteri Kaydı")
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill="both", expand=True)
        fields = {}
        for i, (lbl, key) in enumerate([
            ("TC Kimlik No (11 hane)", "tc"), ("Ad", "ad"), ("Soyad", "soyad"),
            ("E-posta", "email"), ("Telefon", "tel"), ("Adres", "adres")
        ]):
            ttk.Label(frm, text=lbl).grid(row=i, column=0, sticky="w", pady=4)
            e = ttk.Entry(frm, width=32)
            e.grid(row=i, column=1, pady=4, padx=6)
            fields[key] = e
        ttk.Label(frm, text="Müşteri Tipi").grid(row=6, column=0, sticky="w", pady=4)
        tip = ttk.Combobox(frm, state="readonly", values=("BIREYSEL", "KURUMSAL"), width=29)
        tip.current(0)
        tip.grid(row=6, column=1, pady=4, padx=6)
        ttk.Label(frm, text="Şube").grid(row=7, column=0, sticky="w", pady=4)
        sb_cb = ttk.Combobox(frm, state="readonly", values=list(sube_map), width=29)
        sb_cb.current(0)
        sb_cb.grid(row=7, column=1, pady=4, padx=6)

        def kaydet():
            ok2, _ = guard(
                sv.musteri_ekle, fields["tc"].get(), fields["ad"].get(), fields["soyad"].get(),
                fields["email"].get(), fields["tel"].get(), fields["adres"].get(),
                tip.get(), sube_map[sb_cb.get()]
            )
            if ok2:
                win.destroy()
                ara()
                messagebox.showinfo("Başarılı", "Yeni müşteri kaydedildi.")

        ttk.Button(frm, text="Kaydet", command=kaydet).grid(row=8, column=1, sticky="e", pady=10)

    ttk.Button(bar, text="Ara", command=ara).pack(side="left", padx=3)
    ttk.Button(bar, text="Hesap/Borç Detayı", command=detay).pack(side="left", padx=3)
    ttk.Button(bar, text="Yeni Müşteri", command=yeni_musteri_pencere).pack(side="left", padx=3)
    q.bind("<Return>", lambda e: ara())

    # Kredi Basvurulari
    g = ttk.Frame(nb, padding=10)
    nb.add(g, text="Kredi Başvuruları")
    pend = make_tree(g, ("ID", "TC", "Müşteri", "Tutar", "Taksit", "Faiz %"), (50, 110, 200, 130, 70, 70), 10)
    bar2 = ttk.Frame(g)
    bar2.pack(fill="x", pady=8)

    def yukle():
        ok, rows = guard(sv.bekleyen_krediler)
        if ok:
            fill(pend, rows)

    def karar(onay):
        kid = selected_id(pend)
        if kid is None:
            return
        ok, _ = guard(sv.kredi_karar, kid, onay)
        if ok:
            yukle()
            messagebox.showinfo("Başarılı", "Kredi onaylandı ve hesaba yatırıldı." if onay else "Başvuru reddedildi.")

    ttk.Button(bar2, text="Onayla", command=lambda: karar(True)).pack(side="left", padx=3)
    ttk.Button(bar2, text="Reddet", command=lambda: karar(False)).pack(side="left", padx=3)
    ttk.Button(bar2, text="Yenile", command=yukle).pack(side="left", padx=3)
    yukle()


# ---------- Admin sekmeleri ----------
def admin_tabs(nb):
    # 1. Genel Rapor
    f = ttk.Frame(nb, padding=10)
    nb.add(f, text="Genel Rapor")
    lbl = ttk.Label(f, text="", font=("Segoe UI", 10, "bold"))
    lbl.pack(anchor="w", pady=6)
    br = make_tree(f, ("Şube", "Şehir", "İşlem Adedi", "Toplam Hacim"), (200, 120, 110, 160), 10)

    def yukle():
        ok, res = guard(sv.genel_ozet)
        if not ok:
            return
        mev_sum, mev_avg, borc_sum, borc_avg = res
        lbl.config(
            text=(f"Toplam Mevduat (TRY): {fmt(mev_sum)} TL (Ort: {fmt(mev_avg)} TL)   |   "
                  f"Aktif Kredi Borcu: {fmt(borc_sum)} TL (Ort: {fmt(borc_avg)} TL)")
        )
        ok, rows = guard(sv.sube_istatistik)
        if ok:
            fill(br, rows)

    ttk.Button(f, text="Yenile", command=yukle).pack(anchor="w", pady=4)
    yukle()

    # 2. Islem Hacmi
    v = ttk.Frame(nb, padding=10)
    nb.add(v, text="İşlem Hacmi")
    bar = ttk.Frame(v)
    bar.pack(fill="x", pady=6)
    ttk.Label(bar, text="Başlangıç (YYYY-AA-GG):").pack(side="left")
    b1 = ttk.Entry(bar, width=12)
    b1.insert(0, "2026-01-01")
    b1.pack(side="left", padx=5)
    ttk.Label(bar, text="Bitiş:").pack(side="left")
    b2 = ttk.Entry(bar, width=12)
    b2.insert(0, "2026-12-31")
    b2.pack(side="left", padx=5)
    vol = make_tree(v, ("İşlem Türü", "Adet", "Toplam Tutar"), (180, 100, 160), 10)

    def rapor():
        ok, rows = guard(sv.hacim_raporu, b1.get(), b2.get())
        if ok:
            fill(vol, rows)

    ttk.Button(bar, text="Raporla", command=rapor).pack(side="left", padx=5)

    # 3. Subeler
    sb_tab = ttk.Frame(nb, padding=10)
    nb.add(sb_tab, text="Şubeler")
    sb_tree = make_tree(sb_tab, ("ID", "Şube Adı", "Şehir", "Adres", "Telefon"), (50, 180, 110, 260, 120), 9)
    sb_bar = ttk.Frame(sb_tab)
    sb_bar.pack(fill="x", pady=8)
    s_ad = ttk.Entry(sb_bar, width=18)
    s_seh = ttk.Entry(sb_bar, width=12)
    s_adr = ttk.Entry(sb_bar, width=22)
    s_tel = ttk.Entry(sb_bar, width=13)
    for txt, ent in (("Ad:", s_ad), ("Şehir:", s_seh), ("Adres:", s_adr), ("Tel:", s_tel)):
        ttk.Label(sb_bar, text=txt).pack(side="left")
        ent.pack(side="left", padx=3)

    def load_subeler():
        ok, rows = guard(sv.subeler)
        if ok:
            fill(sb_tree, rows)

    def add_sube():
        ok, _ = guard(sv.sube_ekle, s_ad.get(), s_seh.get(), s_adr.get(), s_tel.get())
        if ok:
            for e in (s_ad, s_seh, s_adr, s_tel):
                e.delete(0, "end")
            load_subeler()
            messagebox.showinfo("Başarılı", "Yeni şube eklendi.")

    ttk.Button(sb_bar, text="Şube Ekle", command=add_sube).pack(side="left", padx=5)
    load_subeler()

    # 4. Personel
    p = ttk.Frame(nb, padding=10)
    nb.add(p, text="Personel")
    pt = make_tree(p, ("ID", "Ad Soyad", "Görev", "Maaş", "Şube"), (50, 180, 140, 120, 180), 9)
    pbar = ttk.Frame(p)
    pbar.pack(fill="x", pady=8)

    def load_personel():
        ok, rows = guard(sv.personel_listesi)
        if ok:
            fill(pt, rows)

    def personel_form(guncelle=False):
        pid = selected_id(pt) if guncelle else None
        if guncelle and pid is None:
            return
        ok, s_rows = guard(sv.subeler)
        if not ok or not s_rows:
            return
        sube_map = {f"{r.sube_id} - {r.sube_adi}": r.sube_id for r in s_rows}
        win = tk.Toplevel(nb)
        win.title("Personel Güncelle" if guncelle else "Yeni Personel Ekle")
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill="both", expand=True)
        row = 0
        e_ad = e_soy = None
        if not guncelle:
            ttk.Label(frm, text="Ad").grid(row=row, column=0, sticky="w", pady=4)
            e_ad = ttk.Entry(frm, width=26)
            e_ad.grid(row=row, column=1, pady=4)
            row += 1
            ttk.Label(frm, text="Soyad").grid(row=row, column=0, sticky="w", pady=4)
            e_soy = ttk.Entry(frm, width=26)
            e_soy.grid(row=row, column=1, pady=4)
            row += 1
        ttk.Label(frm, text="Görev").grid(row=row, column=0, sticky="w", pady=4)
        e_gor = ttk.Entry(frm, width=26)
        e_gor.grid(row=row, column=1, pady=4)
        row += 1
        ttk.Label(frm, text="Maaş").grid(row=row, column=0, sticky="w", pady=4)
        e_maas = ttk.Entry(frm, width=26)
        e_maas.grid(row=row, column=1, pady=4)
        row += 1
        ttk.Label(frm, text="Şube").grid(row=row, column=0, sticky="w", pady=4)
        cb_sb = ttk.Combobox(frm, state="readonly", values=list(sube_map), width=23)
        cb_sb.current(0)
        cb_sb.grid(row=row, column=1, pady=4)
        row += 1

        def kaydet():
            if guncelle:
                ok2, _ = guard(sv.personel_guncelle, pid, e_gor.get(), e_maas.get(), sube_map[cb_sb.get()])
            else:
                ok2, _ = guard(sv.personel_ekle, e_ad.get(), e_soy.get(), e_gor.get(), e_maas.get(), sube_map[cb_sb.get()])
            if ok2:
                win.destroy()
                load_personel()
                messagebox.showinfo("Başarılı", "Personel bilgisi kaydedildi.")

        ttk.Button(frm, text="Kaydet", command=kaydet).grid(row=row, column=1, sticky="e", pady=10)

    ttk.Button(pbar, text="Yeni Personel Ekle", command=lambda: personel_form(False)).pack(side="left", padx=3)
    ttk.Button(pbar, text="Seçili Personeli Güncelle", command=lambda: personel_form(True)).pack(side="left", padx=3)
    ttk.Button(pbar, text="Yenile", command=load_personel).pack(side="left", padx=3)
    load_personel()


# ---------- Ana uygulama ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bankacılık Yönetim Sistemi")
        self.geometry("960x580")
        self.show_login()

    def clear(self):
        for w in self.winfo_children():
            w.destroy()

    def show_login(self):
        self.clear()
        f = ttk.Frame(self, padding=30)
        f.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(f, text="Bankacılık Yönetim Sistemi", font=("Segoe UI", 16, "bold")).grid(
            row=0, column=0, columnspan=2, pady=12)
        ttk.Label(f, text="Kullanıcı adı").grid(row=1, column=0, sticky="w", pady=4)
        u = ttk.Entry(f, width=24)
        u.grid(row=1, column=1, pady=4)
        ttk.Label(f, text="Parola").grid(row=2, column=0, sticky="w", pady=4)
        p = ttk.Entry(f, width=24, show="*")
        p.grid(row=2, column=1, pady=4)

        def giris(event=None):
            ok, user = guard(sv.login, u.get().strip(), p.get())
            if ok:
                self.show_main(user)

        ttk.Button(f, text="Giriş", command=giris).grid(row=3, column=1, sticky="e", pady=10)
        u.focus()
        self.bind("<Return>", giris)

    def show_main(self, user):
        self.unbind("<Return>")
        self.clear()
        top = ttk.Frame(self, padding=(10, 6))
        top.pack(fill="x")
        ttk.Label(top, text=f"{user['ad']}  [{user['rol']}]", font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(top, text="Çıkış", command=self.show_login).pack(side="right")
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        if user["rol"] == "MUSTERI":
            customer_tabs(nb, user)
        elif user["rol"] == "PERSONEL":
            personel_tabs(nb)
        else:
            admin_tabs(nb)
            personel_tabs(nb)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()