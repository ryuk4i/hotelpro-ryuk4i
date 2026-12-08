# HotelPro — Setup Lingkungan Kerja

## Cara Menjalankan Odoo 18
1. Masuk ke folder proyek `hotelpro`.
2. Jalankan container Docker di latar belakang:
   ```bash
   docker compose up -d
   ```
3. Akses Odoo di browser melalui `http://localhost:8069`.
4. Untuk melihat log atau restart setelah mengubah kode:
   ```bash
   docker compose logs -f odoo
   docker compose restart odoo
   ```

## Spesifikasi Perangkat
- **Sistem Operasi:** Windows (64-bit) dengan WSL  3.0.5.0
- **RAM:** 8 GB / 16 GB *(sesuaikan dengan RAM laptop Anda)*

## Kendala Instalasi & Cara Mengatasinya
1. **WSL versi lama & `wsl --update` macet saat instal Docker Desktop:**
   - *Solusi:* Mengaktifkan fitur `Microsoft-Windows-Subsystem-Linux` dan `VirtualMachinePlatform` lewat PowerShell Administrator (`dism.exe`), melakukan restart, lalu menginstal paket pembaruan WSL `.msi` terbaru secara manual.
2. **Autentikasi browser GitHub berulang saat `git push`:**
   - *Solusi:* Membuat Personal Access Token (classic) dengan izin `repo` di pengaturan GitHub dan menggunakannya untuk login pada Git Credential Manager.
