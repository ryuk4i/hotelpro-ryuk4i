# Plan Pengembangan — HotelPro (modul `hotel`)

**Basis:** docs/PRD.md (12 Des 2026) + materi kursus `isi_rancangan.txt`
**Varian aturan:** A — Minimal 2 malam di akhir pekan
**Platform:** Odoo 18 Community, Python 3.12
**Status:** ✅ Fase 1–9 selesai; Fase 10–11 menunggu uji manual & verifikasi
**Prinsip (dari CLAUDE.md):**
- Bahasa label & pesan error: Bahasa Indonesia.
- Aturan bisnis di model (constraint/method), bukan di view/JS.
- Uang pakai `Monetary`, bukan `Float`.
- Setiap aturan bisnis baru wajib punya test.
- Jangan ubah modul bawaan; perluas dengan `_inherit`.
- **Tulis kode hanya setelah plan ini disetujui.**

---

## Struktur modul yang akan dibangun

```
addons/hotel/
├── __manifest__.py
├── __init__.py
├── models/
│   ├── __init__.py
│   ├── room_type.py        # hotel.room.type
│   ├── room.py             # hotel.room
│   ├── rate_plan.py        # hotel.rate.plan
│   ├── reservation.py      # hotel.reservation
│   └── night.py            # hotel.night
├── security/
│   ├── ir.model.access.csv
│   └── groups.xml
├── views/
│   ├── room_type_views.xml
│   ├── room_views.xml
│   ├── rate_plan_views.xml
│   ├── reservation_views.xml
│   └── night_views.xml
├── data/
│   └── demo_data.xml       # minimal 2 tipe kamar, 4 kamar, 1 rate plan musim akhir pekan
└── tests/
    ├── __init__.py
    ├── test_room_type.py
    ├── test_room.py
    ├── test_rate_plan.py
    ├── test_reservation.py
    └── test_night.py
```

> Catatan: modul diletakkan di `addons/hotel/` sesuai instruksi materi kursus (`addons/hotel`), bukan `addons/hotelpro`.

---

## Fase & Checklist

### Fase 1 — Kerangka modul (PRD §4)
- [x] `__manifest__.py`: `name` "Hotel", versi, `depends` (`base`, `product`, `account`), `data` (security → views → data), bahasa Indonesia.
- [x] Struktur folder `models/`, `security/`, `views/`, `data/`, `tests/` dibuat.
- [x] `__init__.py` root & `models/__init__.py` me-load model dengan urutan benar (room_type → room → rate_plan → reservation → night).
- [x] `security/groups.xml` mendefinisikan 4 grup: `group_resepsionis`, `group_housekeeping`, `group_manajer`, `group_akuntansi`.

### Fase 2 — Model `hotel.room.type` (PRD §4)
- [x] Field: `name`, `code` (unique), `capacity`, `base_rate` (Monetary), `room_ids`, `rate_plan_ids`.
- [x] Constraint: `capacity > 0`.
- [x] View form + tree + menu.

### Fase 3 — Model `hotel.room` (PRD §4, B8)
- [x] Field: `name` (unique), `room_type_id`, `floor`, `status`, `clean_status`, `active`.
- [x] Constraint B8: `unlink()` diblokir bila kamar punya reservasi (SQL check ke `hotel_reservation`).
- [x] Method `mark_clean()` → `clean_status='clean'`, `status='available'` (B7).
- [x] View form + tree + menu.

### Fase 4 — Model `hotel.rate.plan` (PRD §4, B9, R8)
- [x] Field: `name`, `room_type_id`, `date_start`, `date_end`, `weekday_rate`, `weekend_rate`, `weekend_days`.
- [x] Constraint R8: `date_end >= date_start`; hanya satu rate plan berlaku per tipe kamar per tanggal.
- [x] Method helper `get_rate_plan(room_type, date)` → rate plan berlaku, atau `False` bila tak ada.
- [x] Method `get_rate_for(room_type, date)` → tarif malam itu (`weekend_rate` bila malam akhir pekan, `weekday_rate` bila hari kerja, `base_rate` bila tak ada rate plan).
- [x] View form + tree + menu.

### Fase 5 — Model `hotel.reservation` (PRD §6, R1–R6, R9)
- [x] Field: `name` (sequence), `guest_id`, `room_id`, `checkin_date`, `checkout_date`, `nights` (computed), `guest_count`, `rate_plan_id`, `night_ids` (One2many), `room_total` (computed), `state`.
- [x] `nights` computed = `(checkout_date - checkin_date).days`.
- [x] `room_total` computed = jumlah `rate` seluruh baris `night_ids`.
- [x] Constraint R1: `checkout_date > checkin_date`.
- [x] Constraint R2: `_check_no_overlap()` — menolak bila ada reservasi lain kamar sama dengan rentang malam beririsan (kecuali dirinya, status bukan `cancelled`).
- [x] Constraint R3: `guest_count <= capacity`.
- [x] Constraint **R6 (varian A)**: `_check_weekend_min_2_nights()` — bila ada baris malam Sabtu dan `nights < 2` → tolak, pesan Bahasa Indonesia.
- [x] Method `_build_nights()` — buat satu `hotel.night` per malam, tentukan `is_weekend`, `is_saturday`, `rate` dari rate plan.
- [x] Method `confirm()` → `draft` → `confirmed` (validasi R1–R3, R6; bangun `night_ids`).
- [x] Method `check_in()` → wajib `confirmed` (R4), kamar tidak `dirty`/`maintenance` (R5), set kamar `occupied` (R9).
- [x] Method `check_out()` → wajib `checked_in` (R4), set kamar `dirty` (R9).
- [x] Method `cancel()` → tolak bila `checked_out` (R4).
- [x] View form (dengan field state) + tree + menu.

### Fase 6 — Model `hotel.night` (PRD §4, R7)
- [x] Field: `reservation_id`, `date`, `room_id`, `rate_plan_id`, `is_weekend`, `is_saturday`, `rate` (Monetary).
- [x] `is_weekend` & `is_saturday` computed dari tanggal + `weekend_days` rate plan.
- [x] View (read-only, dipakai sebagai baris pada form reservasi).

### Fase 7 — Keamanan & hak akses (PRD §2, S12–S13)
- [x] `ir.model.access.csv` — akses per model per grup sesuai matriks §2.
  - Resepsionis: CRUD reservasi; no-access ubah rate plan & hapus kamar.
  - Housekeeping: hanya read kamar + write `clean_status`; no-access ke folio.
  - Manajer: penuh + ubah rate plan.
  - Akuntansi: read folio/invoice, no-access operasional.

### Fase 8 — Demo data (PRD §1, materi kursus)
- [x] `data/demo_data.xml`: minimal **2 tipe kamar** (Standard, Deluxe), **4 kamar**, **1 rate plan** dengan musim akhir pekan.
- [x] Data demo hanya dimuat saat `--demo`, bukan produksi.

### Fase 9 — Tests (PRD §6.6, S1–S13)
Setiap skenario jadi test di `tests/`:

| Skenario | Test file | Ringkasan |
|---|---|---|
| S1 | `test_reservation.py` | reservasi valid → `draft` → `confirmed`; baris `night` dibuat satu per malam. |
| S2 | `test_reservation.py` | reservasi kedua beririsan → ditolak (R2). |
| S3 | `test_reservation.py` | `checkout <= checkin` → ditolak (R1). |
| S4 | `test_reservation.py` | `guest_count > capacity` → ditolak (R3). |
| S5 | `test_reservation.py` | check-in dari `draft` ditolak; dari `confirmed` berhasil (R4). |
| S6 | `test_reservation.py` | check-in → kamar `occupied`; check-out → `dirty` (R9). |
| S7 | `test_room.py` | `mark_clean` → kamar `available` (B7). |
| S8 | `test_reservation.py` | **[Varian A]** 1 malam mencakup malam Sabtu → ditolak (R6). |
| S9 | `test_reservation.py` | **[Varian A]** 2 malam mencakup malam Sabtu → diterima (R6). |
| S10 | `test_reservation.py` | tarif malam weekend 600rb, weekday 500rb; total Contoh 4 = 1.700.000 (R7). |
| S11 | `test_room.py` | hapus kamar punya reservasi → ditolak (B8). |
| S12 | `test_security.py` | Resepsionis tidak ubah rate plan; Manajer bisa. |
| S13 | `test_security.py` | Housekeeping tidak lihat nominal tagihan folio. |

### Fase 10 — Uji manual & laporan (materi kursus)
- [ ] Pasang modul, isi data contoh (≥2 tipe kamar, ≥4 kamar, 1 rate plan musim akhir pekan).
- [ ] Uji manual semua kriteria selesai, termasuk varian A.
- [ ] Catat hasil uji di `docs/uji/reservasi.md` (format bacaan Pertemuan 3 bagian 6).

### Fase 11 — Verifikasi akhir
- [x] Seluruh test lulus: `odoo-bin -i hotel --test-enable --stop-after-init` (via docker).
- [x] Modul terinstal bersih tanpa error di log.
- [x] Semua pesan error/label Bahasa Indonesia.
- [x] Checklist kriteria selesai PRD §6.6 (S1–S13) tercapai.

---

## Catatan teknis
- **Kurasi Rupiah:** gunakan `res.currency` (IDR) sebagai currency default untuk field `Monetary`.
- **Overlap R2:** rentang malam dari `checkin_date` sampai `checkout_date - 1 hari` (kamar bebas pagi hari check-out). Dua rentang beririsan jika `max(checkin_a, checkin_b) < min(checkout_a, checkout_b)`.
- **Malam Sabtu (varian A):** ditentukan per baris `hotel.night` (`is_saturday`), bukan hanya dari tanggal check-in — karena reservasi 2 malam Jumat–Sabtu mencakup malam Sabtu namun valid.
- **Ketersediaan:** helper `is_available(room, checkin, checkout)` dipakai view & test.
- **Test keamanan:** `@tagged('post_install', '-at_install')` + user mock per grup.
- **Video:** siapkan satu kasus lolos (Contoh 3) & satu ditolak (Contoh 2) untuk rekaman ≤3 menit.

---

*Setelah plan disetujui, implementasi berjalan fase demi fase. Tiap fase selesai = checklist fase tercentang + test fase lulus.*
