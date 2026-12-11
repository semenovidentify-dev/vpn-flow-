#!/usr/bin/env python3
"""Low-overhead, read-only Pixel energy sampler for the actual 317/318 APK."""
import argparse
import json
import re
import shlex
import subprocess
import time
from pathlib import Path

PACKAGE = 'org.proofkit.app.vpnflowpixel356'


def parse_battery(output):
    if 'UPDATES STOPPED' in output.upper():
        raise ValueError('Battery service is in simulated state')
    fields = {}
    for line in output.splitlines():
        key, sep, value = line.partition(':')
        if sep and value.strip():
            fields[key.strip()] = value.strip()
    powered = [fields.get(k) for k in ('AC powered', 'USB powered', 'Wireless powered')]
    if any(v != 'false' for v in powered) or fields.get('Dock powered', 'false') != 'false':
        raise ValueError('Unplug all power sources; power state must be verified')
    if fields.get('status') != '3':
        raise ValueError('Battery must report discharging (status 3)')

    def number(key):
        v = fields.get(key, '')
        return int(v) if re.fullmatch(r'-?\d+', v) else None

    temperature = number('temperature')
    if temperature is None or not -300 <= temperature <= 1000:
        raise ValueError('Battery temperature unavailable or implausible')
    charge = number('Charge counter')
    return {'temperature_c': temperature / 10, 'charge_uah': charge if charge is not None and charge > 0 else None}


def base_path(output):
    paths = [line[8:] for line in output.splitlines() if line.startswith('package:')]
    if len(paths) != 1 or not paths[0].startswith('/') or not paths[0].endswith('/base.apk'):
        raise ValueError('Expected exactly one installed standalone base APK')
    return paths[0]


def digest(output):
    match = re.match(r'^([0-9a-fA-F]{64})\s+', output)
    if not match:
        raise ValueError('Installed APK digest unavailable')
    return match[1].lower()


def summarize(samples):
    if len(samples) < 2 or samples[-1]['elapsed_s'] <= samples[0]['elapsed_s']:
        raise ValueError('Need two time-ordered samples')
    duration = samples[-1]['elapsed_s'] - samples[0]['elapsed_s']
    charges = [s['charge_uah'] for s in samples]
    # Do not silently interpret unsupported or increasing charge readings as zero.
    consumed = charges[0] - charges[-1] if all(v is not None for v in charges) and charges[0] >= charges[-1] else None
    temperatures = [s['temperature_c'] for s in samples]
    return {'duration_s': duration, 'start_c': temperatures[0], 'end_c': temperatures[-1],
            'max_sampled_c': max(temperatures), 'charge_delta_uah': consumed,
            'charge_uah_per_min': None if consumed is None else consumed * 60 / duration}


def collect(args, shell, clock=time.monotonic, sleep=time.sleep):
    model = shell('getprop', 'ro.product.model').strip()
    sdk = shell('getprop', 'ro.build.version.sdk').strip()
    abi = shell('getprop', 'ro.product.cpu.abi').strip()
    if model not in ('Pixel 9', 'Pixel 10') or abi != 'arm64-v8a':
        raise ValueError(f'Unsupported device: {model} / {abi}')

    def installed():
        path = base_path(shell('pm', 'path', PACKAGE))
        return digest(shell('sha256sum', shlex.quote(path)))

    if installed() != args.apk_sha256.lower():
        raise ValueError('Installed APK does not match expected digest')
    start = clock()
    samples = []
    for i in range(args.duration // args.interval + 1):
        sleep(max(0, start + i * args.interval - clock()))
        before = clock()
        sample = parse_battery(shell('dumpsys', 'battery'))
        after = clock()
        sample.update(elapsed_s=round((before + after) / 2 - start, 3))
        samples.append(sample)
    if installed() != args.apk_sha256.lower():
        raise ValueError('APK changed during run')
    return {'model': model, 'sdk': sdk, 'abi': abi, 'package': PACKAGE,
            'apk_sha256': args.apk_sha256.lower(), 'label_user_supplied': args.label,
            'network_user_supplied': args.network, 'samples': samples, 'summary': summarize(samples)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial', required=True)
    p.add_argument('--apk-sha256', required=True)
    p.add_argument('--label', required=True, choices=('vpn-off', 'youtube-1080p', 'browser', 'screen-off'))
    p.add_argument('--network', required=True, choices=('wifi', 'lte'))
    p.add_argument('--duration', type=int, default=600)
    p.add_argument('--interval', type=int, default=30)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if not re.fullmatch(r'[0-9a-fA-F]{64}', a.apk_sha256) or a.interval < 15 or a.duration < a.interval or a.duration % a.interval:
        p.error('Require SHA256, interval >=15s, duration a positive multiple of interval')
    if a.out.exists():
        p.error('Output already exists')

    def shell(*cmd):
        return subprocess.run(['adb', '-s', a.serial, 'shell', *cmd], check=True,
                              text=True, capture_output=True, timeout=30).stdout

    result = collect(a, shell)
    with a.out.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
    print(json.dumps(result['summary']))


if __name__ == '__main__':
    main()
