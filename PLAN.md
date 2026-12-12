# Plan Pengembangan — HotelPro (modul `hotelpro`)

**Basis:** PRD.md (12 Des 2026)
**Platform:** Odoo 18 Community, Python 3.12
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
addons/hotelpro/
├── __manifest__.py
├── __init__.py
├── models/
│   ├── __init__.py
│   ├── room_type.py        # hotel.room.type
│   ├── room.py             # hotel.room
│   ├── rate.py             # hotel.rate
│   ├── reservation.py      # hotel.reservation
│   ├── folio.py            # hotel.folio
│   └── folio_line.py       # hotel.folio.line
├── security/
│   ├── ir.model.access.csv
│   └── groups.xml
├── views/
│   ├── room_type_views.xml
│   ├── room_views.xml
│   ├── rate_views.xml
│   ├── reservation_views.xml
│   └── folio_views.xml
├── data/
│   └── demo_data.xml       # 60 kamar + tarif contoh
└── tests/
    ├── __init__.py
    ├── test_room_type.py
    ├── test_room.py
    ├── test_rate.py
    ├── test_reservation.py
    └── test_folio.py
```

---

## Fase & Checklist

### Fase 1 — Kerangka modul (PRD §4)
- [ ] `__manifest__.py` berisi: `name` "HotelPro", versi, `depends` (`base`, `product`, `account`), `data` (security → views → data), `category`, bahasa Indonesia.
- [ ] Struktur folder `models/`, `security/`, `views/`, `data/`, `tests/` dibuat.
- [ ] `__init__.py` di root dan `models/__init__.py` me-load semua model dengan urutan benar (room_type → room → rate → reservation → folio → folio_line).
- [ ] `security/groups.xml` mendefinisikan 4 grup: `group_resepsionis`, `group_housekeeping`, `group_manajer`, `group_akuntansi`.

### Fase 2 — Model `hotel.room.type` (PRD §4)
- [ ] Field: `name` (Char), `code` (Char, unique), `capacity` (Integer, default 2), `base_rate` (Monetary, currency Rupiah), `room_ids` (One2many).
- [ ] Constraint: `capacity > 0`.
- [ ] View form + tree + menu, label Bahasa Indonesia.

### Fase 3 — Model `hotel.room` (PRD §4, B13)
- [ ] Field: `name` (Char, unique), `room_type_id` (Many2one), `floor` (Integer), `status` (Selection `available/occupied/dirty/maintenance`), `clean_status` (Selection `clean/dirty`), `active` (Boolean).
- [ ] Constraint B13: `unlink()` diblokir bila kamar punya reservasi (SQL check ke `hotel_reservation`).
- [ ] Method `mark_clean()` → set `clean_status='clean'`, `status='available'` (B8).
- [ ] View form + tree + menu.

### Fase 4 — Model `hotel.rate` (PRD §4, B14)
- [ ] Field: `name`, `room_type_id`, `date_start`, `date_end`, `price_per_night` (Monetary).
- [ ] Constraint B14: `date_end >= date_start`; hanya satu tarif khusus per tipe kamar per tanggal.
- [ ] Method helper `get_rate_for(room_type, date)` → `price_per_night` atau `base_rate` bila tak ada tarif khusus.
- [ ] View form + tree + menu.

### Fase 5 — Model `hotel.reservation` (PRD §4, B1–B7, B11)
- [ ] Field: `name` (sequence), `guest_id` (Many2one res.partner), `room_id` (Many2one), `checkin_date`, `checkout_date`, `nights` (computed), `rate_per_night` (Monetary), `room_subtotal` (computed), `state` (Selection `draft/confirmed/checked_in/checked_out/cancelled`), `folio_id` (Many2one).
- [ ] `nights` computed = `(checkout_date - checkin_date).days`.
- [ ] `room_subtotal` computed = `rate_per_night × nights`.
- [ ] Constraint B2: `checkout_date > checkin_date` → pesan error Bahasa Indonesia.
- [ ] Constraint B1: `_check_no_overlap()` — menolak bila ada reservasi lain dengan kamar sama dan rentang malam beririsan (kecuali dirinya sendiri, dan status bukan `cancelled`).
- [ ] Constraint B3: jumlah tamu ≤ kapasitas tipe kamar.
- [ ] Method `confirm()` → `draft` → `confirmed` (validasi B1 di sini).
- [ ] Method `check_in()` → wajib `confirmed` (B4), kamar tidak `dirty`/`maintenance` (B6), set kamar `occupied` (B7), buat folio otomatis + baris menginap.
- [ ] Method `check_out()` → wajib `checked_in` (B5), set kamar `dirty` (B7).
- [ ] Method `cancel()` → tolak bila `checked_out` (B11).
- [ ] View form (dengan field state) + tree + menu.

### Fase 6 — Model `hotel.folio` & `hotel.folio.line` (PRD §4, B9–B10, B12)
- [ ] `hotel.folio`: `name` (sequence), `reservation_id`, `line_ids`, `room_subtotal` (computed), `other_subtotal` (computed), `service_charge` (computed), `pbjt` (computed), `total` (computed), `state` (`open/finalized`).
- [ ] Computed B12: `service_charge = 10% × (room_subtotal + other_subtotal)`; `pbjt = 10% × (room_subtotal + other_subtotal + service_charge)`; `total = room_subtotal + other_subtotal + service_charge + pbjt`.
- [ ] `hotel.folio.line`: `folio_id`, `description`, `category` (`room/service/other`), `quantity`, `unit_price`, `subtotal` (computed = quantity × unit_price).
- [ ] Constraint B9: folio `finalized` tidak boleh menerima baris baru/perubahan → blokir via method `write()`/`create()` baris.
- [ ] Method `finalize()` → hitung ulang, set `state='finalized'`.
- [ ] Method `action_create_invoice()` → tolak bila bukan `finalized` (B10), buat `account.move`.
- [ ] View form (one2many line) + tree + menu.

### Fase 7 — Keamanan & hak akses (PRD §2, S13–S14)
- [ ] `ir.model.access.csv` — atur akses per model per grup sesuai matriks §2.
  - Resepsionis: CRUD reservasi/folio, no-access hapus kamar & ubah tarif.
  - Housekeeping: hanya read kamar + write `clean_status`; no-access ke folio.
  - Manajer: penuh + ubah tarif + override tarif.
  - Akuntansi: read folio/invoice, no-access operasional.

### Fase 8 — Demo data (PRD §1)
- [ ] `data/demo_data.xml`: 3 tipe kamar (Standard, Deluxe, Suite) + 60 kamar fisik (30/20/10) + contoh tarif khusus.
- [ ] Data demo hanya dimuat saat `--demo`, bukan produksi.

### Fase 9 — Tests (PRD §8, S1–S14)
Setiap skenario jadi test di `tests/`:

| Skenario | Test file | Ringkasan |
|---|---|---|
| S1 | `test_reservation.py` | reservasi valid → `draft` → `confirmed`. |
| S2 | `test_reservation.py` | reservasi kedua beririsan → ditolak (B1). |
| S3 | `test_reservation.py` | `checkout <= checkin` → ditolak (B2). |
| S4 | `test_reservation.py` | tamu > kapasitas → ditolak (B3). |
| S5 | `test_reservation.py` | check-in dari `draft` ditolak (B4). |
| S6 | `test_reservation.py` | check-in → kamar `occupied`; check-out → `dirty` (B7). |
| S7 | `test_room.py` | `mark_clean` → kamar `available` (B8). |
| S8 | `test_folio.py` | folio 2 malam × 500rb + laundry 100rb → service 110rb, PBJT 121rb, total 1.331.000 (B12). |
| S9 | `test_folio.py` | tambah baris ke folio `finalized` → ditolak (B9). |
| S10 | `test_folio.py` | invoice dari folio `open` ditolak; dari `finalized` berhasil (B10). |
| S11 | `test_reservation.py` | cancel `checked_out` → ditolak (B11). |
| S12 | `test_room.py` | hapus kamar punya reservasi → ditolak (B13). |
| S13 | `test_security.py` | Resepsionis tidak ubah tarif; Manajer bisa (B matriks §2). |
| S14 | `test_security.py` | Housekeeping tidak lihat nominal folio (B matriks §2). |

### Fase 10 — Verifikasi akhir
- [ ] Seluruh test lulus: `odoo-bin -i hotelpro --test-enable --stop-after-init` (via docker).
- [ ] Modul terinstal bersih tanpa error di log.
- [ ] Semua pesan error/label Bahasa Indonesia.
- [ ] Checklist kriteria selesai PRD §8 (S1–S14) tercapai.

---

## Catatan teknis
- **Kurasi Rupiah:** gunakan `res.currency` (IDR) sebagai currency default untuk field `Monetary`. Jika `account` belum tersedia, minimal depend `base` + set currency.
- **Overlap B1:** rentang malam dihitung dari `checkin_date` sampai `checkout_date - 1 hari` (kamar dibebaskan pagi hari check-out). Dua rentang beririsan jika `max(checkin_a, checkin_b) < min(checkout_a, checkout_b)`.
- **Ketersediaan:** metode helper `is_available(room, checkin, checkout)` dipakai view & test.
- **Invoice:** `action_create_invoice()` memakai `account.move` bawaan Odoo dengan satu line per baris folio.
- **Test keamanan:** gunakan `@tagged('post_install', '-at_install')` dan user mock per grup.

---

*Setelah plan disetujui, implementasi berjalan fase demi fase. Tiap fase selesai = checklist fase tercentang + test fase lulus.*
