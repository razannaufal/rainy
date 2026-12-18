# Rainy v0.1-beta - Panduan Penguji Beta

Terima kasih sudah ikut menguji **Rainy v0.1-beta**, asisten desktop ringan untuk Windows 10/11 dengan maskot awan interaktif, pantauan hardware real-time, cuaca & jadwal sholat, **Ringkasan Hari Ini (0 Token)**, pemutar musik + lirik tersinkron + **Lirik Melayang**, **Suara Fokus Hujan (offline 0 MB)**, Pomodoro + tugas/clipboard/catatan, watchlist saham/IDX/crypto + berita RSS, **Auto-Diam Fullscreen**, kustomisasi tema/layout, custom workflow `/macro`, serta asisten AI (Gemini, Ollama lokal, dan OpenAI-compatible).

---

## 1. Persyaratan Sistem

- **OS:** Windows 10 (build 1903+) atau Windows 11 (64-bit).
- **WebView2 Runtime:** Sudah terpasang bawaan di Windows 11 (pada Windows 10 lama, unduh Microsoft Edge WebView2 Runtime jika diminta).
- **Tidak perlu** memasang Python, Node.js, atau library tambahan apa pun karena seluruh runtime sudah dikemas di dalam paket `Rainy`.

---

## 2. Cara Instalasi & Menjalankan

1. Ekstrak folder `Rainy` ke lokasi mana saja (misalnya `C:\Apps\Rainy` atau folder `Documents`).
2. Jalankan **`Rainy.exe`** dengan klik dua kali.
3. Maskot awan Rainy akan muncul di pojok kanan bawah layar (serta ikon di **System Tray**).
4. **Opsional:** Buka **Pengaturan** (ikon roda gigi di pojok kanan atas panel) untuk:
   - Mengatur tema (**Terang/Gelap/Sistem**), **6 warna aksen**, **ukuran panel**, dan tab/widget yang tampil di tab **Tampilan**.
   - Mengatur **Watchlist Saham/IDX/Crypto**, **Custom RSS**, **durasi Pomodoro**, dan **ambang peringatan hardware** di tab **Konten**.
   - Membuat pintasan **Desktop** atau **Start Menu**, mengaktifkan **Mulai saat Windows Login**, dan mengatur kota cuaca/sholat di tab **Umum**.

### Catatan Windows SmartScreen (Rilis Beta)

Karena **Rainy v0.1-beta** adalah build uji coba awal yang belum menggunakan *code-signing certificate* berbayar, Windows Defender SmartScreen dapat menampilkan peringatan **"Windows protected your PC"** saat pertama kali membuka `Rainy.exe`:

1. Klik **More info** (*Info selengkapnya*).
2. Klik **Run anyway** (*Tetap jalankan*).

Rainy hanya menjalankan server lokal pada `127.0.0.1:8765` dan tidak mengirim data perangkat ke server pihak ketiga selain API publik yang diminta fitur aktif (Open-Meteo, Aladhan, Yahoo Finance, RSS berita, LRCLIB, iTunes, Cloudflare Speedtest, serta provider AI pilihan Anda).

---

## 3. Cara Setup Asisten AI (Opsional)

Tanpa API Key, seluruh modul **Home**, **Music**, **Suara Fokus**, **Tasks** (Pomodoro, To-Do, Clipboard, Catatan), **News**, dan **Command Palette** tetap berjalan penuh. Untuk mengaktifkan tab **Chat** dan **Rainy Vision (Tanya Layar)**:

1. Buka panel Rainy -> klik ikon **Pengaturan** -> tab **AI & Macro**, lalu pilih provider AI:
   - **Gemini:** buat API Key gratis di [Google AI Studio](https://aistudio.google.com/apikey), tempel (`AIza...`), lalu klik **Simpan**.
   - **Ollama Lokal:** arahkan ke server Ollama lokal (`http://127.0.0.1:11434`), klik **Tes & Deteksi Model**, lalu **Simpan**.
   - **OpenAI-Compat:** pilih preset cepat (**OpenAI**, **OpenRouter**, **Groq**, **DeepSeek**, **LM Studio**) atau isi Base URL `/v1` + Model ID + API Key jika dibutuhkan.
2. API Key Anda disimpan **terenkripsi secara lokal** menggunakan Windows DPAPI di `%APPDATA%\Rainy\secrets.dat` (tidak pernah ditulis dalam teks polos di folder aplikasi dan otomatis disensor di file log).

---

## 4. Daftar Shortcut Keyboard

| Shortcut | Fungsi |
| :--- | :--- |
| **`Alt + Space`** | Buka / tutup panel Rainy dari aplikasi mana saja & fokus ke Chat *(dapat diganti di **Pengaturan > Umum > Shortcut Global** ke `Ctrl + Shift + Space`, `Alt + Q`, atau **Rekam Custom**)* |
| **`Alt + Shift + S`** | **Rainy Vision (Tanya Layar)** untuk memilih area layar lalu analisis/terjemahkan/OCR di Chat |
| **`Ctrl + K`** | Buka **Command Palette** (kalkulator cepat, konversi kurs/satuan, peluncur aplikasi Windows, `/command`, dan `/macro`) |
| **`Alt + 1` s/d `Alt + 5`** | Pindah cepat antar tab (1 Home, 2 Chat, 3 Music, 4 Tasks, 5 News) |
| **`Ctrl + ,`** | Buka / tutup Pengaturan |
| **`?`** | Buka panduan shortcut interaktif di dalam panel |
| **`Esc`** | Tutup dialog/panel Rainy *(hanya aktif saat jendela Rainy sedang fokus)* |

**Gestur Maskot:**
- **Klik kiri:** Buka / tutup panel.
- **Seret ke tepi kiri/kanan layar:** Maskot otomatis *dock* mengintip di tepi layar agar tidak menghalangi kerja.
- **Klik kanan:** Menu cepat (Buka Panel, Ngumpet ke Pinggir, Sembunyikan Maskot, Always on Top, Reset Posisi).

---

## 5. Cara Melaporkan Bug & Request Update Fitur

Semua laporan bug maupun permintaan update fitur dikirim langsung melalui **GitHub Issues**:
**[https://github.com/razannaufal/rainy/issues](https://github.com/razannaufal/rainy/issues)**

### Melaporkan Bug

1. Buka **[Buat Issue Baru di GitHub](https://github.com/razannaufal/rainy/issues/new)** dengan judul jelas (mis. `[Bug] Lirik tidak muncul di Spotify`).
2. Buka **Pengaturan -> Umum -> Lokasi & Umum -> Buka Folder Log** (atau buka `%APPDATA%\Rainy\`), lalu ambil file **`rainy.log`** *(API Key dan rahasia otomatis disensor dari log)*.
3. Isi deskripsi issue dengan:
   - Versi Windows & spesifikasi singkat (mis. Windows 11, laptop/desktop, GPU NVIDIA/AMD/Intel).
   - Langkah singkat untuk mengulang bug.
   - Cuplikan atau lampiran `rainy.log` dan screenshot jika memungkinkan.

### Request / Usul Update Fitur

1. Buka **[Buat Issue Baru di GitHub](https://github.com/razannaufal/rainy/issues/new)** dengan awalan judul `[Feature] ...` (mis. `[Feature] Tambah widget kurs crypto di tab Home`).
2. Jelaskan fitur atau pembaruan yang diinginkan, alasan pemakaiannya, dan contoh perilaku yang diharapkan.
