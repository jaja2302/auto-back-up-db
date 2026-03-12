# auto-back-up-db

Script otomatis untuk backup harian database **MySQL** dan **PostgreSQL**. Backup per database, dikompresi (gzip), lalu di-upload ke **Google Drive** via rclone.

## Fitur

- **Auto-detect** — Mendeteksi dan mem-backup semua database MySQL & PostgreSQL (kecuali system DB)
- **Per-database** — Satu file backup per database, terorganisir per folder
- **Kompresi gzip** — Menghemat ruang penyimpanan
- **Upload ke Google Drive** — Menggunakan rclone (remote `gdrive`)
- **Retensi** — Hapus backup lokal yang lebih tua dari `RETENTION_DAYS`
- **Log** — Semua aktivitas tercatat di file log

## Persyaratan

- **Python 3** + `python-dotenv`
- **MySQL** — client `mysql` & `mysqldump` terpasang
- **PostgreSQL** — client `psql` & `pg_dump` terpasang
- **rclone** — sudah dikonfigurasi dengan remote Google Drive bernama `gdrive` (atau sesuaikan di `.env`)

### Install dependensi Python

```bash
pip install python-dotenv
# atau jika pakai --break-system-packages:
pip install python-dotenv --break-system-packages
```

### Setup rclone (Google Drive)

1. Install rclone: <https://rclone.org/install/>
2. Buat remote Google Drive:
   ```bash
   rclone config
   ```
   Pilih `n` (new remote), nama misalnya `gdrive`, pilih tipe `drive`, ikuti langkah auth.

## Instalasi

1. Clone atau copy folder proyek:
   ```bash
   cd /path/ke/auto-back-up-db
   ```

2. Salin file env contoh dan isi dengan nilai kamu:
   ```bash
   cp .env.example .env
   nano .env   # atau editor lain
   ```

3. Pastikan direktori backup dan log bisa ditulis:
   ```bash
   mkdir -p /root/backups
   ```

## Konfigurasi (.env)

| Variabel | Deskripsi | Default |
|----------|-----------|---------|
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` | Koneksi MySQL | localhost, 3306, root |
| `PG_HOST`, `PG_PORT`, `PG_USER`, `PG_PASSWORD` | Koneksi PostgreSQL | 127.0.0.1, 5432, postgres |
| `BACKUP_DIR` | Folder simpan backup lokal | `/root/backups` |
| `RETENTION_DAYS` | Backup lokal lebih lama dari N hari akan dihapus | `7` |
| `LOG_FILE` | Path file log | `/root/backups/backup.log` |
| `GDRIVE_REMOTE` | Nama remote rclone (Google Drive) | `gdrive` |
| `GDRIVE_FOLDER` | Folder di Drive untuk backup | `db-backups` |

- Jika `MYSQL_PASSWORD` kosong → MySQL di-skip.
- Jika `PG_PASSWORD` kosong → PostgreSQL di-skip.

## Cara menjalankan

Jalankan manual:

```bash
python3 backup_daily.py
```

Atau dengan path penuh:

```bash
/usr/bin/python3 /path/ke/auto-back-up-db/backup_daily.py
```

## Menjadwalkan (cron)

Contoh backup harian jam 02:00:

```bash
crontab -e
```

Tambahkan baris:

```
0 2 * * * /usr/bin/python3 /path/ke/auto-back-up-db/backup_daily.py >> /root/backups/cron.log 2>&1
```

Sesuaikan `/path/ke/auto-back-up-db` dengan lokasi script kamu.

## Struktur backup

**Lokal (`BACKUP_DIR`):**

```
/root/backups/
├── mysql/
│   ├── nama_db_1/
│   │   ├── nama_db_1_20250312_020000.sql.gz
│   │   └── ...
│   └── nama_db_2/
│       └── ...
├── postgres/
│   └── nama_db/
│       └── ...
└── backup.log
```

**Google Drive (`GDRIVE_FOLDER`):**

```
db-backups/
├── mysql/
│   ├── nama_db_1/
│   └── nama_db_2/
└── postgres/
    └── nama_db/
```

## Lisensi

Gunakan bebas untuk keperluan pribadi atau proyek.
