"""
TAHAP 2 & 3: Implementasi Mutex (Redis Distributed Lock Simulation)
===================================================================
Menggunakan threading.Lock yang merepresentasikan perilaku Redis SET NX.
Setiap proses harus ACQUIRE lock (operasi P/Wait) sebelum masuk
Critical Section, dan RELEASE lock (operasi V/Signal) setelahnya.

Dalam implementasi Redis nyata, perintah yang digunakan adalah:
    SET lock_key "owner_id" NX EX 30   ← Acquire (atomic)
    DEL lock_key                         ← Release

Untuk Redlock (multi-node), library `redlock-py` digunakan.
"""

import threading
import time
import random
import logging
import uuid

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(threadName)-12s] %(message)s",
    datefmt="%H:%M:%S.%f"
)
logger = logging.getLogger(__name__)

# ============================================================
# Simulasi Redis Distributed Lock (Mutex)
# ============================================================
class RedisDistributedLockSimulator:
    """
    Mensimulasikan perilaku Redis SET NX (SET if Not eXists).
    
    Dalam Redis nyata:
        ACQUIRE: SET tiket_lock <uuid> NX EX 30
        RELEASE: DEL tiket_lock (hanya jika owner cocok)
    
    Di sini kita gunakan threading.Lock sebagai analog lokal
    yang memiliki semantik identik (atomic acquire + release).
    """

    def __init__(self, lock_name: str, timeout: float = 5.0):
        self.lock_name  = lock_name
        self.timeout    = timeout
        self._lock      = threading.Lock()   # ← analog Redis mutex
        self._owner     = None
        self._acquire_count = 0
        self._wait_count    = 0

    def acquire(self) -> bool:
        """
        Operasi P / Wait — thread meminta akses ke Critical Section.
        Memblokir sampai lock tersedia (atau timeout).
        """
        self._wait_count += 1
        acquired = self._lock.acquire(timeout=self.timeout)
        if acquired:
            self._owner = threading.current_thread().name
            self._acquire_count += 1
        return acquired

    def release(self):
        """
        Operasi V / Signal — thread melepas lock setelah selesai.
        Lock kembali tersedia untuk thread berikutnya.
        """
        if self._lock.locked():
            self._owner = None
            self._lock.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *_):
        self.release()

    @property
    def stats(self):
        return {
            "total_acquire" : self._acquire_count,
            "total_wait"    : self._wait_count,
        }


# ============================================================
# SHARED STATE (Dilindungi Mutex)
# ============================================================
TOTAL_TIKET     = 100
sisa_tiket      = TOTAL_TIKET
tiket_terjual   = {}      # user_id → nomor_tiket (unik)
order_log       = []

# Inisialisasi Distributed Lock
redis_lock = RedisDistributedLockSimulator("tiket_konser_lock")


def beli_tiket_safe(user_id: str):
    """
    SAFE: Menggunakan Mutex sebelum masuk Critical Section.
    
    Alur:
        1. ACQUIRE lock  (P / Wait)        ← Blokir jika ada yang pakai
        2. [CRITICAL SECTION] baca & tulis sisa_tiket
        3. RELEASE lock  (V / Signal)      ← Buka untuk thread berikutnya
    """
    global sisa_tiket, tiket_terjual

    # ─── P / Wait: Meminta Lock ───────────────────────────────
    if not redis_lock.acquire():
        logger.warning(f"{user_id} → timeout menunggu lock")
        return
    # ─── CRITICAL SECTION DIMULAI ────────────────────────────
    try:
        stok_saat_ini = sisa_tiket   # Baca stok (aman, hanya 1 thread)

        if stok_saat_ini <= 0:
            return

        # Simulasi DB write latency
        time.sleep(random.uniform(0.00005, 0.0005))

        # Kurangi stok (aman, atomic dalam lock)
        sisa_tiket -= 1
        nomor_tiket = TOTAL_TIKET - sisa_tiket   # nomor tiket unik
        tiket_terjual[user_id] = nomor_tiket
        order_log.append((user_id, nomor_tiket))

    finally:
        # ─── V / Signal: Lepas Lock ───────────────────────────
        redis_lock.release()
    # ─── CRITICAL SECTION SELESAI ────────────────────────────


def jalankan_simulasi(jumlah_request: int = 500) -> dict:
    global sisa_tiket, tiket_terjual, order_log
    sisa_tiket    = TOTAL_TIKET
    tiket_terjual = {}
    order_log     = []

    print("\n" + "="*60)
    print(f"  TAHAP 2 — MUTEX SOLUTION (Redis Distributed Lock)")
    print(f"  Stok Tiket   : {TOTAL_TIKET}")
    print(f"  Jumlah Request: {jumlah_request} concurrent users")
    print("="*60)

    threads = []
    start   = time.perf_counter()

    for i in range(jumlah_request):
        user = f"USER-{i+1:04d}"
        t    = threading.Thread(target=beli_tiket_safe, args=(user,), name=f"T{i+1:03d}")
        threads.append(t)

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    elapsed = time.perf_counter() - start

    # ─── TAHAP 3: Verifikasi Konsistensi Data ─────────────────
    nomor_tiket_list   = list(tiket_terjual.values())
    ada_duplikat_nomor = len(nomor_tiket_list) != len(set(nomor_tiket_list))
    ada_duplikat_user  = len(tiket_terjual.keys()) != len(set(tiket_terjual.keys()))
    over_sold          = max(0, len(tiket_terjual) - TOTAL_TIKET)
    is_konsisten       = (
        sisa_tiket == 0
        and len(tiket_terjual) == TOTAL_TIKET
        and not ada_duplikat_nomor
        and not ada_duplikat_user
        and over_sold == 0
    )

    print(f"\n  ┌─────────────────────────────────────────┐")
    print(f"  │  HASIL AKHIR TAHAP 2 (Mutex Solution)   │")
    print(f"  ├─────────────────────────────────────────┤")
    print(f"  │  Waktu eksekusi  : {elapsed:.4f} detik           │")
    print(f"  │  Stok awal       : {TOTAL_TIKET}                    │")
    print(f"  │  Sisa tiket      : {sisa_tiket:<5}  {'✓' if sisa_tiket == 0 else '✗'}               │")
    print(f"  │  Tiket terjual   : {len(tiket_terjual):<5}  {'✓' if len(tiket_terjual) == TOTAL_TIKET else '✗'}               │")
    print(f"  │  Over-sold       : {over_sold:<5}  {'✓ tidak ada' if over_sold == 0 else '✗ TERJUAL LEBIH'}       │")
    print(f"  │  Duplikat nomor  : {'Ada ✗' if ada_duplikat_nomor else 'Tidak ✓'}                  │")
    print(f"  │  Duplikat user   : {'Ada ✗' if ada_duplikat_user  else 'Tidak ✓'}                  │")
    print(f"  │  Lock acquire    : {redis_lock.stats['total_acquire']:<5}                   │")
    print(f"  └─────────────────────────────────────────┘")

    status = "KONSISTEN ✓ (Race Condition BERHASIL DICEGAH!)" if is_konsisten else "MASIH ADA MASALAH ✗"
    print(f"\n  STATUS INTEGRITAS DATA: {status}")

    print(f"\n  [SAMPLE 10 TIKET PERTAMA TERJUAL]")
    for user, nomor in sorted(tiket_terjual.items(), key=lambda x: x[1])[:10]:
        print(f"    Tiket #{nomor:03d} → {user}")

    print()
    return {
        "elapsed"    : elapsed,
        "sisa_tiket" : sisa_tiket,
        "terjual"    : len(tiket_terjual),
        "over_sold"  : over_sold,
        "konsisten"  : is_konsisten,
    }


if __name__ == "__main__":
    jalankan_simulasi(500)
