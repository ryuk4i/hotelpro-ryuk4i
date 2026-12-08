# HotelPro — aturan project

- Odoo 18 Community, Python 3.12. Modul custom di folder addons/.
- Bahasa label dan pesan error: Bahasa Indonesia.
- Aturan bisnis (validasi, hitungan) ditulis di model (constraint / method),
  bukan di view atau JavaScript.
- Uang dalam Rupiah memakai field Monetary, bukan Float.
- Setiap aturan bisnis baru wajib punya test di addons/<modul>/tests/.
- Jangan mengubah modul bawaan Odoo; perluas dengan _inherit.
- Sebelum menulis kode, jelaskan rencanamu dan tunggu persetujuan.