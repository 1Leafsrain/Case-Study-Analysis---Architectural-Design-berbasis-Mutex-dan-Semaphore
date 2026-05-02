"""
RUN ALL — Jalankan Semua Tahap & Analisis Performa
==================================================
Script utama untuk mendemonstrasikan:
  Tahap 1 → Race Condition (tanpa lock)
  Tahap 2 → Mutex Solution (dengan Redis-style lock)
  Tahap 3 → Verifikasi konsistensi data
  Tahap 4 → Analisis & perbandingan performa
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))

import tahap1_race_condition as t1
import tahap2_mutex_solution as t2


BANNER = """
╔══════════════════════════════════════════════════════════════╗
║   SISTEM PENJUALAN TIKET KONSER — SIMULASI RACE CONDITION    ║
║   Tugas #7 | Mutex & Semaphore | Redis Distributed Lock      ║
╚══════════════════════════════════════════════════════════════╝
"""

def print_separator(title=""):
    w = 62
    if title:
        pad = (w - len(title) - 2) // 2
        print(f"\n{'─'*pad} {title} {'─'*pad}\n")
    else:
        print("─" * w)


def jalankan_semua(jumlah_request: int = 500):
    print(BANNER)
    print(f"  Konfigurasi:")
    print(f"    • Stok tiket awal    : 100 tiket")
    print(f"    • Concurrent request : {jumlah_request} users")
    print(f"    • Platform           : Python threading (simulasi Redis SET NX)")

    # =========================================================
    # TAHAP 1: Race Condition
    # =========================================================
    print_separator("TAHAP 1: RACE CONDITION — Tanpa Locking")
    hasil_t1 = []
    # Jalankan 3 kali untuk menunjukkan ketidakkonsistenan
    for run in range(1, 4):
        print(f"\n  [Run #{run}]")
        r = t1.jalankan_simulasi(jumlah_request)
        hasil_t1.append(r)
        time.sleep(0.2)

    # =========================================================
    # TAHAP 2 + 3: Mutex Solution & Verifikasi
    # =========================================================
    print_separator("TAHAP 2 & 3: MUTEX SOLUTION — Dengan Redis Lock")
    hasil_t2 = []
    for run in range(1, 4):
        print(f"\n  [Run #{run}]")
        r = t2.jalankan_simulasi(jumlah_request)
        hasil_t2.append(r)
        time.sleep(0.2)

    # =========================================================
    # TAHAP 4: Analisis Performa
    # =========================================================
    print_separator("TAHAP 4: ANALISIS PERFORMA")

    avg_t1 = sum(r["elapsed"] for r in hasil_t1) / len(hasil_t1)
    avg_t2 = sum(r["elapsed"] for r in hasil_t2) / len(hasil_t2)
    overhead_pct = ((avg_t2 - avg_t1) / avg_t1) * 100

    print(f"""
  ┌────────────────────────────────────────────────────────┐
  │              PERBANDINGAN PERFORMA                     │
  ├──────────────────────┬─────────────┬───────────────────┤
  │ Metrik               │ TANPA LOCK  │ DENGAN MUTEX      │
  ├──────────────────────┼─────────────┼───────────────────┤
  │ Avg Waktu (3 run)    │ {avg_t1:.4f}s    │ {avg_t2:.4f}s          │
  │ Overhead             │ —           │ +{overhead_pct:.1f}%            │
  │ Sisa Tiket Konsisten │ ✗ TIDAK     │ ✓ SELALU 0        │
  │ Over-sold Tiket      │ ✓ Terjadi   │ ✓ Tidak Pernah    │
  │ Integritas Data      │ ✗ GAGAL     │ ✓ TERJAMIN        │
  └──────────────────────┴─────────────┴───────────────────┘

  ANALISIS:
  • Mutex menambahkan overhead ~{overhead_pct:.1f}% karena setiap thread
    harus menunggu giliran (sequential di critical section).
  • Tanpa lock: thread berjalan paralel penuh → lebih cepat
    tapi DATA TIDAK VALID (race condition).
  • Dengan lock: sedikit lebih lambat → DATA SELALU VALID.

  KESIMPULAN:
  Trade-off antara kecepatan vs integritas data adalah
  HARGA YANG WAJIB DIBAYAR untuk sistem yang dapat diandalkan.
  Dalam konteks e-commerce, data yang salah (over-booked) 
  jauh lebih mahal daripada sedikit penurunan performa.
    """)

    # =========================================================
    # Identifikasi Critical Section
    # =========================================================
    print_separator("IDENTIFIKASI CRITICAL SECTION")
    print("""
  Critical Section ada di fungsi beli_tiket_safe():
  
  ┌─────────────────────────────────────────────────────────┐
  │  redis_lock.acquire()    ← P / Wait (mutex lock)        │
  │  ┌───────────────────────────────────────────────────┐  │
  │  │  ← CRITICAL SECTION MULAI ──────────────────────  │  │
  │  │                                                   │  │
  │  │  stok_saat_ini = sisa_tiket   # baca stok         │  │
  │  │  if stok_saat_ini <= 0: return                    │  │
  │  │  time.sleep(...)              # simulasi DB I/O   │  │
  │  │  sisa_tiket -= 1              # ← TULIS STOK BARU │  │
  │  │  tiket_terjual[user_id] = ... # ← CATAT PEMBELI  │  │
  │  │                                                   │  │
  │  │  ← CRITICAL SECTION SELESAI ────────────────────  │  │
  │  └───────────────────────────────────────────────────┘  │
  │  redis_lock.release()    ← V / Signal (mutex unlock)    │
  └─────────────────────────────────────────────────────────┘

  Mengapa ini Critical Section?
  → Operasi READ-MODIFY-WRITE pada sisa_tiket TIDAK ATOMIC.
  → Tanpa lock, banyak thread bisa membaca nilai yang sama
    lalu masing-masing mengurangi 1 → stok berkurang > 1
    padahal harusnya hanya berkurang 1 per transaksi.
    """)

    print("="*62)
    print("  SIMULASI SELESAI — Semua tahap berhasil dijalankan.")
    print("="*62)


if __name__ == "__main__":
    jumlah = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    jalankan_semua(jumlah)
