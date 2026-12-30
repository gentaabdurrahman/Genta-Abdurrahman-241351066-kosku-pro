# KosKu Pro — Enterprise Boarding House Management System

Aplikasi web **Sistem Manajemen Kos** berbasis Flask + SQLite dengan desain *SaaS Dashboard* profesional (sidebar navigasi gelap, split-screen login, ikon SVG tajam, kartu statistik modern, dan tipografi Plus Jakarta Sans).

## Akun Default (dari `.env`)
- **ADMIN**: `admin` / `AdminPassword!2026`
- **USER**: `user` / `UserPassword!2026`

## Cara Menjalankan di PowerShell (Port 5001)
```powershell
cd "C:\Users\Genta Abdurrahman\kosku-pro"
docker rm -f app-kos-modern app-kos
docker build -t kosku-pro:v1 .
docker run -d --name app-kos-pro -p 5001:5000 --env-file .env -v "${PWD}/data:/app/data" kosku-pro:v1
docker ps
docker exec app-kos-pro whoami
```
Buka browser di: `http://localhost:5001`
