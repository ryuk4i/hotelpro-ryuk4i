# LIK-03 — Folio, pajak "++" & jurnal yang cocok dengan hitungan manual

**Modul:** `hotel` · **Varian:** A (Harga nett) · **Database uji:** `hotel_folio3`
**Tanggal:** 17 Desember 2026 · **Penguji:** TriRahayu
**Referensi:** `docs/PRD.md` §6A, bacaan Pertemuan 4

---

## 1. Aturan yang diuji (dikutip dari PRD §6A)
- Pajak memakai `account.tax`: **Service Charge** (urutan 1, memengaruhi dasar pajak berikutnya) lalu **PBJT** (urutan 2). Tarif tidak ditulis di kode.
- Total "++" = 1,1 × 1,1 = **1,21** (PBJT dari harga + service).
- **[Varian A]** Tipe kamar `is_nett`: harga malam sudah termasuk service & PBJT → dipecah mundur menjadi DPP, service, PBJT.
- Invoice hanya dari baris yang belum ditagih; tiap baris ditandai `invoiced` agar tidak tertagih dua kali.

## 2. Reservasi uji
- Tipe kamar **Deluxe** (harga "++"), 1 kamar, tamu uji.
- **2 malam** dengan tarif berbeda: malam 1 = Rp600.000, malam 2 = Rp720.000.
- **1 charge folio**: Rp100.000 (dikenai Service + PBJT).
- DPP = 600.000 + 720.000 + 100.000 = **Rp1.420.000**.

## 3. Tabel cocok-cocokan

**Cara hitung manual:**
- Subtotal (DPP) = jumlah semua baris = 1.420.000.
- Service 10% = 10% × DPP = 142.000.
- PBJT 10% = 10% × (DPP + Service) = 10% × 1.562.000 = 156.200.
- Total = DPP + Service + PBJT = 1.718.200.

| Komponen | Hitungan manual | Ringkasan reservasi | Invoice | Jurnal | Cocok? |
|---|---|---|---|---|---|
| Subtotal (DPP) | 1.420.000 | 1.420.000 | 1.420.000 | 1.420.000 (kredit pendapatan) | ✅ |
| Service charge | 142.000 | 142.000 | 142.000 | 142.000 (kredit Hutang Service) | ✅ |
| PBJT | 156.200 | 156.200 | 156.200 | 156.200 (kredit Hutang PBJT) | ✅ |
| **Total** | **1.718.200** | **1.718.200** | **1.718.200** | **1.718.200** (debit Piutang) | ✅ |

Tidak ada selisih pembulatan pada contoh ini (semua angka bulat).

## 4. Jurnal invoice (INV/2026/00005, posted)

| Akun | Debit | Kredit |
|---|---|---|
| Account Receivable (PoS) | 1.718.200 | |
| Product Sales (pendapatan) — malam 1 | | 600.000 |
| Product Sales (pendapatan) — malam 2 | | 720.000 |
| Product Sales (pendapatan) — folio | | 100.000 |
| Hutang Service Charge (21220020) | | 142.000 |
| Hutang PBJT (21220010) | | 156.200 |
| **Jumlah** | **1.718.200** | **1.718.200** |

**Penjelasan tiap baris (kalimat sendiri):**
- **Piutang Usaha didebit 1.718.200** — hotel kini punya hak menagih tamu sebesar itu; aset bertambah.
- **Pendapatan dikredit 600.000 + 720.000 + 100.000** — hotel memberi jasa kamar dan layanan; pendapatan menambah modal.
- **Hutang Service Charge dikredit 142.000** — uang service dipungut dari tamu tetapi nanti dibagikan ke karyawan; itu kewajiban hotel, bukan pendapatan.
- **Hutang PBJT dikredit 156.200** — pajak dipungut untuk disetor ke pemerintah daerah; juga kewajiban.
- Debit = kredit, jadi persamaan **Aset = Kewajiban + Modal** tetap seimbang.

## 5. Varian A — Harga nett
Tipe kamar `is_nett`: harga malam sudah termasuk service & PBJT. Contoh uji (2 malam × Rp605.000 = Rp1.210.000 nett):

- Faktor dari mesin pajak = 1,21 → DPP = 1.210.000 ÷ 1,21 = **Rp1.000.000**.
- Service = 10% × 1.000.000 = **Rp100.000**.
- PBJT = 10% × (1.000.000 + 100.000) = **Rp110.000**.
- Total = 1.000.000 + 100.000 + 110.000 = **Rp1.210.000** (sama dengan harga nett).

Faktor 1,21 **diturunkan dari `compute_all` Odoo**, bukan angka tertulis di kode. Saat membuat invoice untuk malam nett, `price_unit` diisi DPP hasil pecahan ini sehingga total invoice tetap = harga nett. Hasil ini dibuktikan test `test_summary_nett` (lulus).

## 6. Bukti invoice kedua hanya berisi charge baru
Test `test_second_invoice_only_new_charge` (lulus): setelah invoice pertama, ditambah 1 charge folio Rp25.000 lalu tombol Buat Invoice ditekan lagi → invoice kedua **hanya** punya 1 baris (Rp25.000), bukan mengulang malam/charge lama. Ini karena tiap baris ditandai `invoiced = True`.

## 7. Temuan
1. **`account.account` tidak punya field `company_id`.** Instalasi gagal (`Invalid field 'company_id'`). Penyebab: Odoo 18 memakai `company_ids`. Perbaikan: ganti ke `company_ids` di `data/account_data.xml`.
2. **Pecahan harga nett tidak jalan dengan `handle_price_include`.** `compute_all(handle_price_include=True)` tidak memecah mundur karena pajak kita `price_include=False` (dipakai bersama untuk "++"). Penyebab: `handle_price_include` hanya berlaku bila pajak ber-`price_include`. Perbaikan: turunkan faktor dari `compute_all(1.0)` lalu bagi harga nett (method `_split_amount`), dipakai di ringkasan dan invoice.
3. **`UnboundLocalError: '_'`.** Di `action_create_invoice` saya menulis `dpp, _, _ = ...`, sehingga variabel buang `_` menutupi fungsi terjemahan `_`. Perbaikan: ambil indeks hasil `[0]` alih-alih unpacking ke `_`.

**Commit:** perubahan masih di working tree (belum di-commit) saat dokumen ini ditulis; hash commit menyusul setelah di-commit.