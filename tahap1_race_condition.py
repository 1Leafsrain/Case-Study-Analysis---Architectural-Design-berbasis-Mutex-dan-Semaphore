"""
TAHAP 1: Simulasi Race Condition pada Sistem Penjualan Tiket Konser
=================================================================
Tanpa mekanisme locking, banyak thread yang membaca dan menulis
sisa_tiket secara bersamaan → Race Condition → Data Inkonsisten
"""

import threading
import time
import random
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(threadName)-12s] %(message)s",
    datefmt="%H:%M:%S.%f"
)
logger = logging.getLogger(__name__)

# ============================================================
# SHARED STATE (Tanpa perlindungan apapun)
# ============================================================
TOTAL_TIKET    = 100    # stok awal tiket
sisa_tiket     = TOTAL_TIKET
tiket_terjual  = []     # siapa saja yang berhasil beli
race_log       = []     # catat anomali

def beli_tiket_unsafe(user_id: str):
    """
    UNSAFE: Tidak ada lock — ini adalah kode yang SALAH (sengaja).
    Critical Section TIDAK dilindungi.
    """
    global sisa_tiket

    # ① Baca stok  (bisa dibaca oleh banyak thread bersamaan)
    stok_saat_ini = sisa_tiket

    if stok_saat_ini <= 0:
        logger.debug(f"{user_id} → GAGAL (stok habis saat dibaca)")
        return

    # ② Simulasi network/DB latency (jeda kecil → window race condition membesar)
    time.sleep(random.uniform(0.0001, 0.002))

    # ③ Tulis stok baru  (CRITICAL SECTION — tidak aman!)
    sisa_tiket = stok_saat_ini - 1

    # ④ Catat pembeli
    tiket_terjual.append(user_id)

    # ⑤ Deteksi anomali real-time
    if sisa_tiket < 0:
        msg = f"[ANOMALI] sisa_tiket = {sisa_tiket} setelah {user_id} membeli!"
        race_log.append(msg)
        logger.warning(msg)


def jalankan_simulasi(jumlah_request: int = 500) -> dict:
    global sisa_tiket, tiket_terjual, race_log
    sisa_tiket    = TOTAL_TIKET
    tiket_terjual = []
    race_log      = []

    print("\n" + "="*60)
    print(f"  TAHAP 1 — RACE CONDITION (tanpa locking)")
    print(f"  Stok Tiket   : {TOTAL_TIKET}")
    print(f"  Jumlah Request: {jumlah_request} concurrent users")
    print("="*60)

    threads = []
    start   = time.perf_counter()

    for i in range(jumlah_request):
        user = f"USER-{i+1:04d}"
        t    = threading.Thread(target=beli_tiket_unsafe, args=(user,), name=f"T{i+1:03d}")
        threads.append(t)

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    elapsed = time.perf_counter() - start

    # Analisis hasil
    tiket_duplikat = len(tiket_terjual) - len(set(tiket_terjual))
    over_sold      = max(0, len(tiket_terjual) - TOTAL_TIKET)

    print(f"\n  ┌─────────────────────────────────────────┐")
    print(f"  │  HASIL AKHIR TAHAP 1 (Race Condition)   │")
    print(f"  ├─────────────────────────────────────────┤")
    print(f"  │  Waktu eksekusi  : {elapsed:.4f} detik           │")
    print(f"  │  Stok awal       : {TOTAL_TIKET}                    │")
    print(f"  │  Sisa tiket      : {sisa_tiket:<5}  {'✓' if sisa_tiket == 0 else '✗ ANOMALI!'}            │")
    print(f"  │  Tiket terjual   : {len(tiket_terjual):<5}  {'✓' if len(tiket_terjual) == TOTAL_TIKET else '✗ ANOMALI!'}            │")
    print(f"  │  Over-sold       : {over_sold:<5}  {'✓ tidak ada' if over_sold == 0 else '✗ TERJUAL LEBIH!'}       │")
    print(f"  │  Duplikat user   : {tiket_duplikat}                    │")
    print(f"  │  Anomali tercatat: {len(race_log)}                    │")
    print(f"  └─────────────────────────────────────────┘")

    if race_log:
        print("\n  [LOG ANOMALI]")
        for log in race_log[:10]:
            print(f"    {log}")

    is_ok = (sisa_tiket == 0 and len(tiket_terjual) == TOTAL_TIKET and over_sold == 0)
    status = "KONSISTEN ✓" if is_ok else "INKONSISTEN ✗ (Race Condition Terdeteksi!)"
    print(f"\n  STATUS INTEGRITAS DATA: {status}\n")

    return {
        "elapsed"      : elapsed,
        "sisa_tiket"   : sisa_tiket,
        "terjual"      : len(tiket_terjual),
        "over_sold"    : over_sold,
        "anomali"      : len(race_log),
        "konsisten"    : is_ok,
    }


if __name__ == "__main__":
    # Jalankan dengan 500 concurrent request
    jalankan_simulasi(500)
