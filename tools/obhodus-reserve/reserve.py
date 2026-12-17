#!/usr/bin/python3
"""Obhodus 338. Independent, reversible guest rooms for an existing Manager."""
import contextlib
import fcntl
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import pwd
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

HOME = Path('/opt/obhodus-reserve338')
UNITS = Path('/etc/systemd/system')
MTS = Path('/etc/ghostlane-rtc/mts.yaml')
STATE = Path('/var/lib/obhodus-manager')
RING = STATE / 'keys.txt'
MAIN = 'ghostlane-mts.service'
BINARY = HOME / 'olcrtc'
ME = HOME / 'reserve.py'
PORTS = {'ktalk': 19465, 'dion': 19466}
TITLES = {'ktalk': 'Контур.Толк', 'dion': 'DION'}
PATTERNS = {
    'ktalk': r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ktalk\.ru/[A-Za-z0-9_-]{3,64}',
    'dion': r'https://dion\.vc/event/[A-Za-z0-9_-]{1,256}',
}
# Published by the upstream project for v0.17.0, Go 1.26.5, CGO disabled.
HASHES = {
    'amd64': '1b2010ba55de5c6b8a858e0d19cc3ba47f24c6e15f86a58a49a810b832a97cbe',
    'arm64': '26733591b7712834c7725a3b61b970baf0a157dac67ba396394b88b67a64604c',
}
ARTIFACT = 'https://nightly.link/semenovidentify-dev/vpn-flow-/actions/runs/50085448993/reserve-olcrtc-017.zip'
OWNER = '# Obhodus reserve 338 managed unit'
RUN = '/usr/bin/python3'

class Stop(Exception):
    pass

def require(test, message):
    if not test:
        raise Stop(message)

def cpu():
    value = {'x86_64': 'amd64', 'aarch64': 'arm64'}.get(platform.machine())
    require(value, 'Поддерживаются только Linux x86_64 и ARM64.')
    return value

def clean_room(raw):
    url = raw.strip().removesuffix('/')
    for p, pat in PATTERNS.items():
        if re.fullmatch(pat, url):
            return p, url
    raise Stop('Нужна полная HTTPS-ссылка на комнату Контур.Толк или DION без параметров.')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def verified(raw):
    require(digest(raw) == HASHES[cpu()], 'Хеш ядра не совпал с релизом olcRTC 0.17.0.')
    return raw

def binary():
    for path in [BINARY, Path('/opt/ghostlane-rtc/olcrtc')]:
        if path.is_file() and not path.is_symlink():
            raw = path.read_bytes()
            if digest(raw) == HASHES[cpu()]:
                return raw
    print('Загружаю отдельное ядро olcRTC 0.17.0 с проверкой SHA-256…', flush=True)
    with urllib.request.urlopen(ARTIFACT, timeout=100) as response:
        require(response.geturl().startswith('https://'), 'Небезопасный адрес загрузки.')
        raw = response.read(100 * 1024**2 + 1)
    require(len(raw) <= 100 * 1024**2, 'Слишком большой архив.')
    require(digest(raw) == '22da2251bd080aff93c44b90bbc0db4b17ead99802a6f4fa5a03308edf390a78',
            'SHA-256 архива не совпал с GitHub Actions.')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo('olcrtc-' + cpu())
        require(info.file_size < 100 * 1024**2, 'Слишком большой файл.')
        with archive.open(info) as handle:
            return verified(handle.read(100 * 1024**2))

def private(path):
    item = path.lstat()
    require(stat.S_ISREG(item.st_mode) and item.st_uid == 0 and item.st_mode & 0o022 == 0,
            'Проверьте владельца и права ' + str(path))
    return path.read_bytes()

def parse_ring(raw):
    lines = raw.decode().splitlines()
    require(len(lines) >= 3 and lines[0] == '# obhodus-manager/v2' and lines[1].startswith('# '),
            'Ожидается кольцо ключей Обходус Manager v2.')
    keys = lines[2:]
    require(1 <= len(keys) <= 100 and all(re.fullmatch('[a-f0-9]{64}', k) for k in keys)
            and len(set(keys)) == len(keys), 'Проверьте активные ключи в панели.')
    users = json.loads(lines[1][2:])['users']
    require(keys == [u['key'] for u in users if u['active'] is True],
            'Ключи не совпадают со списком пользователей.')
    return keys

def primary():
    try:
        import yaml
    except ImportError:
        raise Stop('Нужен пакет python3-yaml. Установите его через apt и повторите команду.')
    data = yaml.safe_load(private(MTS))
    require(data.get('mode') == 'srv' and data['auth']['provider'] == 'mtslink'
            and data['crypto'] == {'keys_file': str(RING)} and not data.get('profiles'),
            'Конфигурация отличается от Manager с МТС Линк. Ничего не меняю.')
    require(isinstance(data['net'].get('dns'), str) and data['net']['dns'], 'В основном профиле нет DNS.')
    return data

def render(p, url, mts, keys):
    require(clean_room(url) == (p, url), 'Провайдер и ссылка не совпали.')
    net = {k: v for k, v in mts['net'].items() if k in ('dns', 'ice_local_ip')}
    net['transport'] = 'vp8channel' if p == 'dion' else 'datachannel'
    result = {'mode': 'srv', 'auth': {'provider': p}, 'room': {'id': url},
              'net': net, 'crypto': {'keys': keys},
              'stats': {'listen': f'127.0.0.1:{PORTS[p]}'}, 'debug': False}
    for section in ('socks', 'dtls', 'liveness', 'lifecycle'):
        if mts.get(section):
            result[section] = mts[section]
    if p == 'dion':
        result['vp8'] = {'fps': 60, 'batch_size': 64}
        if mts.get('udp'):
            result['udp'] = mts['udp']
    return result

def write(path, data, mode=0o600):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def service(p):
    require(p in PORTS, 'Неизвестный сервис.')
    return f'obhodus-reserve-{p}.service'

def conf(p):
    return HOME / (p + '.room')

def user(p):
    return 'obreserve-' + p

def unit(p):
    return f"""{OWNER}
[Unit]
Description=Obhodus reserve {p} 338
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=240
StartLimitBurst=8

[Service]
Type=exec
DynamicUser=yes
User={user(p)}
ExecStart=!{RUN} -I {ME} serve {p}
Restart=on-failure
RestartSec=15
TimeoutStopSec=7
KillMode=control-group
NoNewPrivileges=yes
CapabilityBoundingSet=CAP_SETUID CAP_SETGID CAP_KILL CAP_CHOWN CAP_DAC_READ_SEARCH
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK
RestrictSUIDSGID=yes
LockPersonality=yes
LimitCORE=0
UMask=0077

[Install]
WantedBy=multi-user.target
""".encode()

def ctl(*args, check=True):
    return subprocess.run(['systemctl', *args], check=check, capture_output=True,
                          text=True, timeout=40).returncode == 0

def active(name):
    return ctl('is-active', '--quiet', name, check=False)

def snapshot(p):
    keys = parse_ring(private(RING))
    url = private(conf(p)).decode().strip()
    return json.dumps(render(p, url, primary(), keys), sort_keys=True).encode()

def launch(raw, uid, gid):
    require(uid > 0 and gid > 0, 'Нет отдельного системного пользователя.')
    # The unprivileged process receives only the current active keys and its
    # own URL. No metadata, user names, argv credentials or on-disk key copy.
    fd = os.memfd_create('reserve', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as out:
            out.write(raw)
        os.lseek(fd, 0, 0)
        os.fchmod(fd, 0o400)
        os.fchown(fd, uid, gid)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS,
            fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SEAL)
        return subprocess.Popen([str(BINARY), f'/proc/self/fd/{fd}'], user=uid, group=gid,
            extra_groups=[], pass_fds=(fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env={'PATH': '/usr/bin:/bin', 'GOMAXPROCS': '2'})
    finally:
        os.close(fd)

def monitor(p, identity):
    # Replacing a key only recycles the reserve worker. Missing or invalid
    # state always kills the child rather than retaining stale access.
    content = snapshot(p)
    child = launch(content, identity.pw_uid, identity.pw_gid)
    try:
        stamp = None
        while child.poll() is None:
            now = tuple((st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_size)
                        for st in (f.lstat() for f in (RING, MTS, conf(p))))
            if now != stamp:
                if snapshot(p) != content:
                    return
                stamp = now
            time.sleep(0.5)
        raise Stop('Резервная комната отключилась. Проверьте ссылку и гостевой доступ.')
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=4)

def serve(p):
    who = pwd.getpwnam(user(p))
    verified(private(BINARY))
    while True:
        monitor(p, who)

def link(p):
    if not active(service(p)):
        return 'stopped'
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f'http://127.0.0.1:{PORTS[p]}/stats', timeout=1) as resp:
            body = json.loads(resp.read(262144))
        if body.get('link') in ('up', 'down', 'connecting') and isinstance(body.get('keys'), dict):
            return body['link']
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return 'starting'

def healthy(p):
    until = time.monotonic() + 105
    good = 0
    while time.monotonic() < until:
        good = good + 1 if link(p) == 'up' else 0
        if good >= (34 if p == 'dion' else 5):
            return True
        time.sleep(2)
    return False

def check_unit(p):
    target = UNITS / service(p)
    require(not target.is_symlink(), 'Найдена ссылка вместо службы.')
    if target.exists():
        require(private(target) == unit(p), 'Чужая служба с тем же именем. Установка отменена.')
    else:
        require(not ctl('cat', service(p), check=False), 'Имя службы уже занято.')
    return target

def install(p, url):
    require(active(MAIN), 'Основная служба МТС Линк не запущена.')
    require(not (STATE / 'core-trial.json').exists(), 'Дождитесь окончания обновления основного ядра.')
    render(p, url, primary(), parse_ring(private(RING)))
    target = check_unit(p)
    if not target.exists():
        with contextlib.suppress(KeyError):
            pwd.getpwnam(user(p))
            raise Stop('Системное имя уже занято.')
    before = private(conf(p)) if conf(p).exists() else None
    existed = target.exists()
    running = active(service(p))
    enabled = ctl('is-enabled', '--quiet', service(p), check=False)
    if not running:
        with socket.socket() as test:
            test.bind(('127.0.0.1', PORTS[p]))
    raw = binary()
    for path, data, mode in ((BINARY, raw, 0o755), (ME, Path(__file__).read_bytes(), 0o600)):
        if path.exists():
            require(private(path) == data, 'В каталоге резерва установлена другая версия. Замена отменена.')
        else:
            write(path, data, mode)
    try:
        write(conf(p), (url + '\n').encode())
        if not existed:
            write(target, unit(p), 0o644)
        ctl('daemon-reload')
        ctl('reset-failed', service(p), check=False)
        ctl('restart', service(p))
        print('Проверяю вход в ' + TITLES[p] + ' и стабильность сессии…', flush=True)
        require(healthy(p), 'Нет устойчивого входа. Проверьте гостевой доступ и сеть VPS.')
        require(active(MAIN), 'Основной сервис сейчас не активен.')
        ctl('enable', service(p))
    except BaseException:
        print('Откат изменений резервной комнаты.', file=sys.stderr)
        ctl('stop', service(p), check=False)
        if not enabled:
            ctl('disable', service(p), check=False)
        if before is None:
            conf(p).unlink(missing_ok=True)
        else:
            write(conf(p), before)
        if not existed:
            target.unlink(missing_ok=True)
        ctl('daemon-reload')
        if running:
            ctl('start', service(p))
        raise
    print(TITLES[p] + ' подключён на VPS. Вставьте ту же ссылку в «Резервные комнаты» на телефоне.')
    print('Проверка телефона и маршрута до выхода ещё нужна.')

def remove(p):
    target = check_unit(p)
    if target.exists():
        ctl('disable', '--now', service(p))
        target.unlink()
        conf(p).unlink(missing_ok=True)
        ctl('daemon-reload')
    print('Резерв ' + TITLES[p] + ' отключён.')

def main(args):
    os.umask(0o077)
    require(os.geteuid() == 0, 'Запустите с sudo.')
    if args == ['status']:
        for p in PORTS:
            print(TITLES[p], link(p))
        print('МТС Линк', 'active' if active(MAIN) else 'stopped')
        return
    if len(args) == 2 and args[0] == 'serve' and args[1] in PORTS:
        return serve(args[1])
    require(not args or (len(args) == 2 and args[0] == 'remove' and args[1] in PORTS),
            'Команды: без аргументов, status, remove ktalk, remove dion.')
    room = None
    if not args:
        print('На VPS с Обходус Manager. Вставьте ссылку на свою гостевую комнату без пароля и ожидания.')
        room = clean_room(getpass.getpass('HTTPS-ссылка (ввод скрыт): '))
    if not HOME.exists():
        HOME.mkdir(mode=0o700)
        HOME.chmod(0o755)
    st = HOME.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and st.st_mode & 0o022 == 0 and st.st_mode & 0o001,
            'Проверьте владельца и права каталога резерва.')
    with os.fdopen(os.open(HOME / 'install.lock', os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args:
            remove(args[1])
        else:
            install(*room)

if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit('Остановлено.')
    except Exception as e:
        sys.exit('Ошибка ' + type(e).__name__ + '. Проверьте конфигурацию Manager, сеть и права на VPS.')
