# Rainy v0.1-beta — Panduan Penguji Beta

Terima kasih sudah ikut menguji **Rainy v0.1-beta**, asisten desktop ringan untuk Windows 10/11 dengan maskot awan interaktif, pantauan hardware real-time, cuaca & jadwal sholat, **Ringkasan Hari Ini (0 Token)**, pemutar musik + lirik tersinkron + **Lirik Melayang**, **Suara Fokus Hujan (offline 0 MB)**, Pomodoro + tugas/clipboard/catatan, saham & berita tech Indonesia, **Auto-Diam Fullscreen**, serta asisten AI Gemini.

---

## 1. Persyaratan Sistem

- **OS:** Windows 10 (build 1903+) atau Windows 11 (64-bit).
- **WebView2 Runtime:** Sudah terpasang bawaan di Windows 11 (pada Windows 10 lama, unduh Microsoft Edge WebView2 Runtime jika diminta).
- **Tidak perlu** memasang Python, Node.js, atau library tambahan apa pun — seluruh runtime sudah dikemas di dalam paket `Rainy`.

---

## 2. Cara Instalasi & Menjalankan

1. Ekstrak folder `Rainy` ke lokasi mana saja (misalnya `C:\Apps\Rainy` atau folder `Documents`).
2. Jalankan **`Rainy.exe`** dengan klik dua kali.
3. Maskot awan Rainy akan muncul di pojok kanan bawah layar (serta ikon di **System Tray**).
4. **Opsional:** Buka **Pengaturan** (ikon roda gigi di pojok kanan atas panel) untuk:
   - Membuat pintasan **Desktop** atau **Start Menu**.
   - Mengaktifkan **Mulai saat Windows Login** (auto-start tanpa jendela terminal).
   - Mengatur kota cuaca & jadwal sholat (ketik manual atau klik **Deteksi** otomatis).

### Catatan Windows SmartScreen (Rilis Beta)

Karena **Rainy v0.1-beta** adalah build uji coba awal yang belum menggunakan *code-signing certificate* berbayar, Windows Defender SmartScreen dapat menampilkan peringatan **"Windows protected your PC"** saat pertama kali membuka `Rainy.exe`:

1. Klik **More info** (*Info selengkapnya*).
2. Klik **Run anyway** (*Tetap jalankan*).

Rainy hanya menjalankan server lokal pada `127.0.0.1:8765` dan tidak mengirim data perangkat ke server pihak ketiga selain API publik yang diminta secara eksplisit (Open-Meteo, Aladhan, Yahoo Finance, RSS berita Indonesia, LRCLIB, dan Gemini API jika Anda mengisi API key sendiri).

---

## 3. Cara Mengisi Gemini API Key (Opsional)

Tanpa API Key, seluruh modul **Home**, **Music**, **Tasks** (Pomodoro, To-Do, Clipboard, Catatan), dan **News** tetap berjalan penuh. Untuk mengaktifkan tab **Chat** dan **Rainy Vision (Tanya Layar)**:

1. Buat API Key gratis di [Google AI Studio](https://aistudio.google.com/apikey).
2. Buka panel Rainy -> klik ikon **Pengaturan** -> bagian **AI & Gemini**.
3. Tempel API Key (`AIza...`) lalu klik **Simpan**. Rainy akan memverifikasi key secara langsung tanpa memakai token.
4. API Key Anda disimpan **terenkripsi secara lokal** menggunakan Windows DPAPI di `%APPDATA%\Rainy\secrets.dat` (tidak disimpan dalam teks polos di folder aplikasi dan tidak pernah dicatat di file log).

---

## 4. Daftar Shortcut Keyboard

| Shortcut | Fungsi |
| :--- | :--- |
| **`Alt + Space`** | Buka / tutup panel Rainy dari aplikasi mana saja & fokus ke Chat *(dapat diganti di **Pengaturan > Shortcut Global** menjadi `Ctrl + Shift + Space` atau `Alt + Q` jika bentrok dengan PowerToys Run)* |
| **`Alt + Shift + S`** | **Rainy Vision (Tanya Layar)** — pilih area layar lalu analisis/terjemahkan/OCR di Chat |
| **`Ctrl + K`** | Buka **Command Palette** (kalkulator cepat, konversi kurs/satuan, peluncur aplikasi Windows) |
| **`Alt + 1` s/d `Alt + 5`** | Pindah cepat antar tab (1 Home, 2 Chat, 3 Music, 4 Tasks, 5 News) |
| **`Ctrl + ,`** | Buka / tutup Pengaturan |
| **`?`** | Buka panduan shortcut interaktif di dalam panel |
| **`Esc`** | Tutup dialog/panel Rainy *(hanya aktif saat jendela Rainy sedang fokus)* |

**Gestur Maskot:**
- **Klik kiri:** Buka / tutup panel.
- **Seret ke tepi kiri/kanan layar:** Maskot otomatis *dock* mengintip di tepi layar agar tidak menghalangi kerja.
- **Klik kanan:** Menu cepat (Buka Panel, Ngumpet ke Pinggir, Sembunyikan Maskot, Always on Top, Reset Posisi).

---

## 5. Cara Melaporkan Bug

Jika menemukan kendala saat pengujian beta:

1. Buka **Pengaturan** -> bagian **Lokasi & Umum** -> klik **Buka Folder Log** (atau buka `%APPDATA%\Rainy\`).
2. Ambil file **`rainy.log`** *(API Key dan rahasia otomatis disensor dari log)*.
3. Kirimkan laporan singkat berisi:
   - Versi Windows & spesifikasi singkat (mis. laptop/desktop, GPU NVIDIA/AMD/Intel).
   - Langkah singkat untuk mengulang bug.
   - Cuplikan atau lampiran `rainy.log` dan screenshot jika memungkinkan.
