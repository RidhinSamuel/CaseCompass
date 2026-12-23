import asyncio, time
from app.services import pdf_isolation as pi
from app.core.config import settings

async def main():
    st = pi._state()
    loop = asyncio.get_running_loop()
    def mk(user, ip): return pi._Waiter(user, ip, loop.create_future())
    cap = settings.pdf_extract_max_waiting
    print("cap", cap)
    # queue full of 32 fresh flooders (usage 0)
    for i in range(cap):
        w = mk(f"f{i}", f"10.0.0.{i}"); st.waiters.append(w)
    # honest user has used 3 s of reader time in the last minute
    pi._charge("honest", 3.0, "192.0.2.1")
    honest = mk("honest", "192.0.2.1")
    try:
        pi._make_room(st, honest); print("honest newcomer (usage 3s) vs full queue of fresh flooders: admitted?!")
    except pi.PdfReaderBusyError as e: print("honest newcomer with usage 3 s -> refused", e.status_code)
    # honest waiter is already queued (usage 0 at that time), then gets charged? simulate queued honest with usage 3
    st.waiters.pop(); st.waiters.append(honest)  # replace last flooder by honest (usage 3)
    fresh = mk("newflood", "10.9.9.9")
    pi._make_room(st, fresh)
    print("fresh flooder newcomer: honest still queued?", honest in st.waiters, "| queue len", len(st.waiters))
    # attacker with high usage cannot evict anybody
    pi._charge("heavy", 20.0, "10.8.8.8")
    st.waiters.append(fresh)  # full again
    heavy = mk("heavy", "10.8.8.8")
    try:
        pi._make_room(st, heavy); print("heavy newcomer admitted?!")
    except pi.PdfReaderBusyError as e: print("heavy newcomer -> refused", e.status_code)
    # evicted future gets None -> acquire raises 503 (check by running _acquire_slot paths is covered by tests)
asyncio.run(main())
