import sys

USAGE = "usage: salesflowd run | open | stop | uninstall-service | selftest"


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "open"
    if cmd == "run":
        from .app import main as run
        return run()
    if cmd == "selftest":  # proves the frozen build contains every runtime dependency
        import aiohttp, segno, sqlite3, telethon  # noqa: F401
        from . import app, tgclient, web  # noqa: F401
        print("selftest ok: telethon", telethon.__version__, "aiohttp", aiohttp.__version__)
        return 0
    from . import service
    if cmd == "open":
        service.open_ui()
    elif cmd == "stop":
        service.stop_service()
    elif cmd == "uninstall-service":
        service.uninstall_keep_settings()
    else:
        print(USAGE)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
