<p align="center">
  <img src="assets/rainy-logo.png" alt="Logo Rainy" width="128" />
</p>

<h1 align="center">Rainy <code>v0.1-beta</code></h1>

Rainy adalah asisten desktop ringan untuk Windows 10 dan Windows 11 dengan maskot awan interaktif, panel cepat (`Alt + Space`), pantauan hardware real-time, pemutar musik + lirik melayang, suara fokus offline, manajemen tugas, watchlist saham/IDX/crypto, berita RSS, serta asisten AI multi-provider (Gemini, Ollama lokal, dan OpenAI-compatible).

Aplikasi ini dibangun dengan Python (FastAPI, pywebview/WebView2, SQLite WAL) dan Vue 3 + Tailwind CSS v4. Seluruh backend berjalan lokal di `127.0.0.1:8765`, dan paket rilis Windows sudah mandiri tanpa perlu menginstal Python atau Node.js.

<p align="center"><strong>Tech stack:</strong> Python · FastAPI · pywebview · SQLite · Vue 3 · Tailwind CSS v4</p>

> [!NOTE]
> **Catatan pengembang:** Rainy adalah proyek independen tahap `v0.1-beta` yang masih terus dikembangkan. Jika menemukan bug atau ingin mengusulkan fitur baru, silakan buat laporan langsung lewat [GitHub Issues](https://github.com/razannaufal/rainy/issues).

[Preview](#preview-antarmuka) · [Peringatan Unduhan & SmartScreen](#peringatan-unduhan-dan-deteksi-antivirus) · [Cara Pasang](#cara-unduh-dan-menjalankan) · [Fitur Lengkap](#fitur-lengkap) · [Kustomisasi & Pengaturan](#kustomisasi-dan-pengaturan) · [Setup AI Provider](#setup-ai-provider-opsional) · [Shortcut & Perintah](#shortcut-keyboard-dan-perintah-cepat) · [Privasi & Jaringan](#privasi-keamanan-dan-transparansi-jaringan) · [Build dari Source](#menjalankan-dan-build-dari-source-code) · [Lapor Bug & Request Fitur](#melaporkan-bug-dan-request-update-fitur)

![Pratinjau utama Rainy yang menampilkan dashboard Home, Chat AI dengan tool lokal, Music dengan lirik tersinkron, Floating Mini-Lyrics Pill, dan maskot awan interaktif](assets/preview/hero-showcase.png)

*Catatan pratinjau: seluruh gambar pada dokumen ini diambil langsung dari build antarmuka Vue 3 asli Rainy menggunakan data contoh (demo) agar tidak menampilkan data perangkat maupun riwayat pribadi.*

---

## Peringatan Unduhan dan Deteksi Antivirus

> [!WARNING]
> **Harap dibaca sebelum mengunduh atau menjalankan `Rainy.exe`:**
> Rainy masih proyek independen berskala kecil pada tahap `v0.1-beta` dan **belum memiliki sertifikat penandatanganan kode (*code-signing certificate*)**. Karena itu, browser (Edge/Chrome), **Windows Defender SmartScreen**, atau antivirus pihak ketiga dapat menandai paket rilis ini sebagai aplikasi tidak dikenal atau mendeteksinya secara keliru sebagai virus (*false positive*).

### Mengapa Rainy bisa terdeteksi sebagai virus?

Ada dua alasan teknis di balik peringatan tersebut. Pertama, sertifikat *code-signing* komersial (OV/EV) yang dibutuhkan agar penerbit dikenali otomatis oleh Windows memerlukan biaya tahunan yang belum terjangkau untuk proyek independen kecil. Tanpa tanda tangan digital tersebut, Windows SmartScreen otomatis menampilkan dialog *Unknown publisher* pada file `.exe` baru yang belum memiliki reputasi unduhan massal.

Kedua, `Rainy.exe` dikemas menggunakan **PyInstaller** (`--onedir --windowed`) agar pengguna Windows bisa langsung klik dua kali tanpa memasang Python. Mesin heuristik sebagian antivirus sering menandai binary hasil PyInstaller secara generik berdasarkan pola kemasan, bukan karena ada kode berbahaya di dalam aplikasi.

### Langkah aman saat mengunduh dan menjalankan pertama kali

1. **Jika browser memblokir unduhan (Microsoft Edge / Google Chrome)**
   Saat muncul pesan *"Rainy-v0.1-beta-win64.zip isn't commonly downloaded"* atau peringatan serupa:
   - Klik ikon menu (`...`) atau panah di samping nama file pada daftar unduhan.
   - Pilih **Keep** (*Simpan*) -> klik **Show more** (*Tampilkan selengkapnya*) -> pilih **Keep anyway** (*Tetap simpan*).

2. **Jika muncul dialog biru Windows Defender SmartScreen**
   Saat pertama kali membuka `Rainy.exe` dan muncul pesan *"Windows protected your PC"*:
   - Klik **More info** (*Info selengkapnya*).
   - Pastikan nama aplikasi yang tertera adalah `Rainy.exe`, lalu klik **Run anyway** (*Tetap jalankan*).

3. **Jika Windows Security / antivirus langsung mengkarantina file**
   - Buka **Windows Security** -> **Virus & threat protection** -> **Protection history**.
   - Pilih entri terkait `Rainy.exe`, lalu klik **Actions** -> **Restore** (atau **Allow on device**).
   - Jika folder ekstraksi terus dipindai ulang, tambahkan folder tempat kamu mengekstrak Rainy (misalnya `C:\Apps\Rainy`) ke **Virus & threat protection settings -> Manage settings -> Exclusions**.

### Cara memverifikasi keamanan sendiri

Kamu tidak perlu percaya begitu saja pada binary siap pakai. Kamu bisa memeriksa keaslian file rilis atau membangunnya sendiri dari kode sumber:

1. **Cocokkan checksum SHA-256** untuk memastikan file yang kamu unduh identik dengan paket di repositori ini:

| File | Ukuran | SHA-256 |
| :--- | :--- | :--- |
| [`release/Rainy-Setup-v0.1-beta.exe`](release/Rainy-Setup-v0.1-beta.exe) | 29,01 MB | `C2F58C7A0F824E15CC470C3BCF035D83E414B3155FA741818A722A24B4E79D6A` |
| [`release/Rainy-v0.1-beta-win64.zip`](release/Rainy-v0.1-beta-win64.zip) | 35,49 MB | `4C2D9DE1460119D5CC30064721FD4734D58E17A53930809C708ADFC5D96E801C` |
| [`release/Rainy/Rainy.exe`](release/Rainy/Rainy.exe) | 12,32 MB | `7ED03D1B1D42C50BFE7BAE04763ED509378A73CEC39851DB3F04D0E2790C4436` |

Jalankan perintah berikut di PowerShell untuk mengecek hash lokal file yang kamu unduh:

```powershell
Get-FileHash .\Rainy-Setup-v0.1-beta.exe -Algorithm SHA256
Get-FileHash .\Rainy-v0.1-beta-win64.zip -Algorithm SHA256
Get-FileHash .\Rainy\Rainy.exe -Algorithm SHA256
```

2. **Periksa kode sumber secara terbuka:** seluruh kode backend (`main.py`, `backend/`), frontend (`frontend/src/`), dan skrip pengemasan ([`scripts/build_exe.ps1`](scripts/build_exe.ps1)) tersedia di repositori ini.
3. **Build sendiri dari source code:** jika kamu lebih nyaman tidak memakai file `.exe` prebuilt, ikuti bagian [Menjalankan dan Build dari Source Code](#menjalankan-dan-build-dari-source-code) untuk menjalankan langsung lewat Python atau membuat `Rainy.exe` sendiri.

---

## Preview Antarmuka

### 7 State Maskot Awan Real-Time

Maskot awan Rainy mengubah warna dan efek visualnya secara otomatis berdasarkan kondisi sistem, cuaca lokal, waktu sholat, dan aktivitas AI.

![Tujuh state visual maskot Rainy: Normal, Hujan, Panas atau Padat, Baterai Rendah, Mengisi Daya, Waktu Sholat, dan Memproses AI](assets/preview/mascot-states.png)

### Tampilan Setiap Tab dan Fitur

<table>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-home.png" alt="Tab Home Rainy menampilkan cuaca Jakarta, jadwal sholat Kemenag RI, Ringkasan Hari Ini, dan telemetri hardware 2x3" width="380" />
      <br />
      <strong>Home: Cuaca, Sholat &amp; Telemetri 2×3</strong>
      <br />
      <sub>Cuaca Open-Meteo, jadwal sholat Kemenag RI, Ringkasan Hari Ini (0 token), CPU/RAM/GPU/Baterai/SSD/Jaringan, serta Cloudflare Speedtest.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-chat.png" alt="Tab Chat Rainy menampilkan percakapan AI dengan badge pemanggilan tool lokal" width="380" />
      <br />
      <strong>Chat AI Multi-Provider &amp; Rainy Vision</strong>
      <br />
      <sub>Mendukung Gemini, Ollama lokal, dan OpenAI-compatible dengan 21 tool lokal, fallback model otomatis, pelacakan token, dan tangkap layar (<code>Alt + Shift + S</code>).</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-music.png" alt="Tab Music Rainy menampilkan pemutar Windows SMTC Spotify dan lirik tersinkron karaoke" width="380" />
      <br />
      <strong>Music SMTC &amp; Lirik Tersinkron</strong>
      <br />
      <sub>Kontrol media Windows (Spotify, YouTube Music, Edge, VLC), pustaka audio lokal, lirik karaoke LRCLIB, dan tombol Lirik Melayang.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-soundscape.png" alt="Panel Suara Fokus Rainy dengan 4 preset, sleep timer, dan mixer 5 lapisan audio offline" width="380" />
      <br />
      <strong>Suara Fokus Offline (0 MB Audio)</strong>
      <br />
      <sub>Mixer 5 lapisan prosedural Web Audio API (Hujan Ringan, Hujan Deras &amp; Guntur, Brown Noise, Perapian, Kafe), preset bawaan/kustom, dan Sleep Timer.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-tasks.png" alt="Tab Tasks Rainy menampilkan timer Pomodoro 25 menit dan daftar tugas SQLite lokal dengan prioritas" width="380" />
      <br />
      <strong>Tasks: Pomodoro, Clipboard &amp; Catatan</strong>
      <br />
      <sub>Timer fokus Pomodoro persisten, daftar tugas SQLite dengan prioritas, Smart Clipboard anti-password, dan Catatan Kilat yang bisa diubah jadi To-Do.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-news.png" alt="Tab News Rainy menampilkan daftar saham teknologi global dengan sparkline dan berita tech Indonesia" width="380" />
      <br />
      <strong>News: Watchlist &amp; Berita RSS</strong>
      <br />
      <sub>Watchlist saham global, IDX (<code>.JK</code>), maupun Crypto (<code>-USD</code>) dengan grafik intraday sparkline serta feed berita tech Indonesia dan Custom RSS.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/command-palette.png" alt="Command Palette Ctrl+K Rainy menampilkan konversi mata uang 150 USD ke IDR, custom macro, aksi cepat slash, dan daftar aplikasi Windows" width="380" />
      <br />
      <strong>Command Palette (<code>Ctrl + K</code>) &amp; <code>/macro</code></strong>
      <br />
      <sub>Kalkulator matematika aman, konverter kurs/satuan/zona waktu, 13 aksi cepat, workflow kustom <code>/macro</code>, clipboard, dan peluncur aplikasi Windows.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="assets/preview/tab-settings.png" alt="Pengaturan Tampilan Rainy dalam mode Gelap dengan pilihan warna aksen dan ukuran panel" width="380" />
      <br />
      <strong>Kustomisasi Tema, Aksen &amp; Layout</strong>
      <br />
      <sub>Mode Terang/Gelap/Sistem, 6 warna aksen, 3 ukuran panel, tampil/sembunyi tab dan widget Home, serta pengaturan AI Provider &amp; ambang hardware.</sub>
    </td>
  </tr>
</table>

---

## Cara Unduh dan Menjalankan

### Persyaratan Sistem

- Windows 10 (build 1903 atau lebih baru) atau Windows 11 (64-bit).
- Microsoft Edge WebView2 Runtime (sudah terpasang bawaan di Windows 11; pada Windows 10 lama dapat diunduh dari situs resmi Microsoft jika diminta).
- Tidak memerlukan Python, Node.js, atau paket tambahan lain saat memakai rilis `.exe`.

### Opsi 1: Windows Installer (`Rainy-Setup-v0.1-beta.exe` — Paling Mudah)

1. Unduh **`Rainy-Setup-v0.1-beta.exe`** (29,01 MB) dari halaman [**GitHub Releases**](https://github.com/razannaufal/rainy/releases) atau langsung dari [`release/Rainy-Setup-v0.1-beta.exe`](release/Rainy-Setup-v0.1-beta.exe).
2. Klik dua kali **`Rainy-Setup-v0.1-beta.exe`**. Jika Windows Defender SmartScreen muncul, klik **More info** -> **Run anyway** (lihat panduan di [Peringatan Unduhan dan Deteksi Antivirus](#peringatan-unduhan-dan-deteksi-antivirus)).
3. Ikuti wizard instalasi (*Next -> Install*). Rainy dipasang ke `%LOCALAPPDATA%\Programs\Rainy` **tanpa memerlukan hak Administrator/UAC**, otomatis membuat pintasan Start Menu/Desktop, dan menyediakan opsi *Jalankan otomatis saat Windows login*.
4. Selesai — maskot awan Rainy akan langsung muncul di pojok kanan bawah layar bersama ikon di System Tray.

### Opsi 2: Paket Portable (`.zip`, Tanpa Install)

1. Unduh [`release/Rainy-v0.1-beta-win64.zip`](release/Rainy-v0.1-beta-win64.zip) (35,49 MB) dari halaman **GitHub Releases** atau folder `release/`.
   - Jika kamu meng-clone repositori ini secara penuh, folder siap pakai juga tersedia langsung di `release/Rainy/`.
2. Ekstrak seluruh isi arsip ke folder dengan izin tulis normal, misalnya `C:\Apps\Rainy` atau di dalam `Documents`.
3. Pastikan folder `_internal` tetap berada satu folder dengan `Rainy.exe` (jangan memindahkan `Rainy.exe` sendirian keluar dari folder tersebut).
4. Klik dua kali **`Rainy.exe`** untuk menjalankan Rainy.
5. *(Opsional)* Buka ikon **Pengaturan** di pojok kanan atas panel untuk membuat pintasan Desktop/Start Menu, mengaktifkan **Mulai saat Windows Login**, atau mengatur kota cuaca dan jadwal sholat.

Panduan ringkas khusus penguji beta juga tersedia di [`README_BETA.md`](README_BETA.md).

---

## Fitur Lengkap

### 1. Maskot Awan Interaktif (7 State Real-Time)

Maskot awan Rainy (jendela transparan DWM 130×130 px) mengubah warna dan efek visualnya secara otomatis berdasarkan kondisi sistem, cuaca lokal, waktu sholat, dan aktivitas AI. Ambang batas suhu CPU, GPU, RAM, dan baterai bisa dikustomisasi di **Pengaturan -> Konten**.

Urutan prioritas evaluasi state di [`backend/state_engine.py`](backend/state_engine.py):

| Prioritas | State | Pemicu Otomatis (Default) |
| :--- | :--- | :--- |
| 1 | `thinking` | Asisten AI sedang memproses jawaban atau memanggil tool lokal |
| 2 | `hot` | Suhu GPU >= 80°C, suhu CPU >= 85°C, atau pemakaian RAM >= 92% |
| 3 | `low-battery` | Baterai terdeteksi <= 20% dan charger tidak tersambung |
| 4 | `prayer` | 0 sampai 10 menit menjelang waktu sholat berikutnya |
| 5 | `charging` | Charger tersambung dan kapasitas baterai < 98% |
| 6 | `rain` | Kode cuaca Open-Meteo menunjukkan gerimis, hujan, atau badai petir |
| 7 | `normal` | Kondisi bawaan saat sistem berjalan stabil |

### 2. Home (Dashboard Real-Time 0 Token)

Seluruh panel Home berjalan tanpa memakai kuota token AI dan dirancang agar ringan saat idle (setiap widget bisa ditampilkan atau disembunyikan lewat **Pengaturan -> Tampilan**):

- **Cuaca lokal (Open-Meteo):** suhu saat ini, rentang min/maks harian, kelembapan, peluang hujan, kondisi cuaca berbahasa Indonesia, cache SQLite 15 menit, serta koordinat cadangan bawaan untuk 25 kota di Indonesia bila pencarian geocoding sedang lambat.
- **Jadwal sholat 5 waktu (Kemenag RI):** mengambil data dari Aladhan API (`method=20`) lengkap dengan tanggal Hijriah, hitung mundur ke sholat berikutnya, dan tampilan 5 waktu (Subuh, Dzuhur, Ashar, Maghrib, Isya) yang dapat dibuka dengan satu klik.
- **Ringkasan Hari Ini (0 Token):** menggabungkan sapaan waktu, rekomendasi payung, sholat terdekat, 3 tugas prioritas aktif, dan 3 sorotan berita tech secara lokal. Bila provider AI sudah aktif, tersedia tombol **Ringkas AI** untuk meminta rangkuman naratif singkat di tab Chat.
- **Telemetri hardware 2×3:**
  - **CPU:** persentase pemakaian, jumlah core/thread, frekuensi, dan pembacaan suhu WMI bila diizinkan OS.
  - **RAM:** pemakaian GB, kapasitas total, dan persentase.
  - **GPU:** utilisasi, pemakaian VRAM, dan suhu via `nvidia-smi` untuk GPU NVIDIA; deteksi otomatis nama adapter untuk GPU AMD, Intel, dan terintegrasi.
  - **Baterai:** persentase, status pengisian daya, estimasi waktu tersisa, serta tampilan `AC / Desktop` untuk PC tanpa baterai.
  - **Penyimpanan (SSD/Disk):** kapasitas bebas dan persentase pemakaian dengan pemilih partisi dinamis bila perangkat memiliki lebih dari satu drive.
  - **Jaringan & Cloudflare Speedtest:** tipe koneksi (Wi-Fi beserta SSID, Ethernet beserta link speed, VPN, LAN lokal, atau offline), IP lokal (IPv4/IPv6), trafik download/upload real-time, serta tes kecepatan on-demand via Cloudflare (ping, jitter, download 10 MB, upload 2 MB) lengkap dengan tombol **Batal**.
- **Pemantau proses tertinggi:** tombol **Proses** menampilkan 3 proses pemakan CPU dan 3 proses pemakan RAM tertinggi secara on-demand.

### 3. Chat AI Multi-Provider & Rainy Vision (`Alt + Shift + S`)

- **3 pilihan Provider AI:**
  - **Google Gemini:** memakai SDK resmi `google-genai` (dimuat lazy saat chat pertama agar RAM idle tetap rendah). Mendukung pilihan model utama dan cadangan (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-3.7-flash`, `gemini-3.6-flash`, `gemini-3.5-flash`) dengan fallback cascade dan cooldown otomatis.
  - **Ollama Lokal:** terhubung ke server Ollama lokal (default `http://127.0.0.1:11434`) lengkap dengan tombol **Tes & Deteksi Model** (`/api/tags`), berjalan offline tanpa API key.
  - **OpenAI-Compatible:** mendukung endpoint `/v1` kustom dan preset cepat untuk **OpenAI**, **OpenRouter**, **Groq**, **DeepSeek**, dan **LM Studio** (API key disimpan terenkripsi Windows DPAPI dan opsional untuk server lokal).
- **Persona, bahasa, dan kontrol per-tool:** pilih 5 gaya persona (**Asisten Ringkas**, **Senior Engineer**, **Teman Santai**, **Ultra Singkat**, atau **Prompt Kustom** hingga 800 karakter), atur bahasa jawaban (`Indonesia`, `English`, `Otomatis`), dan aktif/nonaktifkan masing-masing dari 21 tool lokal secara granular.
- **21 tool lokal terintegrasi:** Rainy dapat memanggil tool lokal saat relevan, meliputi waktu lokal, kondisi hardware, status jaringan, speedtest, cuaca, jadwal sholat, baca/tambah/selesai/hapus To-Do, berita & RSS, watchlist saham/crypto, status & kontrol pemutar musik, lirik lagu, pencarian clipboard, baca/simpan catatan kilat, buka aplikasi Windows, kalkulator/konverter, serta ringkasan harian.
- **Rainy Vision (Tanya Layar):** tekan `Alt + Shift + S` atau pilih mode tangkap di kolom Chat untuk memilih area layar, menangkap jendela aktif, layar penuh, atau menempel gambar langsung dari clipboard (`Ctrl + V`). Overlay pilih area berjalan di subproses Tkinter singkat agar idle RAM tetap 0 MB. Gambar dikecilkan ke maks 1280 px JPEG, hanya disimpan di RAM selama 5 menit (TTL), dan tidak pernah disimpan ke disk.
- **Dasbor pemakaian token lokal:** mencatat jumlah request, input/output token, tren 7 hari, serta sebaran per model di database SQLite lokal.

### 4. Music, Lirik Tersinkron & Suara Fokus

- **Kontrol media Windows SMTC:** membaca lagu yang sedang diputar di Spotify, YouTube Music (Chrome/Edge), VLC, maupun pemutar media Windows lainnya lengkap dengan cover art, seekbar, kontrol play/pause/next/previous, serta pemilih sesi bila ada lebih dari satu aplikasi media aktif.
- **Lirik karaoke tersinkron & Lirik Melayang:** mengambil lirik tersinkron otomatis dari LRCLIB maupun tag/file `.lrc` lokal, lengkap dengan pencarian manual dan pemilihan kandidat lirik. Saat panel ditutup, mode **Melayang** menampilkan **Floating Mini-Lyrics Pill** satu baris di dekat maskot (*click-through* dan tidak mencuri fokus jendela aktif).
- **Pencarian lagu & musik lokal:** cari lagu atau profil artis (dengan preview 30 detik dari iTunes) atau tambahkan folder/file musik lokal (`.mp3`, `.flac`, `.m4a`, `.wav`, `.ogg`) dengan metadata dibaca melalui `mutagen`.
- **Suara Fokus (Ambient Soundscape Mixer):** mesin audio prosedural berbasis Web Audio API yang 100% offline dan memakan 0 MB file audio. Menyediakan 5 saluran independen (**Hujan Ringan**, **Hujan Deras & Guntur**, **Brown Noise / Angin**, **Perapian Hangat**, **Kafe Tenang**), 4 preset bawaan (**Hujan Malam**, **Deep Focus**, **Kedai Kopi**, **Santai**), fitur simpan **preset mix kustom**, **Sleep Timer** (`Off`, `15m`, `30m`, `60m`) dengan fade-out lembut, serta sinkronisasi otomatis dengan timer Pomodoro.

### 5. Tasks, Smart Clipboard & Catatan Kilat

- **Timer Pomodoro persisten & durasi kustom:** tetap berjalan saat berpindah tab atau menutup panel, tampil ringkas di header panel saat aktif, dapat dibisukan alarmnya, terhubung ke Suara Fokus, serta durasi Fokus (5-120m), Istirahat (1-30m), dan Istirahat Panjang (5-60m) bisa diatur di Pengaturan.
- **Daftar tugas (To-Do List) SQLite:** dukungan 3 tingkat prioritas (`high`, `medium`, `low`), target jam selesai (`HH:MM`), pengeditan langsung, dan tombol hapus tugas selesai.
- **Smart Clipboard History:** memantau perubahan clipboard lewat Win32 `GetClipboardSequenceNumber()` agar beban CPU mendekati nol. Mendukung pencarian, filter tipe (`teks`, `URL`, `kode`, `warna` lengkap dengan pratinjau kotak warna hex/RGB), pin item penting, batas retensi 60 item non-pin, dan tombol kirim teks langsung ke Chat. Secara default melewati salinan dari 12 jenis aplikasi password manager (KeePass, Bitwarden, 1Password, LastPass, Dashlane, Enpass, RoboForm, NordPass, ProtonPass, dll.) serta 8 pola kredensial/API key.
- **Catatan Kilat (Quick Scratchpad):** editor catatan auto-save lokal dengan pin catatan dan fitur konversi 1 klik untuk mengubah baris daftar di catatan menjadi item tugas di To-Do List.

### 6. News (Watchlist Saham/IDX/Crypto & Berita RSS)

- **Watchlist Saham, IDX & Crypto:** bawaan memantau 8 saham tech global (`NVDA`, `AAPL`, `MSFT`, `GOOGL`, `META`, `AMZN`, `TSLA`, `AMD`) via Yahoo Finance dengan harga, persentase harian, status pasar, dan grafik intraday sparkline (cache 5 menit). Tersedia paket preset **Tech Global**, **IDX Bluechip (`.JK`)**, dan **Crypto (`-USD`)**, plus tambah/hapus ticker kustom (maks 16 ticker).
- **Berita teknologi & Custom RSS:** bawaan menggabungkan RSS teknologi Indonesia (**CNBC Tech**, **CNN Teknologi**, **DetikINET**, **Antara Tekno**, cache 30 menit) dengan fallback cache offline. Bisa menyalakan/mematikan feed bawaan dan menambah hingga 12 URL RSS publik (`http://` atau `https://`) sendiri.

### 7. Command Palette (`Ctrl + K`), Custom Workflows (`/macro`) & Micro-Care

- **Kalkulator dan konverter instan:** evaluasi aritmetika aman berbasis `ast` (tanpa `eval()`), hitung persentase (`450000 + 11%`, `20% of 150000`), konversi 15 mata uang (USD, IDR, EUR, GBP, JPY, SGD, MYR, AUD, KRW, CNY, THB, HKD, CAD, CHF, SAR dengan cache kurs 24 jam + estimasi offline), satuan (B/KB/MB/GB/TB, Mbps/MB/s, panjang, berat, suhu °C/°F/K), dan 17 zona waktu (WIB, WITA, WIT, UTC, JST, KST, SGT, EST, PST, dll.).
- **Quick Launcher Windows:** mengindeks pintasan `.lnk` Start Menu, aplikasi bawaan Windows (Notepad, Calculator, Task Manager, Terminal, dll.), serta folder pengguna (Downloads, Documents, Desktop, Pictures, Music, Rainy Data & Log).
- **Custom Workflows (`/macro`):** buat perintah slash kustom sendiri (maks 24 macro, hingga 6 langkah berurutan per macro) lewat **Pengaturan -> AI & Macro**, lengkap dengan template siap pakai (`/coding`, `/pagi`). Tipe aksi yang didukung: `pomodoro`, `soundscape`, `open_tab`, `launch_app`, `open_url`, `ask_ai`, dan `music`.
- **Micro-Care & Auto-Diam Fullscreen:** gelembung pengingat singkat yang tidak mencuri fokus untuk waktu sholat (10 menit sebelumnya dan saat masuk waktu), baterai rendah tanpa charger, RAM tinggi berturut-turut lebih dari 60 detik, dan pengingat istirahat mata 20-20-20 (opsional 45 atau 60 menit, default mati). Rainy memeriksa Win32 `SHQueryUserNotificationState` agar otomatis diam saat kamu bermain game layar penuh, menonton video fullscreen, atau presentasi.

---

## Kustomisasi dan Pengaturan

Halaman **Pengaturan** (`Ctrl + ,`) dikelompokkan ke dalam 4 tab:

1. **Umum:** pratinjau 7 state maskot, tampil/sembunyikan maskot, Always on Top, Pin Panel, auto-start Windows, dock tepi layar, reset posisi, pemilih/perekam **Shortcut Global** (preset atau rekam kombinasi kustom `Ctrl`/`Alt`/`Win` + 1 tombol), Lirik Melayang & Micro-Care, kota cuaca/sholat, pembuat shortcut Desktop/Start Menu, dan tombol buka folder log.
2. **Tampilan:** mode tema (**Terang**, **Gelap**, atau **Sistem** mengikuti Windows), **6 warna aksen** (Biru Langit, Indigo, Zamrud, Koral, Amber, Violet), **3 ukuran panel** (`Ringkas 400×560`, `Standar 440×620`, `Lebar 500×680`), tampil/sembunyi tab (`Chat`, `Music`, `Tasks`, `News`), serta toggle widget di tab Home.
3. **Konten:** preset & ticker kustom untuk Watchlist (Saham/IDX/Crypto), toggle & tambah URL Custom RSS, durasi timer Pomodoro kustom, dan ambang batas peringatan hardware (CPU, GPU, RAM, baterai).
4. **AI & Macro:** pilihan provider AI (`Gemini`, `Ollama Lokal`, `OpenAI-Compat`), pengaturan API key & model, dasbor pemakaian token, preset persona & bahasa AI, izin per-tool AI (21 tool), dan pembuat Custom Workflows (`/macro`).

---

## Setup AI Provider (Opsional)

Tanpa konfigurasi AI apa pun, tab **Home**, **Music**, **Suara Fokus**, **Tasks** (Pomodoro, To-Do, Clipboard, Catatan), **News**, dan **Command Palette** tetap berfungsi penuh. Pengaturan AI hanya diperlukan untuk tab **Chat** dan **Rainy Vision**.

### Opsi A: Google Gemini

1. Buat atau salin API Key dari [Google AI Studio](https://aistudio.google.com/apikey).
2. Buka panel Rainy -> klik ikon **Pengaturan** -> tab **AI & Macro** -> pilih provider **Gemini** (atau tempel langsung pada kartu onboarding di tab **Chat**).
3. Tempel API Key (`AIza...`) lalu klik **Simpan**. Rainy memverifikasi key secara langsung tanpa memakai kuota token chat.

### Opsi B: Ollama Lokal atau OpenAI-Compatible

1. Buka **Pengaturan -> AI & Macro**, lalu pilih **Ollama Lokal** atau **OpenAI-Compat**.
2. Untuk **Ollama**, pastikan layanan Ollama berjalan (default `http://127.0.0.1:11434`), klik **Tes & Deteksi Model**, pilih model, lalu klik **Simpan**.
3. Untuk **OpenAI-Compat**, pilih salah satu preset cepat (**OpenAI**, **OpenRouter**, **Groq**, **DeepSeek**, **LM Studio**) atau masukkan Base URL `/v1` + Model ID, isi API Key bila diperlukan endpoint, lalu klik **Tes Koneksi** dan **Simpan**.

> [!NOTE]
> Semua API Key (Gemini maupun OpenAI-compatible) disimpan terenkripsi menggunakan **Windows DPAPI** (`CryptProtectData`, terikat ke akun Windows aktif) di `%APPDATA%\Rainy\secrets.dat`. Kunci tidak pernah ditulis ke folder instalasi aplikasi, tidak pernah dikembalikan ke API respons frontend, dan otomatis disensor (`[REDACTED_API_KEY]`) di konsol maupun `rainy.log`.

---

## Shortcut Keyboard dan Perintah Cepat

### Shortcut Keyboard

| Shortcut | Cakupan | Fungsi |
| :--- | :--- | :--- |
| `Alt + Space` | Global Windows | Buka / tutup panel Rainy dan fokus ke Chat *(bisa diganti ke `Ctrl + Shift + Space`, `Alt + Q`, atau rekam kombinasi kustom di Pengaturan)* |
| `Alt + Shift + S` | Global Windows | Buka **Rainy Vision** untuk memilih area layar lalu kirim ke Chat |
| `Ctrl + K` | Di dalam panel | Buka **Command Palette** (kalkulator, konverter, launcher aplikasi, `/command`, `/macro`) |
| `Alt + 1` s/d `Alt + 5` | Di dalam panel | Pindah cepat antar tab (`1` Home, `2` Chat, `3` Music, `4` Tasks, `5` News) |
| `Ctrl + ,` | Di dalam panel | Buka / tutup halaman Pengaturan |
| `?` | Di dalam panel | Buka panduan shortcut interaktif |
| `Ctrl + V` | Di kolom Chat | Tempel gambar tangkapan layar dari clipboard ke Rainy Vision |
| `Enter` / `Shift + Enter` | Di kolom Chat | Kirim pesan / buat baris baru |
| `Esc` | Saat jendela fokus | Tutup dialog aktif atau sembunyikan panel |

### Gestur Maskot Awan

- **Klik kiri:** buka atau tutup panel Rainy.
- **Hover kursor:** tampilkan kapsul Quick-Peek ringkas (suhu cuaca, baterai/RAM, dan waktu sholat terdekat).
- **Seret ke tepi kiri atau kanan layar:** maskot otomatis menempel (*edge-dock*) dan mengintip tipis di pinggir layar agar tidak menghalangi area kerja.
- **Klik kanan:** menu konteks native Windows (Buka/Tutup Panel, Ngumpet ke Pinggir Layar, Sembunyikan Maskot, Always on Top, Reset Posisi).

### Perintah Cepat di Command Palette (`Ctrl + K`)

Selain kalkulator, konverter, pencarian aplikasi, clipboard, dan workflow `/macro` buatan pengguna, tersedia 13 perintah cepat bawaan:

| Perintah | Aksi |
| :--- | :--- |
| `/snip` | Tangkap area layar ke Rainy Vision (`Alt + Shift + S`) |
| `/window` | Tangkap jendela aktif terakhir untuk dianalisis di Chat |
| `/paste-img` | Kirim gambar dari clipboard ke Rainy Vision |
| `/pomodoro` | Buka tab Tasks dan mulai timer fokus |
| `/hujan` | Nyalakan atau hentikan Suara Fokus hujan offline |
| `/briefing` | Buka dan perluas kartu Ringkasan Hari Ini di Home |
| `/clipboard` | Buka sub-tab Smart Clipboard History |
| `/catatan` | Buka sub-tab Catatan Kilat (Quick Scratchpad) |
| `/speedtest` | Jalankan Cloudflare Speedtest di tab Home |
| `/music` | Buka tab Pemutar Musik & Lirik |
| `/settings` | Buka halaman Pengaturan |
| `/shortcut` | Buka panduan shortcut interaktif |
| `/hide` | Tampilkan atau sembunyikan maskot awan di desktop |

---

## Privasi, Keamanan, dan Transparansi Jaringan

### Jaminan Keamanan Lokal

- **Strictly Loopback:** server backend FastAPI hanya mengikat alamat `127.0.0.1:8765` dan tidak membuka port ke jaringan LAN maupun internet.
- **Enkripsi Kredensial Native Windows:** API Key Gemini dan OpenAI-compatible dienkripsi lewat Windows DPAPI di `%APPDATA%\Rainy\secrets.dat`, terpisah dari kode program dan paket rilis.
- **Penyensoran Log Otomatis:** filter `SecretRedactingFilter` di [`backend/secrets.py`](backend/secrets.py) menyensor pola API key dan rahasia lain sebelum ditulis ke `rainy.log`.
- **Rainy Vision Hanya di RAM:** hasil *snip* layar tidak pernah ditulis ke disk dan otomatis dibersihkan dari memori setelah 5 menit atau setelah dikirim.
- **Smart Clipboard Anti-Rahasia:** otomatis melewati 12 jenis aplikasi password manager dan 8 pola token/API key/private key.
- **Kalkulator Aman Tanpa `eval()`:** evaluasi matematika hanya mengizinkan node operator/fungsi tertentu melalui Python `ast`.
- **Audit Build Otomatis:** [`scripts/build_exe.ps1`](scripts/build_exe.ps1) menghapus file sensitif dan memindai folder output sebelum build dinyatakan selesai agar tidak ada `.env` atau API key yang ikut terbundel.

### Daftar Endpoint Eksternal yang Dihubungi Rainy

Rainy tidak memiliki server analitik, pelacakan telemetri penggunaan, maupun akun cloud milik pengembang. Koneksi keluar hanya mengarah ke layanan berikut sesuai fitur yang aktif:

| Layanan / Host | Kegunaan | Kapan Dipanggil | API Key |
| :--- | :--- | :--- | :--- |
| `api.open-meteo.com`, `geocoding-api.open-meteo.com` | Cuaca lokal dan koordinat kota | Saat panel/maskot memuat cuaca (cache 15 menit / 7 hari) | Tidak perlu |
| `ipwho.is`, `ipapi.co` | Deteksi nama kota berdasarkan IP (tidak menyimpan atau mencatat IP) | Hanya saat klik tombol **Deteksi** kota | Tidak perlu |
| `api.aladhan.com` | Jadwal sholat 5 waktu Kemenag RI (`method=20`) | Sekali per hari per kota (cache SQLite) | Tidak perlu |
| `query1.finance.yahoo.com` | Harga dan sparkline watchlist saham, IDX, dan crypto | Saat membuka tab News atau meminta tool saham (cache 5 menit) | Tidak perlu |
| RSS bawaan + Custom RSS publik | Berita teknologi Indonesia dan feed RSS tambahan pengguna | Saat membuka tab News / Briefing (cache 30 menit) | Tidak perlu |
| `lrclib.net` | Lirik lagu tersinkron dan teks biasa | Saat tab Music atau Lirik Melayang aktif | Tidak perlu |
| `itunes.apple.com` | Pencarian lagu, profil artis, dan preview audio 30 detik | Hanya saat mencari lagu atau membuka info artis | Tidak perlu |
| `open.er-api.com` | Kurs mata uang untuk konverter Command Palette | Latar belakang saat memakai konversi mata uang (cache 24 jam) | Tidak perlu |
| `speed.cloudflare.com` | Pengukuran ping, jitter, download 10 MB, dan upload 2 MB | Hanya saat pengguna menekan **Tes Speed** atau `/speedtest` | Tidak perlu |
| Google Gemini API (`google-genai` SDK) | Chat AI, pemanggilan tool, dan Rainy Vision | Hanya saat mengirim pesan dengan provider Gemini aktif | Opsional (milik pengguna) |
| Ollama / Endpoint OpenAI-Compatible | Chat AI lokal atau pihak ketiga sesuai konfigurasi pengguna | Hanya saat pengguna memilih provider `ollama` atau `openai_compat` | Opsional (tergantung server) |

### Lokasi Data Pengguna di Komputer

- **Saat menjalankan `Rainy.exe` (rilis paket):** seluruh data yang dapat ditulis disimpan di `%APPDATA%\Rainy\` (`rainy.db`, `secrets.dat`, `rainy.log`).
- **Saat menjalankan dari source code:** `rainy.db` dan `rainy.log` disimpan di folder `data/` di root proyek (dapat diubah via variabel lingkungan `RAINY_DATA_DIR`), sementara `secrets.dat` tetap disimpan di `%APPDATA%\Rainy\`.

---

## Arsitektur dan Struktur Proyek

Rainy menggunakan arsitektur 3 jendela native Windows (`pywebview` + WinForms/DWM + Win32 ctypes) yang berbicara ke satu server lokal FastAPI + Uvicorn di thread daemon:

- **`MascotWindow` (130×130 px):** frameless, transparan per-piksel DWM, draggable lintas monitor (DPI-aware), *edge-dockable*, always-on-top, disembunyikan dari Taskbar/Alt+Tab via `WS_EX_TOOLWINDOW`.
- **`PanelWindow` (400×560 / 440×620 / 500×680 px):** frameless dengan efek kaca Win11 native (fallback colorkey pada Windows 10), penempatan cerdas di dekat maskot agar tidak terpotong tepi layar.
- **`OverlayWindow` (336×56 px):** kapsul melayang *click-through* (`WS_EX_TRANSPARENT | WS_EX_NOACTIVATE`) untuk Floating Mini-Lyrics dan pengingat Micro-Care.

```text
Rainy-GitHub/
├── main.py                       # Entry point desktop (single-instance mutex, 3 window, tray, hotkey, Uvicorn)
├── rainy.pyw                     # Entry point tanpa jendela konsol untuk pythonw.exe
├── Launch Rainy.vbs              # Peluncur klik-dua-kali tanpa terminal saat mode source
├── requirements.txt              # Dependensi Python backend
├── .env.example                  # Template konfigurasi opsional untuk development
├── assets/
│   ├── rainy.ico                 # Ikon aplikasi multi-resolusi (16px sampai 256px)
│   ├── rainy-logo.png            # Logo Rainy untuk README
│   └── preview/                  # Tangkapan layar pratinjau antarmuka untuk README
├── backend/
│   ├── server.py                 # API FastAPI lokal (127.0.0.1:8765) + SSE chat streaming + static frontend
│   ├── agent.py                  # Mesin AI (Gemini, Ollama, OpenAI-compat, fallback model, cooldown, token tracking)
│   ├── config.py                 # Konfigurasi path, hotkey preset/custom, tema, AI provider, dan akses secret aman
│   ├── database.py               # Skema & helper SQLite WAL (todos, chat, notes, clipboard, cache, usage)
│   ├── secrets.py                # Enkripsi Windows DPAPI (secrets.dat) & filter sensor log
│   ├── state_engine.py           # Mesin prioritas 7 state visual maskot + ambang kustom
│   ├── startup.py                # Auto-start HKCU Run & pembuat shortcut Desktop/Start Menu
│   ├── http_client.py            # Klien HTTP eksternal dengan timeout, retry selektif, dan redaksi error
│   ├── tray_icon.py              # Generator ikon awan System Tray (Pillow)
│   ├── win32_utils.py            # Utilitas Win32 DPI, monitor work area, DWM, hotkey global, menu popup
│   └── tools/                    # Modul alat lokal (hardware, network, weather, prayer, music, todos, clipboard, notes, launcher, vision, care, news, stocks)
├── frontend/
│   ├── package.json              # Vue 3.5, Vue Router 4.5, Vite 6, Tailwind CSS v4, lucide-vue-next
│   └── src/
│       ├── views/                # MascotWindowView, PanelWindowView, OverlayPillView
│       ├── components/           # AmbientCard, DailyBriefingCard, HardwareGrid, ChatView, MusicView, SoundscapePanel, TasksView, ClipboardPanel, ScratchpadPanel, NewsView, CommandPalette, SettingsView, SettingsCustomizationPanels, ShortcutGuideModal, RainyMascot
│       └── composables/          # useRainyApi, useTheme, useMusicPlayer, useSoundscape, useFocusTimer
├── scripts/
│   ├── build_exe.ps1             # Build frontend, ikon, PyInstaller --onedir --windowed, dan audit rahasia
│   └── install_shortcuts.ps1     # Pembuat shortcut Desktop/Start Menu & auto-start Windows
└── release/
    ├── Rainy-v0.1-beta-win64.zip # Paket rilis siap pakai Windows 64-bit
    └── Rainy/                    # Folder hasil build siap jalan (Rainy.exe + _internal/)
```

---

## Menjalankan dan Build dari Source Code

### Prasyarat Development

- Windows 10 (1903+) atau Windows 11 (64-bit) dengan Microsoft Edge WebView2 Runtime
- Python 3.11+ (direkomendasikan Python 3.13)
- Node.js 18+

### Setup dan Menjalankan

```powershell
# 1. Buat dan aktifkan virtual environment Python
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. (Opsional) Salin template .env jika ingin memakai fallback konfigurasi development
Copy-Item .env.example .env

# 3. Build frontend Vue 3 + Tailwind CSS v4
cd frontend
npm install
npm run build
cd ..

# 4. Jalankan Rainy
python main.py
```

Untuk menjalankan dari source tanpa jendela terminal, gunakan `Launch Rainy.vbs` atau buat pintasan Desktop dan Start Menu lewat PowerShell:

```powershell
# Buat shortcut Desktop & Start Menu saja
.\scripts\install_shortcuts.ps1

# Buat shortcut sekaligus aktifkan auto-start saat login Windows
.\scripts\install_shortcuts.ps1 -EnableAutoStart
```

### Build Paket Mandiri (`Rainy.exe`)

```powershell
.\scripts\build_exe.ps1
```

Skrip ini menjalankan 5 tahap berurutan:
1. Mem-build bundle produksi Vue 3 (`frontend/dist`).
2. Mengekspor ikon multi-resolusi `assets/rainy.ico`.
3. Memeriksa dan memasang `PyInstaller` di dalam `venv` bila belum ada.
4. Mengemas `dist\Rainy\Rainy.exe` dalam mode `--onedir --windowed` (boot cepat, tanpa jendela konsol).
5. Menghapus file sensitif dan menjalankan audit teks untuk memastikan tidak ada `.env` maupun string kunci `AIzaSy` yang bocor ke folder output.

Jika frontend belum berubah dan hanya ingin mengemas ulang Python, jalankan `.\scripts\build_exe.ps1 -SkipFrontendBuild`.

Untuk membuat file installer tunggal **`Rainy-Setup-v0.1-beta.exe`** (membutuhkan [Inno Setup 6](https://jrsoftware.org/isinfo.php)):

```powershell
.\scripts\build_installer.ps1
```

---

## Pertanyaan yang Sering Diajukan

### Apakah `Rainy.exe` aman meskipun Windows SmartScreen memberi peringatan?

Ya. Peringatan muncul karena `v0.1-beta` belum ditandatangani dengan sertifikat *code-signing* komersial dan dikemas memakai PyInstaller. Kamu dapat mencocokkan hash SHA-256 yang tercantum di atas, meninjau seluruh kode sumber di repositori ini, atau mem-build `Rainy.exe` sendiri dari source code.

### Apakah Rainy tetap bisa dipakai tanpa API Key atau saat offline?

Bisa. Tanpa API Key, seluruh fitur di tab Home, Music, Suara Fokus, Tasks (Pomodoro, To-Do, Clipboard, Catatan), News, dan Command Palette tetap berjalan. Jika ingin memakai AI secara offline sepenuhnya, kamu bisa menghubungkan **Ollama Lokal** di **Pengaturan -> AI & Macro**. Saat komputer benar-benar offline, Suara Fokus, Pomodoro, daftar tugas, catatan, clipboard, pemutar musik lokal, kalkulator, dan konverter satuan/zona waktu tetap berjalan normal, sedangkan cuaca/sholat/berita/saham menampilkan data cache terakhir bila tersedia.

### Bagaimana jika `Alt + Space` bentrok dengan PowerToys Run atau aplikasi lain?

Buka **Pengaturan -> Umum -> Jendela & Maskot -> Shortcut Global**, lalu pilih preset `Ctrl + Shift + Space` atau `Alt + Q`, atau klik **Rekam Custom** untuk memakai kombinasi tombol sendiri (misalnya `Ctrl + Alt + R`). Perubahan berlaku langsung tanpa perlu restart.

### Kenapa suhu CPU atau metrik GPU AMD/Intel tampil `N/A`?

Pada Windows, pembacaan suhu CPU melalui WMI (`MSAcpi_ThermalZoneTemperature`) sering dibatasi oleh driver atau izin OS, dan metrik lengkap utilisasi/VRAM/suhu saat ini membaca keluaran `nvidia-smi` untuk GPU NVIDIA. Pada perangkat dengan GPU AMD, Intel, atau GPU terintegrasi, Rainy tetap mendeteksi dan menampilkan nama adapter GPU secara aman tanpa membebani CPU.

### Bagaimana cara menghapus (uninstall) Rainy secara bersih?

- **Jika dipasang lewat Installer (`Rainy-Setup-v0.1-beta.exe`):** buka **Windows Settings -> Apps -> Installed apps -> Rainy -> Uninstall**. Uninstaller akan menutup Rainy dan membersihkan folder aplikasi, pintasan, serta entri auto-start otomatis.
- **Jika memakai paket Portable (`.zip`):**
  1. Matikan **Mulai saat Windows Login** di Pengaturan (atau jalankan `.\scripts\install_shortcuts.ps1 -DisableAutoStart`).
  2. Keluar dari Rainy melalui ikon System Tray -> **Keluar**.
  3. Hapus folder ekstraksi `Rainy` beserta pintasan Desktop/Start Menu jika ada.
- *(Opsional)* Hapus folder data lokal `%APPDATA%\Rainy\` bila ingin menghapus seluruh riwayat database, log, dan `secrets.dat`.

---

## Melaporkan Bug dan Request Update Fitur

Semua laporan kendala maupun usulan fitur baru dikelola langsung melalui halaman **GitHub Issues**:
**[https://github.com/razannaufal/rainy/issues](https://github.com/razannaufal/rainy/issues)**

### 1. Cara Melaporkan Bug

1. Buka **[Buat Issue Baru di GitHub](https://github.com/razannaufal/rainy/issues/new)** dan beri judul yang spesifik, misalnya `[Bug] Lirik melayang tidak muncul saat memutar Spotify`.
2. Buka **Pengaturan -> Umum -> Lokasi & Umum -> Buka Folder Log** (atau buka `%APPDATA%\Rainy\`), lalu ambil file `rainy.log` *(API Key dan rahasia sudah disensor otomatis sebelum dicatat)*.
3. Tuliskan informasi berikut di dalam deskripsi issue:
   - **Versi Windows & spesifikasi singkat** (Windows 10/11, laptop/desktop, GPU NVIDIA/AMD/Intel).
   - **Langkah untuk mengulang bug** secara berurutan.
   - **Perilaku yang diharapkan vs yang terjadi**.
   - **Lampirkan `rainy.log`** (atau cuplikan error relevan) dan **screenshot** jika ada.

### 2. Cara Request / Usul Update Fitur

1. Cek terlebih dahulu daftar issue yang sudah ada di **[GitHub Issues](https://github.com/razannaufal/rainy/issues)** agar tidak duplikat.
2. Buka **[Buat Issue Baru di GitHub](https://github.com/razannaufal/rainy/issues/new)** dengan awalan judul `[Feature] ...`, misalnya `[Feature] Tambah integrasi kalender lokal di Home`.
3. Sertakan penjelasan singkat berisi:
   - **Fitur atau pembaruan yang diusulkan**.
   - **Alasan / skenario pemakaian** (masalah apa yang ingin dibantu oleh fitur tersebut).
   - **Contoh perilaku atau tampilan** yang diharapkan (opsional).

Panduan ringkas penguji beta juga tersedia di [`README_BETA.md`](README_BETA.md).
