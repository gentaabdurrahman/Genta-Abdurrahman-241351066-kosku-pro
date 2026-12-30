@echo off
title Menjalankan KosKu Pro...
cd /d "%~dp0"

echo [1/4] Membersihkan container lama jika ada...
docker rm -f app-kos-pro app-kos-modern app-kos >nul 2>&1

echo [2/4] Membangun Docker image kosku-pro:v1...
docker build -t kosku-pro:v1 .
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Gagal build Docker image. Pastikan Docker Desktop sudah menyala!
    pause
    exit /b
)

echo [3/4] Menjalankan container di port 5001...
docker run -d --name app-kos-pro -p 5001:5000 --env-file .env -v "%cd%/data:/app/data" kosku-pro:v1

echo [4/4] Menunggu server siap lalu membuka browser...
timeout /t 3 /nobreak >nul
start http://localhost:5001

echo.
echo KosKu Pro berhasil dijalankan di http://localhost:5001
pause
