# Unduhin
## Cara jalankan (GitHub Codespaces)
1. Upload semua isi folder ini ke repo, termasuk folder `.devcontainer`.
2. Di repo: Code > Codespaces > Create codespace on main.
3. Tunggu instalasi selesai, server jalan otomatis (kalau tidak: `python app.py`).
4. Buka tab Ports > port 8000 > buka di browser. Di iPhone, buka URL yang sama di Safari dan login GitHub.
Biarkan port tetap Private.

## Di komputer sendiri
Pasang Python, ffmpeg, Node.js, lalu `pip install -r requirements.txt && python app.py`, buka http://localhost:8000

## Catatan
- GitHub Pages tidak bisa menjalankan app ini (butuh server).
- YouTube sering memblokir IP server cloud. Kalau muncul "confirm you're not a bot", jalankan di komputer sendiri.
- Jika situs berubah: `pip install -U "yt-dlp[default]"`
- Unduh hanya konten milikmu, berlisensi bebas, atau yang diizinkan pemiliknya.
