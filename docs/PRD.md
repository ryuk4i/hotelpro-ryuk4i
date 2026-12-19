# PRD — HotelPro: Fitur Reservasi berbasis Odoo 18

**Modul:** `hotel` (custom, di `addons/hotel/`)
**Platform:** Odoo 18 Community, Python 3.12
**Tanggal:** 12 Desember 2026
**Varian aturan:** **A — Minimal 2 malam di akhir pekan**

Dokumen ini menjelaskan *apa* yang dibangun dan *kenapa*, bukan *bagaimana*. PRD ini sekaligus menjadi acuan perintah ke Claude, sehingga ditulis konkret dan terukur. Bagian **6** adalah spesifikasi fitur reservasi sesuai pola materi kursus; bagian lain memberi konteks hotel.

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
  - Tamu korporat (check-in hari kerja, folio sering ditanggung perusahaan).
  - Tamu leisure / keluarga (weekend, menginap 2–3 malam).

### Masalah yang diselesaikan
Operasional harian dicatat manual (buku tamu fisik + spreadsheet terpisah). Akibatnya:
1. **Dobel-booking** terjadi karena ketersediaan kamar tidak diperiksa otomatis.
2. **Ketersediaan akhir pekan tidak terkelola** — tamu sering memesan satu malam Sabtu, membuat kamar "mati" (tidak bisa disewa malam Jumat atau Minggu yang berdekatan). Inilah akar masalah varian A.
3. **Tarif tidak konsisten** — tidak ada pembedaan tarif hari kerja vs akhir pekan, sehingga pendapatan akhir pekan tidak teroptimalkan.
4. **Status kamar tidak sinkron** — resepsionis tidak tahu kamar mana yang sudah dibersihkan.

### Sasaran
- Nol dobel-booking (ditegakkan constraint sistem).
- Okupansi akhir pekan teroptimalkan: malam Sabtu tidak boleh ditempati sendirian (minimal 2 malam).
- Tarif hari kerja vs akhir pekan terkelola lewat rate plan.
- Status kamar real-time mengikuti pembersihan.

---

## 2. Pengguna dan Perannya

Empat peran, dipetakan ke grup hak akses Odoo. Satu orang dapat memiliki lebih dari satu peran.

| Peran | Grup Odoo | Boleh melakukan | Tidak boleh melakukan |
|---|---|---|---|
| **Resepsionis** | `hotel.group_resepsionis` | Membuat/mengubah reservasi, check-in, check-out, menambah item ke folio, menerima pembayaran. | Menghapus kamar, mengubah rate plan, mengubah konfigurasi pajak. |
| **Housekeeping** | `hotel.group_housekeeping` | Mengubah status kebersihan kamar (`dirty` → `clean`). | Melihat nominal tagihan, membuat reservasi, mengubah status reservasi. |
| **Manajer** | `hotel.group_manajer` | Semua hak resepsionis + mengubah rate plan, override tarif reservasi, membatalkan reservasi, melihat semua laporan. | Menghapus data historis (reservasi yang sudah check-out). |
| **Akuntansi** | `hotel.group_akuntansi` | Melihat folio & invoice, memvalidasi pembayaran, mem-posting ke jurnal akuntansi. | Mengubah data operasional kamar/reservasi, check-in/check-out. |

---

## 3. Alur Bisnis Utama

Dari tamu memesan sampai pembayaran. Setiap langkah menyatakan pelakunya dan hasilnya.

1. **Cek ketersediaan** (Resepsionis)
   Input tanggal check-in, check-out, tipe kamar. Sistem menampilkan kamar yang bebas pada seluruh malam diminta.
2. **Buat reservasi** (Resepsionis)
   Pilih kamar, isi data tamu, tanggal. Status awal `draft`. Rate plan dipilih otomatis berdasar tanggal & tipe kamar.
3. **Konfirmasi reservasi** (Resepsionis / Manajer)
   `draft` → `confirmed`. Sistem menolak bila kamar sudah terpakai (B2) atau melanggar aturan varian (R6). Pada langkah ini sistem membuat satu baris **malam** per malam menginap.
4. **Check-in** (Resepsionis)
   `confirmed` → `checked_in`. Status kamar → `occupied`. Folio dibuat otomatis.
5. **Selama menginap — tambah biaya ke folio** (Resepsionis)
   Biaya tambahan (laundry, minibar, dsb.) dicatat sebagai baris folio.
6. **Check-out** (Resepsionis)
   `checked_in` → `checked_out`. Status kamar → `dirty`.
7. **Finalisasi folio** (Resepsionis)
   Sistem menghitung service charge 10% dan PBJT 10% atas (subtotal + service). Folio difinalisasi, menjadi dasar invoice.
8. **Terbitkan invoice** (Resepsionis / Akuntansi)
   Dari folio final dibuat invoice ke tamu/perusahaan.
9. **Catat pembayaran** (Resepsionis / Akuntansi)
   Pembayaran dicatat; sisa tagihan diperbarui. Lunas ketika pembayaran = total tagihan.
10. **Kamar kembali ke daftar bersih** (Housekeeping)
    `dirty` → `clean`; kamar kembali tersedia.

---

## 4. Data yang Dikelola

Model inti modul `hotel`. Semua uang memakai field `Monetary` (Rupiah), bukan `Float`.

### Diagram relasi data

```mermaid
erDiagram
    ROOM_TYPE ||--o{ ROOM : "memiliki"
    ROOM_TYPE ||--o{ RATE_PLAN : "berlaku"
    ROOM ||--o{ RESERVATION : "ditempati"
    PARTNER ||--o{ RESERVATION : "tamu"
    RESERVATION ||--o{ NIGHT : "terdiri atas"
    RATE_PLAN ||--o{ NIGHT : "menentukan tarif"
```

### `hotel.room.type` — Tipe Kamar
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nama tipe (Standard / Deluxe / Suite). |
| `code` | Char | Kode singkat, unik. |
| `capacity` | Integer | Kapasitas maksimum orang. |
| `base_rate` | Monetary | Tarif dasar per malam (Rp). |
| `room_ids` | One2many | Daftar kamar fisik tipe ini. |
| `rate_plan_ids` | One2many | Rate plan yang berlaku untuk tipe ini. |

### `hotel.room` — Kamar Fisik
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nomor kamar, unik (mis. "301"). |
| `room_type_id` | Many2one | Tipe kamar. |
| `floor` | Integer | Lantai. |
| `status` | Selection | `available` / `occupied` / `dirty` / `maintenance`. |
| `clean_status` | Selection | `clean` / `dirty`. |
| `active` | Boolean | Kamar nonaktif (mis. renovasi). |

### `hotel.rate.plan` — Rate Plan (dengan musim akhir pekan)
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nama rate plan (mis. "Musim Akhir Pekan"). |
| `room_type_id` | Many2one | Berlaku untuk tipe kamar. |
| `date_start` | Date | Mulai berlaku. |
| `date_end` | Date | Akhir berlaku. |
| `weekday_rate` | Monetary | Tarif per malam hari kerja (Senin–Kamis, Rp). |
| `weekend_rate` | Monetary | Tarif per malam akhir pekan (Jumat & Sabtu, Rp). |
| `weekend_days` | Selection | Hari yang dihitung akhir pekan. Default `jumat_sabtu`. |

> Bila tidak ada rate plan yang berlaku pada suatu tanggal, sistem memakai `base_rate` tipe kamar.

### `hotel.reservation` — Reservasi
| Field | Tipe | Keterangan |
|---|---|---|
| `name` | Char | Nomor reservasi (sequence). |
| `guest_id` | Many2one | Tamu (partner). |
| `room_id` | Many2one | Kamar yang ditempati. |
| `checkin_date` | Date | Tanggal check-in. |
| `checkout_date` | Date | Tanggal check-out. |
| `nights` | Integer | Jumlah malam (computed). |
| `guest_count` | Integer | Jumlah tamu. |
| `rate_plan_id` | Many2one | Rate plan terpakai. |
| `night_ids` | One2many | Baris malam (satu per malam menginap). |
| `room_total` | Monetary | Jumlah tarif seluruh malam. |
| `state` | Selection | `draft` / `confirmed` / `checked_in` / `checked_out` / `no_show` / `cancelled`. |

### `hotel.night` — Malam
| Field | Tipe | Keterangan |
|---|---|---|
| `reservation_id` | Many2one | Reservasi induk. |
| `date` | Date | Tanggal malam tersebut. |
| `room_id` | Many2one | Kamar pada malam itu. |
| `rate_plan_id` | Many2one | Rate plan yang menentukan tarif. |
| `is_weekend` | Boolean | Apakah malam ini termasuk akhir pekan. |
| `is_saturday` | Boolean | Apakah malam ini malam Sabtu (dipakai varian A). |
| `rate` | Monetary | Tarif malam ini. |

> Model `hotel.night` merekam **satu baris per malam**. Ini membuat aturan varian A (malam Sabtu) dan penentuan tarif weekend dapat diperiksa secara eksplisit per malam.

---

## 5. Aturan Bisnis Global

Aturan yang diawali **[constraint]** ditegakkan otomatis oleh sistem di model.

- **B1. [constraint]** `checkout_date` harus lebih besar dari `checkin_date`; jumlah malam minimal 1.
- **B2. [constraint]** Satu kamar fisik tidak boleh dipakai dua reservasi pada malam yang sama (rentang malam beririsan).
- **B3. [constraint]** Jumlah tamu tidak boleh melebihi kapasitas tipe kamar.
- **B4. [constraint]** Check-in hanya dari status `confirmed`; check-out hanya dari `checked_in`.
- **B5. [constraint]** Kamar tidak boleh di-check-in bila status `dirty` atau `maintenance`.
- **B6.** Saat check-in kamar → `occupied`; saat check-out kamar → `dirty`.
- **B7.** Kamar kembali `available` hanya setelah housekeeping mengubah `clean_status` → `clean`.
- **B8. [constraint]** Kamar tidak boleh dihapus bila masih punya reservasi.
- **B9.** Rate plan yang berlaku pada tanggal menginap menggantikan `base_rate`; hanya satu rate plan boleh berlaku per tipe kamar per tanggal.

---

## 6. Spesifikasi Fitur Reservasi

Bagian ini adalah spesifikasi inti yang dibangun dan dibuktikan pada tugas ini, mengikuti pola materi kursus (tujuan, data, aturan bernomor, contoh angka, di luar cakupan, kriteria selesai).

### 6.1 Tujuan
Reservasi adalah jantung operasional hotel: mencatat siapa menginap di kamar mana pada malam mana, dan memastikan satu kamar tidak dipakai dua kali. Fitur ini menangani pembuatan, konfirmasi, pembatalan, check-in, dan check-out reservasi, beserta penetapan tarif per malam.

**Tujuan khusus varian A:** mengoptimalkan okupansi akhir pekan dengan melarang reservasi yang mencakup malam Sabtu tetapi hanya 1 malam.

### 6.2 Data
- `hotel.room.type` (tipe kamar), `hotel.room` (kamar), `hotel.rate.plan` (rate plan + musim akhir pekan), `hotel.reservation` (reservasi), `hotel.night` (malam).
- Field kunci dan relasi seperti pada Bagian 4.

### 6.3 Aturan bernomor
Aturan reservasi, ditegakkan di model. Aturan varian A ditandai **[Varian A]**.

- **R1. [constraint]** `checkout_date > checkin_date`; minimal 1 malam.
- **R2. [constraint]** Satu kamar tidak boleh dipakai dua reservasi pada malam yang sama.
- **R3. [constraint]** `guest_count ≤ capacity` tipe kamar.
- **R4. [constraint]** Check-in hanya dari `confirmed`; check-out hanya dari `checked_in`; pembatalan dilarang setelah `checked_out`.
- **R5. [constraint]** Kamar tidak boleh di-check-in bila `dirty` atau `maintenance`.
- **R6. [Varian A — constraint]** Reservasi yang mencakup **malam Sabtu** wajib memiliki **minimal 2 malam**.
  - Malam Sabtu didefinisikan sebagai malam yang tanggalnya hari Sabtu (mis. malam tanggal 12 Des 2026, yang menginap dari Sabtu ke Minggu).
  - Aturan ini **tidak ada** di source code Jago Hotel.
- **R7.** Saat konfirmasi, sistem membuat satu baris `hotel.night` per malam menginap; tarif tiap malam ditentukan rate plan (weekend vs weekday) atau `base_rate` bila tak ada rate plan.
- **R8. [constraint]** Hanya satu rate plan boleh berlaku per tipe kamar per tanggal.
- **R9.** Saat check-in kamar → `occupied`; saat check-out kamar → `dirty`.
- **R10. [constraint]** Stok per tipe kamar per malam: jumlah reservasi yang memegang stok untuk suatu tipe kamar pada satu malam tidak boleh melebihi jumlah kamar yang dapat dijual pada malam itu.
- **R11.** Reservasi memegang stok saat status `confirmed`, `checked_in`, atau `checked_out`. Status `draft`, `no_show`, dan `cancelled` tidak memegang stok.
- **R12.** Kamar tidak dihitung sebagai stok bila berstatus `maintenance` (perawatan/diblokir) atau nonaktif (`active = False`).
- **R13.** Pengecekan stok dikunci di database (`SELECT … FOR UPDATE` pada baris tipe kamar) agar dua reservasi bersamaan tidak sama-sama lolos (race condition).

### 6.4 Contoh angka
Rate plan Deluxe: tarif hari kerja **Rp500.000**, tarif akhir pekan **Rp600.000**. Akhir pekan = malam Jumat & Sabtu.

**Contoh 1 — Menginap 2 malam hari kerja (lolos semua aturan):**
| Malam | Tanggal | Hari | Tarif |
|---|---|---|---|
| 1 | 14 Des 2026 | Senin | Rp500.000 |
| 2 | 15 Des 2026 | Selasa | Rp500.000 |
| **Total** | | | **Rp1.000.000** |

Tidak mencakup malam Sabtu → varian A tidak berlaku. Reservasi valid.

**Contoh 2 — Menginap 1 malam Sabtu (DITOLAK varian A):**
| Malam | Tanggal | Hari | Tarif |
|---|---|---|---|
| 1 | 12 Des 2026 | Sabtu | Rp600.000 |
| **Total** | | | **Rp600.000** |

Mencakup malam Sabtu (12 Des), hanya 1 malam → **melanggar R6, ditolak sistem**.

**Contoh 3 — Menginap 2 malam Jumat–Sabtu (lolos varian A):**
| Malam | Tanggal | Hari | Tarif |
|---|---|---|---|
| 1 | 11 Des 2026 | Jumat | Rp600.000 |
| 2 | 12 Des 2026 | Sabtu | Rp600.000 |
| **Total** | | | **Rp1.200.000** |

Mencakup malam Sabtu dan total 2 malam → **lolos R6**. Reservasi valid.

**Contoh 4 — Menginap 3 malam Kamis–Sabtu (lolos varian A, campur tarif):**
| Malam | Tanggal | Hari | Tarif |
|---|---|---|---|
| 1 | 10 Des 2026 | Kamis | Rp500.000 |
| 2 | 11 Des 2026 | Jumat | Rp600.000 |
| 3 | 12 Des 2026 | Sabtu | Rp600.000 |
| **Total** | | | **Rp1.700.000** |

### 6.5 Di luar cakupan
- Pembayaran, invoice, dan perhitungan PBJT/service charge (direncanakan pada modul/fase terpisah).
- Reservasi multi-kamar dalam satu pesanan.
- Integrasi channel manager / OTA.
- Portal tamu / self check-in.
- Diskon, program loyalitas, dan kredit poin.

### 6.6 Kriteria selesai
- **S1.** Reservasi valid → `draft`, lalu `confirmed`; baris `hotel.night` dibuat satu per malam (R7).
- **S2.** Reservasi kedua beririsan malam pada kamar sama → ditolak (R2).
- **S3.** `checkout_date ≤ checkin_date` → ditolak (R1).
- **S4.** `guest_count > capacity` → ditolak (R3).
- **S5.** Check-in dari `draft` ditolak; dari `confirmed` berhasil (R4).
- **S6.** Check-in → kamar `occupied`; check-out → kamar `dirty` (R9).
- **S7.** Housekeeping `clean` → kamar `available` (B7).
- **S8.** **[Varian A]** Reservasi 1 malam yang mencakup malam Sabtu → ditolak (R6).
- **S9.** **[Varian A]** Reservasi 2 malam yang mencakup malam Sabtu → diterima (R6).
- **S10.** Tarif per malam mengikuti rate plan: malam weekend Rp600.000, malam weekday Rp500.000 (R7, Contoh 4).
- **S11.** Menghapus kamar yang masih punya reservasi → ditolak (B8).
- **S12.** Resepsionis tidak dapat mengubah rate plan; Manajer dapat (matriks Bagian 2).
- **S13.** Housekeeping tidak dapat melihat nominal tagihan folio (matriks Bagian 2).

---

## 6A. Folio & Tagihan (Pertemuan 4 / LIK-03)

### 6A.1 Tujuan
Mengubah tagihan tamu menjadi dokumen akuntansi resmi: folio (semua tagihan selama menginap) → invoice → jurnal, dengan pajak hotel "++" dihitung oleh mesin pajak Odoo (`account.tax`), bukan angka di kode. Varian tugas: **A — Harga nett** (tipe kamar tertentu dijual dengan harga sudah termasuk service & PBJT).

### 6A.2 Data
- **Baris malam** (`hotel.night`): satu baris per malam dengan tarif malam itu (dari reservasi). Punya penanda `invoiced`.
- **Baris folio** (`hotel.folio.line`): charge tambahan (laundry, minibar, restoran, early check-in, late check-out, kerusakan, lain-lain). Field: tanggal, kategori, produk, qty, harga satuan, pajak (dari produk), jumlah, penanda `invoiced`.
- **Kategori**: `laundry`, `minibar`, `restoran`, `early_check_in`, `late_check_out`, `kerusakan`, `lain`.
- **Ringkasan reservasi** (`hotel.reservation`): `subtotal_dpp`, `service_charge`, `pbjt`, `total_tagihan` (semuanya terhitung dari mesin pajak).
- **Tipe kamar** (`hotel.room.type`): flag `is_nett` (harga sudah termasuk service & PBJT).

### 6A.3 Aturan bernomor
Aturan folio (dari bacaan bagian 5):
1. Charge hanya bisa ditambahkan ke reservasi yang masih terbuka (`draft`, `confirmed`, `checked_in`).
2. Baris yang sudah ditagih (`invoiced = True`) tidak boleh diubah atau dihapus.
3. Hanya Manajer (`hotel.group_manajer`) yang boleh menghapus charge.
4. Charge tidak boleh bertanggal hari yang sudah ditutup night audit (night audit dibahas Pertemuan 5; di luar cakupan fase ini).
5. Pajak baris folio diambil dari pajak produk, bukan diketik manual.

Aturan pajak:
6. Service charge dan PBJT adalah `account.tax`. **Service charge** urutan 1 dengan "memengaruhi dasar pajak berikutnya" (`include_base_amount = True`) dan penanda `hotel_is_service_charge`; **PBJT** urutan 2. Tarif diambil dari `account.tax`, tidak pernah ditulis di kode.
7. Total "++" adalah 1,1 × 1,1 = **1,21** (bukan 1,20): PBJT dihitung dari harga + service.
8. **[Varian A]** Untuk tipe kamar `is_nett`, harga malam sudah termasuk service & PBJT. Ringkasan, invoice, dan jurnal harus memecahnya mundur: `DPP = nett ÷ 1,21`, lalu `service = DPP × 10%`, `PBJT = (DPP + service) × 10%`. Perhitungan memakai mesin pajak dengan `handle_price_include = True`.

Aturan invoice (`action_create_invoice` dari bacaan bagian 6):
9. Tolak bila reservasi masih `draft`, `cancelled`, atau `no_show`.
10. Susun baris invoice dari malam dan baris folio yang **belum** ditagih: satu baris per malam, satu baris diskon (nilai negatif) bila ada, satu baris per charge folio.
11. Buat `account.move` bertipe `out_invoice` untuk pihak yang ditagih: perusahaan bila tamu korporat, tamunya sendiri bila bukan.
12. Tandai semua baris yang masuk invoice dengan `invoiced = True`, agar tidak tertagih dua kali bila tombol ditekan lagi.
13. Posting invoice (`action_post`) sehingga jurnal terbentuk.

### 6A.4 Contoh angka
Tarif pajak acuan: Service Charge 10%, PBJT 10%.

**Contoh "++" (harga belum termasuk pajak):** DPP Rp1.420.000 → Service Rp142.000 → PBJT Rp156.200 → **Total Rp1.718.200**.

**Contoh varian A (nett):** harga nett **Rp1.210.000** → DPP = 1.210.000 ÷ 1,21 = **Rp1.000.000** → Service 10% = **Rp100.000** → PBJT 10% × (1.000.000 + 100.000) = **Rp110.000** → Total (nett) **Rp1.210.000**.

**Jurnal invoice yang terbentuk** (harga "++", contoh di atas):

| Akun | Debit | Kredit |
|---|---|---|
| Piutang Usaha | 1.718.200 | |
| Pendapatan kamar & layanan | | 1.420.000 |
| Hutang Service Charge (21220020) | | 142.000 |
| Hutang PBJT (21220010) | | 156.200 |
| **Jumlah** | **1.718.200** | **1.718.200** |

### 6A.5 Di luar cakupan
- Pembayaran/DP, pelunasan invoice, dan night audit (Pertemuan 5).
- Diskon korporat (varian B) dan pajak berbeda per kategori (varian C).
- Multi-mata uang dan multi-perusahaan.
- Integrasi F&B/restoran atau persediaan.

### 6A.6 Kriteria selesai
1. PRD punya bagian Folio & Tagihan lengkap dengan aturan varian A.
2. Service charge dan PBJT memakai `account.tax` berurutan (service memengaruhi dasar PBJT) dan akun Hutang Service Charge + Hutang PBJT, bukan tarif di kode.
3. Tabel hitungan manual vs ringkasan vs invoice vs jurnal cocok sampai rupiah (selisih pembulatan dijelaskan).
4. Setiap baris jurnal invoice dijelaskan dengan kalimat sendiri.
5. Terbukti invoice kedua hanya berisi charge yang belum ditagih.
6. Bagian Temuan terisi.

---

## 6B. Pembayaran, Korporat & Night Audit (Pertemuan 5 / LIK-04)

### 6B.1 Tujuan
Mengelola uang yang datang sebelum tagihan (DP) dan pelunasannya, menagih tamu korporat ke perusahaan, menutup hari bisnis lewat night audit, serta mengukur okupansi/ADR/RevPAR. **Varian A — Denda late check-out.**

### 6B.2 Data
- **`res.company`**: `hotel_dp_percent` (default 30), `hotel_checkout_hour` (default 12), `hotel_audit_date` (tanggal audit terakhir).
- **`hotel.reservation`**: `corporate_id`, `invoice_partner_id`, `actual_checkout`, `late_hours`, `late_fee`, `dp_required`, `amount_paid`, `amount_due`, `payment_state`, `invoice_ids`, `payment_ids`.
- **`hotel.night.audit`**: `audit_date`, `rooms_available`, `rooms_occupied`, `room_revenue`, `occupancy`, `adr`, `revpar`, `state`.

### 6B.3 Aturan bernomor
DP:
- **P1.** DP = `ceil(total × dp% / 1000) × 1000`, dibatasi ≤ total.
- **P2.** DP adalah kewajiban (uang muka), bukan pendapatan: dijurnal sebagai kredit piutang lalu dijodohkan dengan invoice.
- **P3.** Reservasi `draft` otomatis menjadi `confirmed` saat pembayaran pertama diposting.
- **P4.** Saat invoice terbit, DP yang belum terpakai dijodohkan; sisa tagihan = total − DP.

Korporat:
- **C1.** Bila `corporate_id` diisi, pihak yang ditagih adalah perusahaan; selain itu tamunya sendiri.

Night audit:
- **N1.** Hari bisnis ditutup **berurutan**: yang boleh ditutup hanya `audit terakhir + 1`.
- **N2.** Tolak menutup tanggal yang belum terjadi.
- **N3.** Tolak bila masih ada tamu belum check-out (status check-in dengan check-out ≤ tanggal audit).
- **N4.** Calon no-show (`confirmed`, check-in ≤ tanggal audit, belum check-in) menjadi `no_show` saat hari ditutup; stoknya dilepas.
- **N5.** Setelah ditutup, folio bertanggal ≤ tanggal audit **terkunci** (tidak bisa ditambah/diubah/dihapus).
- **N6.** `Okupansi = terisi ÷ tersedia × 100%`; `ADR = pendapatan kamar ÷ terisi`; `RevPAR = pendapatan kamar ÷ tersedia`. Kamar tersedia = kamar aktif yang bukan Perawatan.

Varian A (late check-out):
- **V1.** Lewat jam check-out **sampai 3 jam** → denda **50%** tarif malam terakhir; **lebih dari 3 jam** → **100%**.
- **V2.** Kasus batas: **tepat 3 jam** dihitung **50%** ("sampai 3 jam").
- **V3.** Denda otomatis menjadi baris folio kategori **Late Check-out** dan dikenai pajak "++".

### 6B.4 Contoh angka
- **DP:** total Rp1.718.200, DP 30% = 515.460 → dibulatkan ke atas ribuan = **Rp516.000**; sisa = Rp1.202.200.
- **Varian A:** malam terakhir Rp500.000, telat 2 jam → denda Rp250.000; + service Rp25.000 + PBJT Rp27.500 = **Rp302.500**.
- **KPI:** 18 kamar tersedia, 12 terisi, pendapatan kamar Rp7.800.000 → okupansi 66,67%, ADR Rp650.000, RevPAR Rp433.333.

### 6B.5 Di luar cakupan
- Integrasi channel manager/OTA (materi tambahan, tidak wajib LIK).
- Penjurnalan pendapatan per malam otomatis (night audit hanya statistik operasional; pendapatan diakui saat invoice).
- Pengembalian dana (refund) otomatis dan limit kredit korporat (varian C).

### 6B.6 Kriteria selesai
1. PRD punya bagian ini lengkap dengan aturan varian A.
2. Minimal 8 skenario Diketahui–Ketika–Maka (DP terjodohkan, invoice tidak dobel, tagihan korporat, kunci folio, audit berurutan, no-show, 2 skenario varian termasuk kasus batas).
3. Unit test berjalan dan hasilnya dicatat.
4. Jurnal kasus varian cocok dengan hitungan manual.
5. KPI satu hari dihitung manual dan cocok dengan sistem.
6. Video maksimal 3 menit dan bagian Temuan terisi.

---

## 7. Diagram Status Reservasi

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm()
    draft --> cancelled: cancel()
    confirmed --> checked_in: check_in()
    confirmed --> cancelled: cancel()
    confirmed --> no_show: mark_no_show()
    checked_in --> checked_out: check_out()
    checked_out --> [*]
    no_show --> [*]
    cancelled --> [*]
```

**Ringkasan transisi:**
- `draft` → `confirmed` (konfirmasi; di sini baris malam dibuat & varian A divalidasi).
- `draft` / `confirmed` → `cancelled` (pembatalan).
- `confirmed` → `checked_in` (check-in).
- `confirmed` → `no_show` (tamu tidak datang; stok dilepas).
- `checked_in` → `checked_out` (check-out).
- `checked_out`, `no_show`, dan `cancelled` adalah status akhir.

---

## 8. Di Luar Cakupan Global

Sengaja **tidak** dibangun pada fase ini. Claude tidak boleh menambahkan fitur berikut tanpa persetujuan:

1. Integrasi channel manager / OTA (Booking.com, Traveloka, dsb.).
2. Reservasi multi-kamar dalam satu pesanan.
3. Sistem housekeeping lanjutan (penugasan shift, jadwal, checklist per kamar).
4. Inventory F&B / restoran / minibar terintegrasi stok.
5. Penggajian (payroll) dan manajemen karyawan.
6. Program loyalitas / poin tamu.
7. Pembayaran online / payment gateway.
8. Laporan keuangan lanjutan di luar Odoo Accounting bawaan.
9. Modul banquet / event / meeting room.
10. Portal tamu untuk self check-in.

---

*Akhir dokumen. Perubahan atas cakupan atau aturan bisnis wajib memperbarui PRD ini terlebih dahulu sebelum diterapkan ke kode.*
