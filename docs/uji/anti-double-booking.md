# Uji Anti Double Booking (modul `hotel`)

**Modul:** `hotel`
**Database uji:** `hotel_test2` (test otomatis, seluruhnya lulus) · `hotel_test3` (eksperimen mutasi)
**Tanggal uji:** 13 Desember 2026
**Penguji:** _(isi nama)_
**Referensi:** `docs/PRD.md` (Reservasi), bacaan Pertemuan 3

---

## Bagian 1 — Aturan yang diuji (dikutip dari PRD)

### 1.1 Aturan stok & ketersediaan (PRD §6.3)

> **R10. [constraint]** Stok per tipe kamar per malam: jumlah reservasi yang memegang stok untuk suatu tipe kamar pada satu malam tidak boleh melebihi jumlah kamar yang dapat dijual pada malam itu.

> **R11.** Reservasi memegang stok saat status `confirmed`, `checked_in`, atau `checked_out`. Status `draft`, `no_show`, dan `cancelled` tidak memegang stok.

> **R12.** Kamar tidak dihitung sebagai stok bila berstatus `maintenance` (perawatan/diblokir) atau nonaktif (`active = False`).

> **R13.** Pengecekan stok dikunci di database (`SELECT … FOR UPDATE` pada baris tipe kamar) agar dua reservasi bersamaan tidak sama-sama lolos (race condition).

### 1.2 Aturan terkait

> **R2. [constraint]** Satu kamar tidak boleh dipakai dua reservasi pada malam yang sama.

> **R6. [Varian A — constraint]** Reservasi yang mencakup **malam Sabtu** wajib memiliki **minimal 2 malam**.

---

## Bagian 2 — Daftar skenario (Diketahui – Ketika – Maka)

> **Data acuan:** tipe kamar "Deluxe Stok" kapasitas 2 dengan **2 kamar** (`U1`, `U2`); satu tamu; tanpa rate plan (tarif = tarif dasar). Reservasi A yang sudah ada menempati `U1` untuk **10–12 Mar 2030** (malam 10 & 11).

**1. Sebelum (sepenuhnya sebelum A)**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 7–9 Mar di kamar yang sama dikonfirmasi.
- **Maka:** **diterima**.

**2. Menempel depan (back-to-back)**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 8–10 Mar (check-out 10 = check-in A) dikonfirmasi.
- **Maka:** **diterima** (check-out pagi, check-in siang).

**3. Beririsan sebagian di depan**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 9–11 Mar dibuat.
- **Maka:** **ditolak** (malam 10 dipakai dua reservasi).

**4. Sama persis**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 10–12 Mar dibuat.
- **Maka:** **ditolak**.

**5. Di dalam**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 10–11 Mar dibuat.
- **Maka:** **ditolak**.

**6. Beririsan sebagian di belakang**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 11–13 Mar dibuat.
- **Maka:** **ditolak** (malam 11 dipakai dua reservasi).

**7. Menempel belakang (back-to-back)**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 12–14 Mar (check-in 12 = check-out A) dikonfirmasi.
- **Maka:** **diterima**.

**8. Sesudah (sepenuhnya sesudah A)**
- **Diketahui:** A confirmed 10–12 Mar.
- **Ketika:** reservasi B 13–15 Mar dikonfirmasi.
- **Maka:** **diterima**.

**9. Dibatalkan tidak memegang stok**
- **Diketahui:** A confirmed 10–12 Mar, lalu **dibatalkan**.
- **Ketika:** reservasi B 10–12 Mar di kamar yang sama dibuat.
- **Maka:** **diterima** (A tidak lagi memegang stok).

**10. No-show tidak memegang stok**
- **Diketahui:** A confirmed 10–12 Mar, lalu ditandai **Tidak Datang** (`no_show`).
- **Ketika:** reservasi B 10–12 Mar di kamar yang sama dibuat.
- **Maka:** **diterima** (status `no_show` tidak memegang stok).

**11. Draft (pending) tidak memegang stok**
- **Diketahui:** reservasi A berstatus **draft** 10–12 Mar.
- **Ketika:** reservasi B 10–12 Mar di kamar yang sama dikonfirmasi.
- **Maka:** B **diterima**; kemudian saat A dikonfirmasi, A **ditolak** karena baru bentrok dengan B.

**12. Kamar perawatan tidak dihitung sebagai stok (mengubah tipe kamar)**
- **Diketahui:** tipe "Deluxe Stok" punya 2 kamar, tetapi `U2` berstatus **Perawatan** (jadi hanya `U1` yang bisa dijual), dan `U1` sudah dipesan 10–12 Mar. Ada reservasi lain di tipe "Suite Stok".
- **Ketika:** reservasi Suite itu **diubah** kamarnya ke `U2` (kamar perawatan pada tipe yang sudah penuh).
- **Maka:** **ditolak** (stok tipe Deluxe harusnya 1, sudah terpakai 1).

**13. Mengubah reservasi (perpanjang tanggal) menyebabkan bentrok**
- **Diketahui:** A confirmed 10–12 Mar, B confirmed 13–15 Mar (menempel belakang).
- **Ketika:** A diperpanjang check-out-nya menjadi 14 Mar.
- **Maka:** **ditolak** (A 10–14 kini beririsan dengan B di malam 13).

**14. Varian A (LIK-01): malam Sabtu wajib minimal 2 malam**
- **Diketahui:** kamar bebas; 12 Des 2026 adalah hari Sabtu.
- **Ketika:** reservasi 12–13 Des 2026 (1 malam, mencakup malam Sabtu) dikonfirmasi.
- **Maka:** **ditolak** (melanggar R6).

---

## Bagian 3 — Data uji yang dipakai

- **Tipe kamar "Deluxe Stok"** (`DSTK`, kapasitas 2, tarif dasar Rp500.000) dengan **2 kamar** `U1`, `U2`.
- **Tamu** "Tamu Stok" (partner dummy).
- **Tanggal** jauh di masa depan: 10–15 Mar 2030 (selain skenario varian yang sengaja memakai Sabtu 12 Des 2026).
- Untuk skenario 12 ditambah **"Suite Stok"** (`SSTK`) dengan 1 kamar `S1`.
- Data dibuat kecil dan sengaja di `setUp` tiap test (bukan data demo besar), agar bila gagal sebabnya mudah dilacak.

---

## Bagian 4 — Hasil

Dijalankan **13 Desember 2026** dengan:
`docker compose run --rm --no-deps odoo odoo -d hotel_test2 -i hotel --test-tags /hotel --stop-after-init --log-level=test`

| No | Skenario | Test | Hasil |
|---|---|---|---|
| 1 | Sebelum | `test_p1_before_allowed` | **Lulus** |
| 2 | Menempel depan | `test_p2_touch_front_allowed` | **Lulus** |
| 3 | Beririsan depan | `test_p3_overlap_front_rejected` | **Lulus** |
| 4 | Sama persis | `test_p4_same_range_rejected` | **Lulus** |
| 5 | Di dalam | `test_p5_inside_rejected` | **Lulus** |
| 6 | Beririsan belakang | `test_p6_overlap_back_rejected` | **Lulus** |
| 7 | Menempel belakang | `test_p7_touch_back_allowed` | **Lulus** |
| 8 | Sesudah | `test_p8_after_allowed` | **Lulus** |
| 9 | Dibatalkan | `test_cancelled_does_not_hold_stock` | **Lulus** |
| 10 | No-show | `test_no_show_does_not_hold_stock` | **Lulus** |
| 11 | Draft/pending | `test_draft_does_not_hold_stock` | **Lulus** |
| 12 | Kamar perawatan / ganti tipe | `test_maintenance_room_not_counted` | **Lulus** |
| 13 | Perpanjang tanggal | `test_extend_causes_conflict` | **Lulus** |
| 14 | Varian A (Sabtu 1 malam) | `test_variant_saturday_single_night_rejected` | **Lulus** |

**Potongan log test:**
```
2026-12-13 07:59:22,233 1 INFO hotel_test2 odoo.tests.stats: hotel: 35 tests 0.49s 1122 queries
2026-12-13 07:59:22,233 1 INFO hotel_test2 odoo.tests.result: 0 failed, 0 error(s) of 27 tests when loading database 'hotel_test2'
EXIT=0
```
(27 test method total di modul `hotel`: 13 lama + 14 baru. Semuanya lulus.)

---

## Bagian 5 — Temuan

1. **Aturan tumpang-tindih (R2) sebelumnya menghitung reservasi `draft`.** Domain lama mengecualikan hanya `cancelled`, sehingga reservasi draft (pending) memblokir kamar, padahal menurut bacaan pending tidak memegang stok.
   - **Penyebab:** filter status tidak memakai daftar status pemegang stok.
   - **Perbaikan:** domain R2 kini hanya menghitung `state in ('confirmed','checked_in','checked_out')` (R11), dan `confirm()` memeriksa ulang overlap + stok karena baris draft bisa dikonfirmasi belakangan. Diverifikasi `test_draft_does_not_hold_stock` dan `test_cancelled_does_not_hold_stock`.
   - **Commit:** belum di-commit (perubahan masih di working tree).

2. **Belum ada state No-show.** Bacaan meminta No-show tidak memegang stok, sedangkan model hanya punya `cancelled`.
   - **Perbaikan:** menambah state `no_show` + method `mark_no_show()` + tombol "Tidak Datang" di form, dan memasukkannya ke pengecualian stok. Diverifikasi `test_no_show_does_not_hold_stock`.

3. **Stok per tipe kamar belum ada (hanya overlap kamar fisik).** R2 saja tidak mencegah kamar perawatan dihitung sebagai stok.
   - **Perbaikan:** `_assert_stock_available()` menghitung kamar yang bisa dijual (aktif & bukan perawatan) dan reservasi pemegang stok, dengan **`SELECT id FROM hotel_room_type WHERE id = %s FOR UPDATE`** sebelum menghitung. Diverifikasi `test_maintenance_room_not_counted`.

**Kasus yang paling diragukan:** batas "menempel" (check-out lama = check-in baru). Saya pastikan lewat dua test terpisah (menempel depan & belakang) dan lewat eksperimen mutasi di bawah.

---

## Bagian 6 — Eksperimen mutasi (Langkah 5)

Sengaja mengubah satu perbandingan tanggal di `_check_no_overlap`: `checkout_date > checkin_date` menjadi `>=`, lalu menjalankan ulang test (`hotel_test3`):

```
2026-12-13 08:01:11,974 1 ERROR hotel_test3 odoo.addons.hotel.tests.test_stock: ERROR: TestStock.test_p7_touch_back_allowed
2026-12-13 08:01:12,008 1 INFO hotel_test3 odoo.tests.stats: hotel: 35 tests 0.58s 1113 queries
2026-12-13 08:01:12,008 1 ERROR hotel_test3 odoo.tests.result: 0 failed, 1 error(s) of 27 tests when loading database 'hotel_test3'
```

- **Yang gagal:** `test_p7_touch_back_allowed` (1 error) — membuktikan test batas menangkap kesalahan `>=`.
- **Setelah dicatat, perbandingan dikembalikan ke `>`** (sudah dipastikan tidak ada `>=` tersisa di file).
- **Catatan analisis:** mutasi ini hanya menggagalkan skenario "menempel belakang", bukan "menempel depan", karena sisi `checkin_date < checkout_date` yang menahan kasus depan. Artinya tiap test batas hanya menjaga sisi perbandingan yang relevan dengannya; mutasi di sisi `checkin_date` akan menjatuhkan skenario "menempel depan". Kedua sisi sudah dicakup oleh dua test berbeda.

---

## Ringkasan penyerahan

- **Jumlah test:** 14 test anti double booking baru (`tests/test_stock.py`); total modul `hotel` = 27 test method, semuanya lulus.
- **Hasil eksperimen Langkah 5:** mengubah `>` menjadi `>=` membuat `test_p7_touch_back_allowed` gagal (1 error); perubahan lalu dikembalikan.
- **Pertanyaan: "Kalau Claude menaruh pengecekan bentrok di form, apa risikonya?"**
  Pengecekan di form (onchange/UI) tidak menjamin integritas data. Form hanya memeriksa saat field diisi, bukan saat disimpan, dan bisa dilewati lewat import, RPC/XML-RPC, API, atau dua pengguna yang menyimpan bersamaan (race condition) karena tidak ada penguncian database. Akibatnya double booking tetap bisa terjadi. Karena itu pengecekan harus di model (server) dengan `SELECT … FOR UPDATE`.
