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

    # Hesaplarim
    f = ttk.Frame(nb, padding=10)
    nb.add(f, text="Hesaplarım")
    acc = make_tree(f, ("ID", "IBAN", "Tür", "Bakiye", "PB", "Durum"), (50, 250, 90, 130, 50, 80), 10)
    bar = ttk.Frame(f)
    bar.pack(fill="x", pady=8)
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

    # Havale / EFT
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

    # Islem gecmisi
    h = ttk.Frame(nb, padding=10)
    nb.add(h, text="İşlem Geçmişi")
    hist = make_tree(h, ("Tarih", "Tür", "Yön", "Tutar", "Açıklama"), (160, 120, 70, 120, 300))

    # Krediler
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
                      (50, 130, 70, 70, 130, 130))

    def refresh():
        rows = sv.hesaplarim(mid)
        fill(acc, rows)
        hesap_map.clear()
        for r in rows:
            if r.durum == "AKTIF":
                hesap_map[f"{r.iban}  ({fmt(r.bakiye)} {r.para_birimi})"] = r.hesap_id
        src["values"] = list(hesap_map)
        if hesap_map:
            src.current(0)
        fill(hist, sv.islem_gecmisi(mid))
        fill(loans, sv.kredilerim(mid))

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

    ttk.Button(bar, text="Ara", command=ara).pack(side="left")
    q.bind("<Return>", lambda e: ara())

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
    f = ttk.Frame(nb, padding=10)
    nb.add(f, text="Genel Rapor")
    lbl = ttk.Label(f, text="", font=("Segoe UI", 11, "bold"))
    lbl.pack(anchor="w", pady=6)
    br = make_tree(f, ("Şube", "Şehir", "İşlem Adedi", "Toplam Hacim"), (200, 120, 110, 160), 10)

    def yukle():
        ok, (mev, borc) = guard(sv.genel_ozet)
        if not ok:
            return
        lbl.config(text=f"Toplam Mevduat: {fmt(mev)} TL     Toplam Kredi Borcu: {fmt(borc)} TL")
        ok, rows = guard(sv.sube_istatistik)
        if ok:
            fill(br, rows)

    ttk.Button(f, text="Yenile", command=yukle).pack(anchor="w", pady=4)
    yukle()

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

    p = ttk.Frame(nb, padding=10)
    nb.add(p, text="Personel")
    pt = make_tree(p, ("ID", "Ad Soyad", "Görev", "Maaş", "Şube"), (50, 180, 140, 120, 180))
    ok, rows = guard(sv.personel_listesi)
    if ok:
        fill(pt, rows)


# ---------- Ana uygulama ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bankacılık Yönetim Sistemi")
        self.geometry("920x560")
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
