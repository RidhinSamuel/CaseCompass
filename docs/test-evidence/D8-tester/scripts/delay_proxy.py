"""TCP proxy that adds latency to every chunk it forwards (both directions).
Usage: python delay_proxy.py LISTEN_PORT TARGET_PORT DELAY_MS [JITTER_MS]  (stop it by its pid)"""
import asyncio, random, sys

lp, tp, delay = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]) / 1000
jit = float(sys.argv[4]) / 1000 if len(sys.argv) > 4 else 0.0


async def pipe(r, w):
    try:
        while data := await r.read(65536):
            await asyncio.sleep(max(0.0, delay + random.uniform(-jit, jit)))
            w.write(data); await w.drain()
    except Exception:
        pass
    finally:
        w.close()


async def handle(cr, cw):
    sr, sw = await asyncio.open_connection("127.0.0.1", tp)
    await asyncio.gather(pipe(cr, sw), pipe(sr, cw))


async def main():
    srv = await asyncio.start_server(handle, "127.0.0.1", lp)
    async with srv:
        await srv.serve_forever()

asyncio.run(main())
