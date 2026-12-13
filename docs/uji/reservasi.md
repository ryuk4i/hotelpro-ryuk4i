# Uji Manual — Reservasi Hotel (modul `hotel`)

**Modul:** `hotel`
**Database uji:** `hotelpro_demo2` (test otomatis) · `hotelpro_demo3` (verifikasi data demo & akun peran)
**Tanggal uji:** 13 Desember 2026
**Varian aturan:** A — Minimal 2 malam di akhir pekan
**Penguji:** tri_rahayu
**Referensi:** `docs/PRD.md`
**Jenis uji:** Bagian 3–4 dicatat dari **test otomatis** (`odoo-bin -i hotel --test-enable`). Uji manual lewat UI (panduan Bagian 6) belum dijalankan.

---

## Bagian 1 — Aturan yang diuji (dikutip dari PRD)

### 1.1 Aturan bisnis global (PRD §5)

> **B7.** Kamar kembali `available` hanya setelah housekeeping mengubah `clean_status` → `clean`.

> **B8. [constraint]** Kamar tidak boleh dihapus bila masih punya reservasi.

### 1.2 Aturan reservasi bernomor (PRD §6.3)

> **R1. [constraint]** `checkout_date > checkin_date`; minimal 1 malam.

> **R2. [constraint]** Satu kamar tidak boleh dipakai dua reservasi pada malam yang sama.

> **R3. [constraint]** `guest_count ≤ capacity` tipe kamar.

> **R4. [constraint]** Check-in hanya dari `confirmed`; check-out hanya dari `checked_in`; pembatalan dilarang setelah `checked_out`.

> **R5. [constraint]** Kamar tidak boleh di-check-in bila `dirty` atau `maintenance`.

> **R6. [Varian A — constraint]** Reservasi yang mencakup **malam Sabtu** wajib memiliki **minimal 2 malam**.

> **R7.** Saat konfirmasi, sistem membuat satu baris `hotel.night` per malam menginap; tarif tiap malam ditentukan rate plan (weekend vs weekday) atau `base_rate` bila tak ada rate plan.

> **R8. [constraint]** Hanya satu rate plan boleh berlaku per tipe kamar per tanggal.

> **R9.** Saat check-in kamar → `occupied`; saat check-out kamar → `dirty`.

### 1.3 Kriteria selesai (PRD §6.6)

> - **S1.** Reservasi valid → `draft`, lalu `confirmed`; baris `hotel.night` dibuat satu per malam (R7).
> - **S2.** Reservasi kedua beririsan malam pada kamar sama → ditolak (R2).
> - **S3.** `checkout_date ≤ checkin_date` → ditolak (R1).
> - **S4.** `guest_count > capacity` → ditolak (R3).
> - **S5.** Check-in dari `draft` ditolak; dari `confirmed` berhasil (R4).
> - **S6.** Check-in → kamar `occupied`; check-out → kamar `dirty` (R9).
> - **S7.** Housekeeping `clean` → kamar `available` (B7).
> - **S8.** **[Varian A]** Reservasi 1 malam yang mencakup malam Sabtu → ditolak (R6).
> - **S9.** **[Varian A]** Reservasi 2 malam yang mencakup malam Sabtu → diterima (R6).
> - **S10.** Tarif per malam mengikuti rate plan: malam weekend Rp600.000, malam weekday Rp500.000 (R7, Contoh 4).
> - **S11.** Menghapus kamar yang masih punya reservasi → ditolak (B8).
> - **S12.** Resepsionis tidak dapat mengubah rate plan; Manajer dapat (matriks Bagian 2).
> - **S13.** Housekeeping tidak dapat melihat nominal tagihan folio (matriks Bagian 2).

### 1.4 Matriks hak akses peran (PRD §2) — kutipan untuk S12 & S13

> | Peran | Boleh melakukan | Tidak boleh melakukan |
> |---|---|---|
> | **Resepsionis** | Membuat/mengubah reservasi, check-in, check-out, … | Menghapus kamar, **mengubah rate plan**, … |
> | **Housekeeping** | Mengubah status kebersihan kamar (`dirty` → `clean`). | **Melihat nominal tagihan**, membuat reservasi, … |
> | **Manajer** | Semua hak resepsionis + **mengubah rate plan**, … | Menghapus data historis. |

> **Catatan S13:** model **folio** belum dibangun pada fase ini (folio/pembayaran sengaja di luar cakupan, PRD §6.5). Maka S13 **belum dapat dijalankan** dan akan diverifikasi pada fase modul folio. Lihat catatan di Bagian 5.

---

## Bagian 2 — Daftar skenario (Diketahui – Ketika – Maka)

> **Keterangan data:** tipe kamar Deluxe kapasitas 2, `base_rate` Rp500.000; rate plan "Musim Akhir Pekan" (weekday Rp500.000, weekend Rp600.000, akhir pekan = malam Jumat & Sabtu) berlaku 1 Jan–31 Des 2026. Kamar uji berstatus `available` & `clean`.

### S1 — Reservasi valid → `draft`, lalu `confirmed`; baris malam satu per malam (R7)

- **Diketahui:** ada tipe kamar Deluxe (kapasitas 2), satu kamar `available`/`clean`, satu tamu, dan rate plan Musim Akhir Pekan yang berlaku.
- **Ketika:** resepsionis membuat reservasi kamar itu untuk check-in **Senin 14 Des 2026**, check-out **Selasa 16 Des 2026** (2 malam), 1 tamu, lalu mengonfirmasi.
- **Maka:** status reservasi `confirmed`; ada **2 baris malam** (`night_ids`) untuk 14 & 15 Des; `nights = 2`.

### S2 — Reservasi kedua beririsan malam pada kamar sama → ditolak (R2)

- **Diketahui:** reservasi pertama pada kamar X sudah `confirmed` untuk 14–16 Des 2026.
- **Ketika:** resepsionis membuat reservasi kedua pada **kamar yang sama**, check-in **15 Des 2026**, check-out **17 Des 2026** (beririsan malam 15 Des).
- **Maka:** sistem **menolak** (error validasi) dengan pesan Bahasa Indonesia.

### S3 — `checkout_date ≤ checkin_date` → ditolak (R1)

- **Diketahui:** kamar dan tamu tersedia.
- **Ketika:** resepsionis membuat reservasi dengan `checkout_date` **lebih kecil** dari `checkin_date` (mis. check-in 15 Des, check-out 14 Des); lalu kasus kedua dengan `checkout_date = checkin_date` (15 Des = 15 Des).
- **Maka:** kedua kasus **ditolak** (error validasi).

### S4 — `guest_count > capacity` → ditolak (R3)

- **Diketahui:** tipe kamar Deluxe kapasitas **2**.
- **Ketika:** resepsionis membuat reservasi dengan jumlah tamu **3** (melebihi kapasitas).
- **Maka:** sistem **menolak** (error validasi).

### S5 — Check-in dari `draft` ditolak; dari `confirmed` berhasil (R4)

- **Diketahui:** reservasi masih berstatus `draft`.
- **Ketika:** resepsionis menekan **check-in**.
- **Maka:** **ditolak** (kamar belum boleh ditempati dari status `draft`).
- **Diketahui:** reservasi yang sama dikonfirmasi (`confirmed`).
- **Ketika:** resepsionis menekan **check-in** lagi.
- **Maka:** berhasil; status menjadi `checked_in`.

### S6 — Check-in → kamar `occupied`; check-out → kamar `dirty` (R9)

- **Diketahui:** reservasi `confirmed`, kamar berstatus `available`.
- **Ketika:** check-in.
- **Maka:** status kamar → `occupied`.
- **Ketika:** check-out.
- **Maka:** status kamar → `dirty` dan `clean_status` → `dirty`.

### S7 — Housekeeping `clean` → kamar `available` (B7)

- **Diketahui:** kamar berstatus `dirty` dan `clean_status = dirty` (setelah check-out).
- **Ketika:** housekeeping menandai kamar bersih (`mark_clean`).
- **Maka:** `status` → `available` dan `clean_status` → `clean`.

### S8 — [Varian A] Reservasi 1 malam mencakup malam Sabtu → ditolak (R6)

- **Diketahui:** kamar dan tamu tersedia; rate plan berlaku.
- **Ketika:** resepsionis membuat reservasi **Sabtu 12 Des 2026** → **Minggu 13 Des 2026** (1 malam, mencakup malam Sabtu) lalu mengonfirmasi.
- **Maka:** sistem **menolak** (melanggar R6); status tetap `draft`.

### S9 — [Varian A] Reservasi 2 malam mencakup malam Sabtu → diterima (R6)

- **Diketahui:** kamar dan tamu tersedia; rate plan berlaku.
- **Ketika:** resepsionis membuat reservasi **Jumat 11 Des 2026** → **Minggu 13 Des 2026** (2 malam, mencakup malam Sabtu) lalu mengonfirmasi.
- **Maka:** berhasil; status `confirmed`; ada **2 baris malam** (11 & 12 Des).

### S10 — Tarif per malam mengikuti rate plan (R7, Contoh 4)

- **Diketahui:** rate plan Musim Akhir Pekan (weekday Rp500.000, weekend Rp600.000, akhir pekan = malam Jumat & Sabtu) berlaku.
- **Ketika:** reservasi **Kamis 10 Des 2026** → **Minggu 13 Des 2026** (3 malam: 10, 11, 12 Des) lalu dikonfirmasi.
- **Maka:** tarif per malam = **Rp500.000** (10 Des, Kamis), **Rp600.000** (11 Des, Jumat), **Rp600.000** (12 Des, Sabtu); total `room_total` = **Rp1.700.000**.

### S11 — Menghapus kamar yang masih punya reservasi → ditolak (B8)

- **Diketahui:** sebuah kamar masih memiliki reservasi (belum dihapus).
- **Ketika:** mencoba menghapus kamar tersebut (`unlink`).
- **Maka:** sistem **menolak** (error) dengan pesan Bahasa Indonesia.

### S12 — Resepsionis tidak dapat mengubah rate plan; Manajer dapat (matriks §2)

- **Diketahui:** satu akun **Resepsionis**, satu akun **Manajer**, dan sebuah rate plan.
- **Ketika:** Resepsionis mencoba mengubah tarif rate plan (mis. `weekday_rate`).
- **Maka:** **ditolak** (AccessError).
- **Ketika:** Manajer mengubah `weekday_rate` yang sama.
- **Maka:** **berhasil**; nilai tersimpan.

### S13 — Housekeeping tidak dapat melihat nominal tagihan folio (matriks §2)

- **Diketahui:** satu akun **Housekeeping** dan sebuah folio berisi nominal tagihan.
- **Ketika:** Housekeeping mencoba melihat nominal pada folio tersebut.
- **Maka:** nominal **tidak terlihat** (field/tombol nominal tidak tersedia bagi Housekeeping).

> ⚠️ **Catatan:** S13 bergantung pada model **folio** yang belum dibangun (di luar cakupan fase ini, PRD §6.5). Skenario ini **belum dapat dijalankan** sampai modul folio ada; ditandai `N/A` pada Bagian 3–4.

---

## Bagian 3 — Data uji yang dipakai

**Lingkungan:** Odoo 18 Community, PostgreSQL 16, via Docker (`odoo:18.0`). Database uji: `hotelpro_demo3`. Dijalankan: **13 Desember 2026**.

**Data demo** (dari `data/demo_data.xml`, terverifikasi langsung di database):
- 2 tipe kamar: **Standard** (`STD`, kapasitas 2, tarif dasar Rp350.000), **Deluxe** (`DLX`, kapasitas 2, tarif dasar Rp500.000).
- 4 kamar fisik: **101, 102** (Standard), **201, 202** (Deluxe).
- 1 rate plan **"Musim Akhir Pekan"** untuk Deluxe: weekday Rp500.000, weekend Rp600.000, akhir pekan = malam Jumat & Sabtu, berlaku 1 Jan–31 Des 2026.
- 4 akun peran demo: `resepsionis`, `housekeeping`, `manajer`, `akuntansi` (masing-masing di grup hotel terkait + Internal User).

**Data per test otomatis** (dibuat di `setUp` tiap kelas test): tipe kamar "Deluxe Uji" (`TDLX`, kapasitas 2, tarif dasar Rp500.000), kamar `T201`, tamu "Tamu Uji", dan rate plan Musim Akhir Pekan (weekday Rp500.000 / weekend Rp600.000, akhir pekan Jumat & Sabtu).

---

## Bagian 4 — Hasil (lulus/gagal per skenario, tanggal, potongan log test)

> Hasil di bawah berasal dari **test otomatis** (`odoo-bin -d hotelpro_demo2 -i hotel --test-enable --stop-after-init`), dijalankan **13 Desember 2026 03:53**. Modul `hotel` melaporkan `hotel: 19 tests` dengan **tidak ada** FAIL/ERROR milik `hotel`. Uji manual lewat UI (Bagian 6) belum dilakukan.

| Skenario | Hasil | Tanggal | Bukti (test otomatis) |
|---|---|---|---|
| S1 | **Lulus** | 13-12-2026 | `test_reservation.test_s1_valid_reservation` |
| S2 | **Lulus** | 13-12-2026 | `test_reservation.test_s2_overlap_rejected` |
| S3 | **Lulus** | 13-12-2026 | `test_reservation.test_s3_bad_dates_rejected` |
| S4 | **Lulus** | 13-12-2026 | `test_reservation.test_s4_guest_count_rejected` |
| S5 | **Lulus** | 13-12-2026 | `test_reservation.test_s5_check_in_state` |
| S6 | **Lulus** | 13-12-2026 | `test_reservation.test_s6_room_status_transitions` |
| S7 | **Lulus** | 13-12-2026 | `test_room.test_s7_mark_clean` |
| S8 | **Lulus** | 13-12-2026 | `test_reservation.test_s8_variant_saturday_1night_rejected` |
| S9 | **Lulus** | 13-12-2026 | `test_reservation.test_s9_variant_saturday_2nights_accepted` |
| S10 | **Lulus** | 13-12-2026 | `test_reservation.test_s10_rate_calculation` |
| S11 | **Lulus** | 13-12-2026 | `test_room.test_s11_delete_room_with_reservation` |
| S12 | **Lulus** | 13-12-2026 | `test_security.test_s12_resepsionis_cannot_write_rate_plan` + `test_s12b_manajer_can_write_rate_plan` |
| S13 | **N/A** | — | Folio belum dibangun (PRD §6.5) |

**Potongan log test** (database `hotelpro_demo2`):

```
2026-12-13 03:53:01,148 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s1_valid_reservation ...
2026-12-13 03:53:01,169 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s2_overlap_rejected ...
2026-12-13 03:53:01,195 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s3_bad_dates_rejected ...
2026-12-13 03:53:01,214 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s4_guest_count_rejected ...
2026-12-13 03:53:01,231 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s5_check_in_state ...
2026-12-13 03:53:01,266 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s6_room_status_transitions ...
2026-12-13 03:53:01,288 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s8_variant_saturday_1night_rejected ...
2026-12-13 03:53:01,302 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s9_variant_saturday_2nights_accepted ...
2026-12-13 03:53:01,128 INFO ... odoo.addons.hotel.tests.test_reservation: Starting TestReservation.test_s10_rate_calculation ...
2026-12-13 03:53:01,317 INFO ... odoo.addons.hotel.tests.test_room: Starting TestRoom.test_s11_delete_room_with_reservation ...
2026-12-13 03:53:01,330 INFO ... odoo.addons.hotel.tests.test_room: Starting TestRoom.test_s7_mark_clean ...
2026-12-13 03:53:01,339 INFO ... odoo.addons.hotel.tests.test_security: Starting TestSecurity.test_s12_resepsionis_cannot_write_rate_plan ...
2026-12-13 03:53:01,359 INFO ... odoo.addons.base.models.ir_model: Access Denied by ACLs for operation: write, uid: 173, model: hotel.rate.plan   ← diharapkan (S12)
2026-12-13 03:53:01,363 INFO ... odoo.addons.hotel.tests.test_security: Starting TestSecurity.test_s12b_manajer_can_write_rate_plan ...
2026-12-13 03:53:35,018 INFO ... odoo.tests.stats: hotel: 19 tests 0.25s 420 queries
2026-12-13 03:53:35,019 ERROR ... odoo.tests.result: 4 failed, 2 error(s) of 1394 tests when loading database 'hotelpro_demo2'
```

> **Catatan soal 4 failed + 2 error:** semuanya milik modul **`base` bawaan** (`TestConfigManager.test_01/03/04/06`, `TestCommand.test_upgrade_code_*`) akibat perilaku penanganan file config di lingkungan container/CLI — **bukan** dari modul `hotel`. Tidak ada test `hotel` yang gagal.

---

## Bagian 5 — Temuan (kesalahan, penyebab, perbaikan + commit)

**Kesimpulan:** Tidak ada cacat pada kode modul `hotel` yang ditemukan saat verifikasi ini; seluruh test `hotel` lulus. Temuan di bawah adalah kesalahan pada **cara menjalankan uji** (lingkungan/CLI), bukan pada modul, jadi tidak ada perbaikan kode/commit modul yang diperlukan.

### T1. `--without-demo=False` justru menonaktifkan demo data
- **Gejala:** Instalasi `odoo -d <db> -i hotel ... --without-demo=False` menghasilkan database tanpa data demo (0 tipe kamar, 0 kamar, 0 rate plan, akun peran tidak ada).
- **Penyebab:** Odoo membaca `--without-demo` sebagai **string**; nilai `"False"` bersifat truthy sehingga demo dianggap dimatikan. Default (tanpa flag) sebenarnya sudah memuat demo.
- **Perbaikan:** Jangan pakai flag itu; cukup `odoo -d <db> -i hotel --stop-after-init`. Diverifikasi: database `hotelpro_demo3` termuat 2 tipe kamar, 4 kamar, 1 rate plan, dan 4 akun peran.

### T2. `docker compose exec odoo odoo ...` berhenti setelah startup (exit 1)
- **Gejala:** Menjalankan instalasi sebagai instance kedua lewat `exec` di container yang server utamanya sudah jalan → proses keluar dengan kode 1 tepat setelah baris startup, tanpa pesan error lanjutan; database terbentuk kosong.
- **Penyebab:** Konflik pada `data_dir`/proses saat ada instance Odoo yang sudah berjalan di container yang sama.
- **Perbaikan:** Hentikan server utama lalu jalankan instalasi sebagai proses utama container: `docker compose run --rm --no-deps odoo odoo -d <db> -i hotel --stop-after-init`. Diverifikasi: instalasi berjalan penuh (3586 baris log) dan test tereksekusi.

> **Status commit:** `addons/hotel/` belum masuk git (untracked), sehingga belum ada hash commit yang bisa dirujuk. Perubahan data demo akun peran ada di `addons/hotel/data/demo_data.xml`.

---

## Bagian 6 — Panduan langkah uji via UI Odoo

Panduan eksekusi skenario **S1–S13** lewat antarmuka web Odoo (`http://localhost:8069`). Gunakan panduan ini saat mengisi **Bagian 4 (Hasil)**.

### 6.0 Prasyarat

1. **Login** sebagai Administrator: `wahyoedev@gmail.com` (password akun admin).
2. Pastikan menu **Hotel** muncul di app switcher (modul `hotel` terinstal).
3. **Data demo sudah ada** (hasil cek DB): 2 tipe kamar (**Standard** Rp350.000, **Deluxe** Rp500.000), 4 kamar (**101, 102, 201, 202**), 1 rate plan **"Musim Akhir Pekan"** (Deluxe: weekday Rp500.000, weekend Rp600.000, akhir pekan = malam Jumat & Sabtu).
4. **Bersihkan data uji lama** — saat ini DB berisi:
   - `RES/00021` — kamar 201, 11–13 Des 2026, *confirmed*.
   - `RES/00022` — kamar 202, 12–13 Des 2026, *draft*.
   - Untuk uji yang bersih, **batalkan & hapus kedua reservasi ini dulu** (Hotel → Reservasi → buka record → **Batalkan** → lalu hapus dari daftar), atau gunakan kamar lain yang bebas.
5. **Akun peran** untuk S7/S12/S13 kini tersedia sebagai akun demo (dimuat bersama demo data, lihat `addons/hotel/data/demo_data.xml`):
   - **S12** → akun **Resepsionis** (`resepsionis` / `resepsionis123`) & **Manajer** (`manajer` / `manajer123`).
   - **S7 & S13** → akun **Housekeeping** (`housekeeping` / `housekeeping123`).
   - Tambahan: **Akuntansi** (`akuntansi` / `akuntansi123`).
   - _Semua akun adalah Internal User sehingga menu Hotel tampil. Password hanya untuk database demo/uji._

### 6.1 Alur umum membuat & mengonfirmasi reservasi

1. **Hotel → Reservasi → New** (tombol "Buat").
2. Isi field:
   - **Tamu** (`guest_id`) — pilih yang sudah ada, atau ketik nama lalu **Create** (buat baru, mis. "Tamu Uji").
   - **Kamar** (`room_id`) — pilih kamar (mis. `201`).
   - **Check-in** (`checkin_date`) & **Check-out** (`checkout_date`).
   - **Jumlah Tamu** (`guest_count`).
3. **Simpan** → status `Draft`.
4. Buka record → klik **Konfirmasi** → status `Confirmed`.
5. Buka tab **Malam** untuk melihat baris `night` (satu per malam) beserta tarifnya.

> **Catatan:** tombol **Konfirmasi** hanya tampil saat `Draft`; **Check-in** hanya saat `Confirmed`; **Check-out** hanya saat `Checked in`. Ini sesuai state diagram PRD §7.

### 6.2 Langkah per skenario

#### S1 — Reservasi valid → confirmed; baris malam satu per malam
1. Buat reservasi: Tamu "Tamu Uji", Kamar `201`, Check-in **14/12/2026**, Check-out **16/12/2026**, Jumlah tamu **1**.
2. Simpan → **Draft**. Klik **Konfirmasi** → **Confirmed**.
3. Tab **Malam** → **2 baris** (14 & 15 Des). `room_total` = **Rp1.000.000** (2 × weekday 500rb).

#### S2 — Reservasi beririsan pada kamar sama → ditolak
1. Siapkan reservasi A di kamar `201`, 14→16 Des, **Konfirmasi** (dari S1).
2. Buat reservasi B di kamar `201`, Check-in **15/12/2026**, Check-out **17/12/2026**.
3. **Simpan** → sistem **menolak** (muncul error validasi). *(Aturan R2 ditegakkan saat simpan/validasi overlap.)*

#### S3 — Checkout ≤ Checkin → ditolak
1. Buat reservasi: Check-in **15/12/2026**, Check-out **14/12/2026** → **Simpan** → **ditolak**.
2. Buat reservasi: Check-in **15/12/2026**, Check-out **15/12/2026** (sama) → **Simpan** → **ditolak**.

#### S4 — Jumlah tamu > kapasitas → ditolak
1. Buat reservasi di kamar `201` (Deluxe, kapasitas **2**), Jumlah tamu **3**.
2. **Simpan** → **ditolak**.

#### S5 — Check-in dari Draft ditolak; dari Confirmed berhasil
1. Buat reservasi (mis. kamar `202`, 14→16 Des), **Simpan** (Draft).
2. **Verifikasi:** tombol **Check-in** **tidak muncul** saat Draft (di-hide karena `state != confirmed`) — ini guard di UI. *(Penolakan level model dibuktikan test otomatis S5.)*
3. Klik **Konfirmasi** → lalu **Check-in** → status **Checked in**.

#### S6 — Check-in → kamar Occupied; Check-out → kamar Dirty
1. Lanjutkan reservasi di atas: **Check-in** → buka **Hotel → Kamar → `202`** → `status = Occupied`.
2. Kembali ke reservasi → **Check-out** → buka Kamar `202` → `status = Dirty`, `clean_status = Dirty`.

#### S7 — Housekeeping Tandai Bersih → kamar Available
1. Buka **Hotel → Kamar → `202`** (masih `Dirty`).
2. Klik **Tandai Bersih** → `status = Available`, `clean_status = Clean`.
3. *(Untuk verifikasi peran, ulangi sebagai pengguna **Housekeeping** — lihat 6.0 poin 5.)*

#### S8 — [Varian A] 1 malam mencakup malam Sabtu → ditolak
1. Buat reservasi: kamar `201` (bebas setelah S1–S2), Check-in **12/12/2026** (Sabtu), Check-out **13/12/2026** (Minggu) → **Simpan** (Draft).
2. Klik **Konfirmasi** → **ditolak** (R6); status tetap **Draft**.

#### S9 — [Varian A] 2 malam mencakup malam Sabtu → diterima
1. Buat reservasi: Check-in **11/12/2026** (Jumat), Check-out **13/12/2026** (Minggu) → **Simpan** → **Konfirmasi** → **Confirmed**.
2. Tab **Malam** → **2 baris** (11 & 12 Des), tarif masing-masing Rp600.000, `room_total` = **Rp1.200.000**.

#### S10 — Tarif mengikuti rate plan (Contoh 4)
1. Buat reservasi: kamar Deluxe (`201`/`202`), Check-in **10/12/2026** (Kamis), Check-out **13/12/2026** (Minggu) → **Simpan** → **Konfirmasi**.
2. Tab **Malam** → **3 baris**: 10 Des = **Rp500.000**, 11 Des = **Rp600.000**, 12 Des = **Rp600.000**. `room_total` = **Rp1.700.000**.

#### S11 — Menghapus kamar yang masih punya reservasi → ditolak
1. Pastikan sebuah kamar masih punya reservasi (mis. `201` punya reservasi dari S9/S10).
2. **Hotel → Kamar → `201`** → buka menu aksi (ikon gerigi/⋮) → **Hapus**.
3. **ditolak** (error "kamar masih punya reservasi").

#### S12 — Resepsionis tidak ubah rate plan; Manajer bisa
1. **Prasyarat:** akun Resepsionis & Manajer sudah dibuat (belum ada — lihat 6.0 poin 5).
2. Login sebagai **Resepsionis** → **Hotel → Rate Plan → "Musim Akhir Pekan"** → coba ubah `weekday_rate` → **tidak dapat** (field terkunci / AccessError).
3. Login sebagai **Manajer** → ubah `weekday_rate` → **berhasil** tersimpan.

#### S13 — Housekeeping tidak lihat nominal tagihan folio
- ⚠️ **N/A** — model **folio belum ada** (di luar cakupan fase ini, PRD §6.5). Belum dapat diuji sampai modul folio dibangun.
