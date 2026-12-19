# Uji Pembayaran, Korporat & Night Audit (modul `hotel`, LIK-04)

**Modul:** `hotel` · **Varian:** A (Denda late check-out)
**Database uji:** `hotel_l4t4` (test otomatis) · **Tanggal:** 18 Desember 2026
**Penguji:** _TriRahayu_ · **Referensi:** `docs/PRD.md` §6B

---

## Bagian 1 — Aturan yang diuji (dikutip dari PRD §6B)
- **P1.** DP = `ceil(total × dp% / 1000) × 1000`, dibatasi ≤ total.
- **P2.** DP adalah kewajiban, bukan pendapatan; dijurnal sebagai kredit piutang lalu dijodohkan dengan invoice.
- **C1.** Bila `corporate_id` diisi, pihak ditagih = perusahaan.
- **N1–N6.** Night audit berurutan, tolak belum check-out, no-show otomatis, kunci folio, rumus okupansi/ADR/RevPAR.
- **V1–V3.** Late check-out: ≤3 jam → 50%, >3 jam → 100%, tepat 3 jam = 50%, denda masuk folio + pajak "++".

## Bagian 2 — Daftar skenario (Diketahui – Ketika – Maka)

1. **DP terjodohkan dengan invoice.**
   - Diketahui: reservasi total Rp1.210.000 dan telah dibuat invoice-nya.
   - Ketika: DP Rp363.000 dicatat dan diposting.
   - Maka: sisa tagihan invoice = Rp847.000, status bayar "Sebagian".

2. **Invoice kedua tidak menagih ulang.**
   - Diketahui: invoice pertama sudah terbit.
   - Ketika: satu charge baru ditambahkan lalu Buat Invoice ditekan lagi.
   - Maka: invoice kedua hanya berisi charge baru itu.

3. **Invoice tamu korporat atas nama perusahaan.**
   - Diketahui: reservasi dengan Perusahaan "PT Maju Jaya".
   - Ketika: Buat Invoice.
   - Maka: partner invoice = PT Maju Jaya (bukan tamu).

4. **Charge ke tanggal yang sudah diaudit ditolak.**
   - Diketahui: night audit tanggal 1 Jun 2020 sudah ditutup.
   - Ketika: menambah baris folio bertanggal 1 Jun 2020.
   - Maka: ditolak (tanggal terkunci).

5. **Audit tidak boleh melompati tanggal.**
   - Diketahui: audit terakhir 1 Jun 2020.
   - Ketika: mencoba menutup 3 Jun 2020.
   - Maka: ditolak (yang boleh hanya 2 Jun 2020).

6. **Calon no-show menjadi No-show saat hari ditutup.**
   - Diketahui: reservasi `confirmed` check-in 1 Jun 2020, belum check-in.
   - Ketika: night audit 1 Jun 2020 ditutup.
   - Maka: reservasi menjadi `no_show` (stok dilepas).

7. **Tolak menutup bila masih ada tamu belum check-out.**
   - Diketahui: reservasi `checked_in` dengan check-out 1 Jun 2020.
   - Ketika: night audit 1 Jun 2020 ditutup.
   - Maka: ditolak.

8. **[Varian A] Tepat 3 jam → denda 50% (kasus batas).**
   - Diketahui: malam terakhir Rp500.000, jam check-out 12:00.
   - Ketika: check-out pukul 15:00 (tepat 3 jam).
   - Maka: denda Rp250.000 (50%) masuk folio.

9. **[Varian A] Lebih dari 3 jam → denda 100%.**
   - Diketahui: malam terakhir Rp500.000.
   - Ketika: check-out pukul 16:00 (4 jam).
   - Maka: denda Rp500.000 (100%).

10. **[Varian A] Tepat waktu → tidak ada denda.**
    - Diketahui: malam terakhir Rp500.000.
    - Ketika: check-out pukul 12:00.
    - Maka: tidak ada baris denda late check-out.

## Bagian 3 — Data uji
- Odoo 18 Community via Docker (`odoo:18.0`), PostgreSQL 16.
- Tipe kamar kapasitas 2 (tarif dasar Rp500.000 / Rp0 sesuai test), kamar fisik, tamu uji.
- Pajak Service Charge 10% (urutan 1, memengaruhi dasar) + PBJT 10% (urutan 2).
- Tanggal test dipilih hari Senin (agar tidak menyentuh aturan malam Sabtu); untuk night audit dipakai tanggal lampau (2020).

## Bagian 4 — Hasil
Dijalankan: `docker compose run --rm --no-deps odoo odoo -d hotel_l4t4 -i hotel --test-tags /hotel --stop-after-init --log-level=test`

| No | Skenario | Test | Hasil |
|---|---|---|---|
| 1 | DP terjodohkan | `test_payment.test_dp_reconciled_with_invoice` | **Lulus** |
| 2 | Invoice kedua tidak dobel | `test_folio.test_second_invoice_only_new_charge` | **Lulus** |
| 3 | Korporat atas nama perusahaan | `test_payment.test_corporate_invoice_partner` | **Lulus** |
| 4 | Charge tanggal diaudit ditolak | `test_night_audit.test_close_advances_and_locks_folio` | **Lulus** |
| 5 | Audit tidak melompati | `test_night_audit.test_sequential_required` | **Lulus** |
| 6 | No-show saat ditutup | `test_night_audit.test_no_show_on_close` | **Lulus** |
| 7 | Tolak belum check-out | `test_night_audit.test_reject_unclosed_checkout` | **Lulus** |
| 8 | Tepat 3 jam → 50% | `test_late_checkout.test_boundary_exactly_3h_is_50_percent` | **Lulus** |
| 9 | >3 jam → 100% | `test_late_checkout.test_more_than_3h_is_100_percent` | **Lulus** |
| 10 | Tepat waktu → 0 | `test_late_checkout.test_on_time_no_fee` | **Lulus** |
| KPI | Okupansi/ADR/RevPAR | `test_night_audit.test_kpi_matches_manual` | **Lulus** |
| Jurnal | Jurnal varian | `test_late_checkout.test_late_fee_journal` | **Lulus** |

**Potongan log:**
```
odoo.tests.stats: hotel: 61 tests 5.88s 3582 queries
odoo.tests.result: 0 failed, 0 error(s) of 45 tests when loading database 'hotel_l4t4'
EXIT=0
```

> **Catatan angka:** `hotel: 61 tests` adalah hitungan internal Odoo (termasuk sub-assert). Jumlah **test method** sebenarnya **45** (`of 45 tests`), seluruhnya lulus. Rincian: TestReservation 9, TestRoom 2, TestSecurity 2, TestStock 14, TestFolio 5, TestLateCheckout 5, TestNightAudit 5, TestPayment 3.

## Bagian 5 — Jurnal kasus varian (late check-out) vs hitungan manual
Contoh: malam terakhir Rp500.000, check-out telat tepat 3 jam → denda 50% = Rp250.000. Invoice juga memuat baris malam Rp500.000.

**Hitungan manual:** DPP = 500.000 + 250.000 = 750.000; Service 10% = 75.000; PBJT 10% × (750.000 + 75.000) = 82.500; Total = 907.500.

| Akun | Debit | Kredit |
|---|---|---|
| Piutang Usaha | 907.500 | |
| Pendapatan (kamar + denda) | | 750.000 |
| Hutang Service Charge (21220020) | | 75.000 |
| Hutang PBJT (21220010) | | 82.500 |
| **Jumlah** | **907.500** | **907.500** |

Cocok dengan hitungan manual (dibuktikan `test_late_fee_journal`).

## Bagian 6 — KPI satu hari (manual vs sistem)
Hari uji: 2 kamar aktif (tidak ada perawatan), 1 kamar terisi, pendapatan kamar Rp500.000.

| KPI | Hitungan manual | Sistem |
|---|---|---|
| Kamar tersedia | 2 | 2 |
| Kamar terisi | 1 | 1 |
| Okupansi | 1 ÷ 2 = **50%** | 50% |
| ADR | 500.000 ÷ 1 = **500.000** | 500.000 |
| RevPAR | 500.000 ÷ 2 = **250.000** | 250.000 |

Cocok (dibuktikan `test_kpi_matches_manual`).

## Bagian 7 — Temuan
1. **KPI test gagal karena kamar demo ikut terhitung.** Penyebab: `_day_stats` menghitung semua kamar aktif, termasuk 4 kamar demo. Perbaikan: test menonaktifkan kamar lain agar kamar tersedia = 2 (kamar uji). Bukan cacat modul, melainkan isolasi data test.
2. **Harapan jurnal varian salah.** Awalnya test mengharapkan hanya denda (302.500), padahal invoice memuat baris malam juga. Penyebab: `action_create_invoice` menagih semua baris yang belum ditagih. Perbaikan: harapan dikoreksi menjadi 907.500.

**Kasus paling diragukan:** batas **tepat 3 jam**. Dipastikan lewat test khusus (`test_boundary_exactly_3h_is_50_percent`) dan tafsir "sampai 3 jam = 50%" ditulis eksplisit di PRD (V2).


