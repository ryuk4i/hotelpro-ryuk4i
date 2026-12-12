# PRD — HotelPro: Sistem Manajemen Hotel berbasis Odoo 18

**Modul:** `hotelpro` (custom, di `addons/hotelpro/`)
**Platform:** Odoo 18 Community, Python 3.12
**Tanggal:** 12 Desember 2026
**Status:** Draft untuk disetujui

Dokumen ini menjelaskan *apa* yang dibangun dan *kenapa*, bukan *bagaimana*. PRD ini sekaligus menjadi acuan perintah ke Claude, sehingga ditulis konkret dan terukur.

---

## 1. Latar Belakang

### Profil hotel
- **Nama contoh:** Hotel Nusantara (nama dapat diganti per instansi).
- **Jumlah kamar:** 60 kamar fisik.
- **Tipe kamar:**
  - Standard — 30 kamar
  - Deluxe — 20 kamar
  - Suite — 10 kamar
- **Jenis tamu:** campuran
  - Tamu transit (menginap 1 malam, datang malam, pergi pagi).
  - Tamu korporat (check-in hari kerja, sering folio ditanggung perusahaan).
  - Tamu leisure / keluarga (weekend, menginap 2–3 malam).

### Masalah yang diselesaikan
Saat ini operasional harian dicatat manual (buku tamu fisik + spreadsheet terpisah). Akibatnya:
1. **Dobel-booking** kerap terjadi karena ketersediaan kamar tidak diperiksa otomatis; resepsionis menempatkan dua tamu di kamar yang sama pada malam yang sama.
2. **Tagihan tidak konsisten** — hitungan service charge dan pajak (PBJT) dihitung manual, sering berbeda antar kasir.
3. **Status kamar tidak sinkron** — resepsionis tidak tahu kamar mana yang sudah dibersihkan housekeeping, sehingga check-in menunggu.
4. **Riwayat folio sulit dilacak** — tambahan biaya (laundry, minibar) sering tidak masuk tagihan akhir.

HotelPro memindahkan seluruh alur ini ke Odoo sehingga ketersediaan, status kamar, folio, dan tagihan dikelola dalam satu sistem dengan aturan bisnis yang divalidasi otomatis.

### Sasaran
- Nol dobel-booking (ditegakkan oleh constraint sistem, bukan kewaspadaan manusia).
- Hitungan tagihan seragam dan dapat diaudit.
- Status kamar real-time mengikuti pembersihan.

---

## 2. Pengguna dan Perannya

Empat peran, dipetakan ke grup hak akses Odoo. Satu orang dapat memiliki lebih dari satu peran.

| Peran | Grup Odoo | Boleh melakukan | Tidak boleh melakukan |
|---|---|---|---|
| **Resepsionis** | `hotelpro.group_resepsionis` | Membuat/mengubah reservasi, check-in, check-out, menambah item ke folio, menerima pembayaran. | Menghapus kamar, mengubah tarif, memfinalisasi folio melewati pembayaran kurang, mengubah konfigurasi pajak. |
| **Housekeeping** | `hotelpro.group_housekeeping` | Mengubah status kebersihan kamar (`dirty` → `clean`). | Melihat nominal tagihan, membuat reservasi, mengubah status reservasi. |
| **Manajer** | `hotelpro.group_manajer` | Semua hak resepsionis + mengubah tarif, override tarif reservasi, membatalkan reservasi, melihat semua laporan. | Menghapus data historis (reservasi yang sudah check-out). |
| **Akuntansi** | `hotelpro.group_akuntansi` | Melihat folio & invoice, memvalidasi pembayaran, mem-posting ke jurnal akuntansi. | Mengubah data operasional kamar/reservasi, check-in/check-out. |

> Akuntansi fokus pada keuangan; operasional (kamar, reservasi) tetap milik resepsionis/manajer. Pemisahan ini mencegah perubahan operasional lewat jalur keuangan.

---

## 3. Alur Bisnis Utama

Dari tamu memesan sampai pembayaran. Setiap langkah menyatakan siapa pelakunya dan hasilnya.

1. **Cek ketersediaan** (Resepsionis)
   Input tanggal check-in, check-out, tipe kamar. Sistem menampilkan daftar kamar tipe tersebut yang bebas pada seluruh malam yang diminta.
2. **Buat reservasi** (Resepsionis)
   Pilih kamar, isi data tamu, tanggal. Sistem menghitung subtotal menginap dari tarif tipe kamar per malam. Status awal: `draft`.
3. **Konfirmasi reservasi** (Resepsionis / Manajer)
   Status `draft` → `confirmed`. Kamar dikunci untuk malam-malam tersebut. Pada langkah ini sistem menolak jika kamar sudah terpakai (lihat Aturan B1).
4. **Check-in** (Resepsionis)
   Tamu tiba. Status reservasi `confirmed` → `checked_in`. Status kamar → `occupied`. Folio dibuat otomatis dan baris biaya menginap dituliskan.
5. **Selama menginap — tambah biaya ke folio** (Resepsionis)
   Biaya tambahan (laundry, minibar, dsb.) ditambahkan sebagai baris folio. Tiap penambahan langsung tercatat dengan waktu dan petugas.
6. **Check-out** (Resepsionis)
   Status reservasi `checked_in` → `checked_out`. Status kamar → `dirty` (menunggu kebersihan).
7. **Finalisasi folio** (Resepsionis)
   Sistem menghitung service charge 10% dan PBJT 10% atas (subtotal + service). Folio difinalisasi, menjadi dasar invoice. Setelah final, folio tidak bisa diedit.
8. **Terbitkan invoice** (Resepsionis / Akuntansi)
   Dari folio final dibuat invoice ke tamu/perusahaan.
9. **Catat pembayaran** (Resepsionis / Akuntansi)
   Pembayaran dicatat, sisa tagihan diperbarui. Lunas ketika pembayaran = total tagihan.
10. **Kamar kembali ke daftar bersih** (Housekeeping)
    Housekeeping membersihkan, status kamar `dirty` → `clean`. Kamar kembali tersedia untuk reservasi baru.

---

## 4. Data yang Dikelola

Model inti modul `hotelpro`. Semua uang memakai field `Monetary` (Rupiah), bukan `Float`.

### `hotel.room.type` — Tipe Kamar
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nama tipe (Standard / Deluxe / Suite). |
| `code` | Char | Kode singkat, unik. |
| `capacity` | Integer | Kapasitas maksimum orang. |
| `base_rate` | Monetary | Tarif dasar per malam (Rp). |
| `room_ids` | One2many | Daftar kamar fisik tipe ini. |

### `hotel.room` — Kamar Fisik
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nomor kamar, unik (mis. "301"). |
| `room_type_id` | Many2one | Tipe kamar. |
| `floor` | Integer | Lantai. |
| `status` | Selection | `available` / `occupied` / `dirty` / `maintenance`. |
| `clean_status` | Selection | `clean` / `dirty`. |
| `active` | Boolean | Kamar nonaktif (mis. renovasi). |

### `hotel.rate` — Tarif
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nama tarif (mis. "Weekend", "High Season"). |
| `room_type_id` | Many2one | Berlaku untuk tipe kamar. |
| `date_start` | Date | Mulai berlaku. |
| `date_end` | Date | Akhir berlaku. |
| `price_per_night` | Monetary | Harga per malam (Rp). |

> Bila tidak ada tarif khusus yang berlaku pada suatu tanggal, sistem memakai `base_rate` tipe kamar.

### `hotel.reservation` — Reservasi
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nomor reservasi (sequence). |
| `guest_id` | Many2one | Tamu (partner). |
| `room_id` | Many2one | Kamar yang ditempati. |
| `checkin_date` | Date | Tanggal check-in. |
| `checkout_date` | Date | Tanggal check-out. |
| `nights` | Integer | Jumlah malam (computed). |
| `rate_per_night` | Monetary | Tarif terpakai per malam. |
| `room_subtotal` | Monetary | `rate_per_night × nights`. |
| `state` | Selection | `draft` / `confirmed` / `checked_in` / `checked_out` / `cancelled`. |
| `folio_id` | Many2one | Folio terkait. |

### `hotel.folio` — Folio
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nomor folio (sequence). |
| `reservation_id` | Many2one | Reservasi pemilik folio. |
| `line_ids` | One2many | Baris biaya. |
| `room_subtotal` | Monetary | Subtotal menginap. |
| `other_subtotal` | Monetary | Subtotal biaya lain. |
| `service_charge` | Monetary | 10% × (room_subtotal + other_subtotal). |
| `pbjt` | Monetary | 10% × (room_subtotal + other_subtotal + service_charge). |
| `total` | Monetary | Grand total. |
| `state` | Selection | `open` / `finalized`. |

### `hotel.folio.line` — Baris Folio
| Field | Tipe | Keterangan |
|---|---|---|
| `folio_id` | Many2one | Folio induk. |
| `description` | Char | Uraian (mis. "Menginap 2 malam", "Laundry"). |
| `category` | Selection | `room` / `service` / `other`. |
| `quantity` | Float | Kuantitas. |
| `unit_price` | Monetary | Harga satuan. |
| `subtotal` | Monetary | `quantity × unit_price`. |

---

## 5. Aturan Bisnis

Setiap aturan ditulis sebagai kalimat yang bisa dibuktikan benar/salah, dan ditegakkan di **model** (constraint / method), bukan di view atau JavaScript. Aturan yang diawali **[constraint]** ditegakkan otomatis oleh sistem.

- **B1. [constraint]** Satu kamar fisik tidak boleh dipakai dua reservasi pada malam yang sama. Dua reservasi bentrok bila rentang malamnya beririsan.
- **B2. [constraint]** `checkout_date` harus lebih besar dari `checkin_date`; jumlah malam minimal 1.
- **B3. [constraint]** Jumlah tamu pada reservasi tidak boleh melebihi `capacity` tipe kamar.
- **B4. [constraint]** Check-in hanya boleh dilakukan pada reservasi berstatus `confirmed`.
- **B5. [constraint]** Check-out hanya boleh dilakukan pada reservasi berstatus `checked_in`.
- **B6. [constraint]** Kamar tidak boleh di-check-in bila statusnya `dirty` atau `maintenance`.
- **B7.** Saat check-in, status kamar menjadi `occupied`; saat check-out menjadi `dirty`.
- **B8.** Kamar hanya berstatus `available` kembali setelah housekeeping mengubah `clean_status` menjadi `clean`.
- **B9. [constraint]** Folio yang sudah `finalized` tidak boleh ditambah/diubah barisnya.
- **B10. [constraint]** Invoice hanya boleh diterbitkan dari folio berstatus `finalized`.
- **B11. [constraint]** Reservasi tidak boleh dibatalkan setelah status `checked_out`.
- **B12.** Service charge dihitung 10% atas (subtotal menginap + subtotal biaya lain). PBJT dihitung 10% atas (subtotal menginap + subtotal biaya lain + service charge).
- **B13. [constraint]** Kamar tidak boleh dihapus bila masih memiliki reservasi.
- **B14.** Tarif khusus (`hotel.rate`) yang berlaku pada tanggal menginap menggantikan `base_rate`; hanya satu tarif khusus boleh berlaku per tipe kamar per tanggal.

---

## 6. Contoh Angka (Hitungan Lengkap)

Tamu menginap **2 malam** di kamar tipe Deluxe.

| Komponen | Perhitungan | Hasil |
|---|---|---|
| Tarif per malam | — | Rp500.000 |
| Jumlah malam | — | 2 |
| Subtotal menginap | 2 × Rp500.000 | **Rp1.000.000** |
| Biaya lain (laundry) | — | Rp100.000 |
| Subtotal biaya lain | — | Rp100.000 |
| Service charge (10%) | 10% × (1.000.000 + 100.000) | **Rp110.000** |
| PBJT (10%) | 10% × (1.000.000 + 100.000 + 110.000) | **Rp121.000** |
| **Total tagihan** | 1.000.000 + 100.000 + 110.000 + 121.000 | **Rp1.331.000** |

Jika tidak ada biaya lain (hanya menginap):

| Komponen | Perhitungan | Hasil |
|---|---|---|
| Subtotal menginap | 2 × Rp500.000 | Rp1.000.000 |
| Service charge (10%) | 10% × 1.000.000 | Rp100.000 |
| PBJT (10%) | 10% × 1.100.000 | Rp110.000 |
| **Total tagihan** | — | **Rp1.210.000** |

Angka-angka di atas menjadi acuan uji (lihat Kriteria Selesai S8).

---

## 7. Di Luar Cakupan

Sengaja **tidak** dibangun pada fase ini, agar modul tetap fokus. Claude tidak boleh menambahkan fitur berikut tanpa persetujuan:

1. Integrasi channel manager / OTA (Booking.com, Traveloka, dsb.).
2. Reservasi multi-kamar dalam satu pesanan.
3. Sistem housekeeping lanjutan (penugasan shift, jadwal petugas, checklist per kamar).
4. Inventory F&B / restoran / minibar terintegrasi stok.
5. Penggajian (payroll) dan manajemen karyawan.
6. Program loyalitas / poin tamu.
7. Pembayaran online / payment gateway.
8. Laporan keuangan lanjutan di luar yang tersedia dari Odoo Accounting bawaan.
9. Modul banquet / event / meeting room.
10. Portal tamu untuk self check-in.

---

## 8. Kriteria Selesai

Modul dianggap selesai bila seluruh skenario uji berikut lulus. Skenario dipetakan ke test di `addons/hotelpro/tests/`.

- **S1.** Membuat reservasi valid (kamar bebas, tanggal benar) menghasilkan status `draft`, lalu `confirmed`.
- **S2.** Membuat reservasi kedua yang beririsan malam pada kamar yang sama **ditolak** (B1).
- **S3.** Reservasi dengan `checkout_date <= checkin_date` **ditolak** (B2).
- **S4.** Reservasi dengan jumlah tamu melebihi kapasitas tipe kamar **ditolak** (B3).
- **S5.** Check-in pada reservasi berstatus `draft` **ditolak**; hanya `confirmed` yang boleh (B4).
- **S6.** Setelah check-in, status kamar `occupied`; setelah check-out, status kamar `dirty` (B7).
- **S7.** Housekeeping mengubah `clean_status` → `clean`, kamar kembali `available` (B8).
- **S8.** Folio untuk 2 malam × Rp500.000 + laundry Rp100.000 menghasilkan service Rp110.000, PBJT Rp121.000, total Rp1.331.000 (sesuai Bagian 6).
- **S9.** Menambah baris pada folio yang sudah `finalized` **ditolak** (B9).
- **S10.** Menerbitkan invoice dari folio berstatus `open` **ditolak**; hanya dari `finalized` (B10).
- **S11.** Membatalkan reservasi berstatus `checked_out` **ditolak** (B11).
- **S12.** Menghapus kamar yang masih punya reservasi **ditolak** (B13).
- **S13.** Resepsionis tidak dapat mengubah tarif; Manajer dapat (matriks Bagian 2).
- **S14.** Housekeeping tidak dapat melihat nominal tagihan folio (matriks Bagian 2).

---

*Akhir dokumen. Perubahan atas cakupan atau aturan bisnis wajib memperbarui PRD ini terlebih dahulu sebelum diterapkan ke kode.*
