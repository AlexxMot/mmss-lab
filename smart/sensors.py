"""Емулятор сенсорів входу: публікує телеметрію MQTT за схемою повідомлення.

Предметна область: аналіз потоку відвідувачів (вхід до читальної зали).
Запуск з кореня репозиторію: python smart/sensors.py
Параметри — змінні середовища: BROKER, HZ, DURATION, DROP, DUP, LATE, BAD.
"""
import json
import math
import os
import random
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

BROKER = os.environ.get("BROKER", "localhost")
HZ = float(os.environ.get("HZ", "1"))                # частота одного сенсора, 1/с
DURATION = float(os.environ.get("DURATION", "0"))    # с; 0 — без обмеження
# Частки внесених збоїв — щоб перевірити підписника
DROP = float(os.environ.get("DROP", "0"))   # пропущений показ
DUP = float(os.environ.get("DUP", "0"))     # дублікат
LATE = float(os.environ.get("LATE", "0"))   # позачерговий показ
BAD = float(os.environ.get("BAD", "0"))     # зайве зіпсоване повідомлення
BOOT_FILE = Path(os.environ.get("BOOT_FILE", "data/boot.txt"))

SITE, ROOM = "k1", "lib"     # корпус і приміщення (читальна зала) — рівні теми


def passes(t):
    """Проходи через вхід за інтервал: пік щогодини (кінець пари)."""
    rush = max(0.0, math.sin(2 * math.pi * t / 3600)) ** 8
    return 1 + 12 * rush


def presence(t):
    """Імовірність, що біля входу хтось є (0…1); сам показ — 0 або 1."""
    return 0.3 + 0.6 * max(0.0, math.sin(2 * math.pi * t / 3600)) ** 4


# Сенсори: назва, величина, одиниця, шум (σ), модель значення, ціле значення
SENSORS = [
    ("pass-1", "pass", "pers", 1.0, passes, True),
    ("pir-1", "presence", "bool", 0.0, presence, True),
    ("co2-1", "co2", "ppm", 10, lambda t: 650 + 300 * math.sin(t / 900), False),
]


def value(sensor, t):
    """Значення показу в межах реального діапазону сенсора."""
    _, qty, _, noise, model, integer = sensor
    if qty == "presence":
        return int(random.random() < model(t))
    v = model(t) + random.gauss(0, noise)
    return max(0, round(v)) if integer else round(v, 1)


def next_boot():
    """Номер запуску: зростає після кожного перезапуску емулятора."""
    boot = int(BOOT_FILE.read_text()) + 1 if BOOT_FILE.exists() else 1
    BOOT_FILE.parent.mkdir(parents=True, exist_ok=True)
    BOOT_FILE.write_text(str(boot))
    return boot


def connect(name):
    """Окремий клієнт MQTT для кожного сенсора — зі своїм заповітом."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id=f"{ROOM}-{name}")
    state = f"{SITE}/{ROOM}/{name}/state"
    client.will_set(state, "offline", qos=1, retain=True)
    client.connect_async(BROKER, 1883, keepalive=30)
    client.loop_start()          # підключається й перепідключається сам
    while not client.is_connected():
        time.sleep(0.1)
    client.publish(state, "online", qos=1, retain=True)
    return client


def main():
    boot = next_boot()
    print(f"Підключення до {BROKER}…", flush=True)
    clients = [connect(s[0]) for s in SENSORS]
    seq = [0] * len(SENSORS)
    stats = dict(published=0, drop=0, dup=0, late=0, bad=0)
    held = None                         # показ, відкладений для зміни порядку
    period = 1 / (HZ * len(SENSORS))
    start = next_t = time.monotonic()
    print(f"boot={boot}, HZ={HZ}, сенсорів: {len(SENSORS)}", flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    i = 0
    try:
        while not DURATION or time.monotonic() - start < DURATION:
            k = i % len(SENSORS)
            name, qty, unit = SENSORS[k][:3]
            msg = {
                "dev": f"{ROOM}-{name}", "boot": boot, "seq": seq[k],
                "ts": datetime.now(timezone.utc).isoformat(
                    timespec="milliseconds").replace("+00:00", "Z"),
                "qty": qty, "val": value(SENSORS[k], time.time()), "unit": unit,
            }
            seq[k] += 1
            topic = f"{SITE}/{ROOM}/{name}/tele"
            body = json.dumps(msg, separators=(",", ":"))
            faults = i >= len(SENSORS)        # перший показ кожного — без збоїв
            r = random.random()
            if faults and r < DROP:           # показ «загубився»
                stats["drop"] += 1
            elif faults and r < DROP + LATE and held is None:
                held = (k, topic, body)       # надійде пізніше
                stats["late"] += 1
            else:
                clients[k].publish(topic, body)              # QoS 0
                stats["published"] += 1
                if faults and random.random() < DUP:         # той самий ще раз
                    clients[k].publish(topic, body)
                    stats["dup"] += 1
                if held and held[0] == k:                    # відкладений — після
                    clients[k].publish(held[1], held[2])
                    stats["published"] += 1
                    held = None
            if faults and random.random() < BAD:             # зіпсований формат
                clients[k].publish(topic, body[: len(body) // 2])
                stats["bad"] += 1
            i += 1
            next_t += period
            time.sleep(max(0.0, next_t - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        if held:                                  # не лишати відкладений
            clients[held[0]].publish(held[1], held[2])
            stats["published"] += 1
        for (name, *_), client in zip(SENSORS, clients):
            client.publish(f"{SITE}/{ROOM}/{name}/state", "offline",
                           qos=1, retain=True).wait_for_publish(2)
            client.disconnect()
        print(f"Підсумок: {stats}", flush=True)


if __name__ == "__main__":
    main()
