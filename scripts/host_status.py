#!/usr/bin/env python3
"""Sends a few resource values of this host to Home Assistant (MQTT discovery).

Runs every 5 min by cron as pi on cloudy, barry and moode; takes 20 s.
Only collects: limits and alerts are in the HA automation host_status_alert.
"""
import json
import os
import shutil
import socket
import subprocess
import time

BROKER = "cloudy"
DISKS = ["/", "/media/disk"]  # skipped where not mounted
EXPIRE_AFTER = 900  # s without a message until HA shows "unavailable"

# key: (name, unit, extra discovery options)
SENSORS = {
    "cpu": ("CPU", "%", {"icon": "mdi:cpu-64-bit"}),
    "ram": ("RAM verfügbar", "%", {"icon": "mdi:memory"}),
    "disk": ("Platte", "%", {"icon": "mdi:harddisk"}),
    "temperature": ("Temperatur", "°C", {"device_class": "temperature"}),
    "services": ("Dienste", None, {"icon": "mdi:cog-outline"}),
}


def cpu_times():
    """Returns (busy, total) jiffies since boot."""
    with open("/proc/stat") as f:
        t = [int(x) for x in f.readline().split()[1:9]]
    return sum(t) - t[3] - t[4], sum(t)  # without idle and iowait


def ram_available():
    with open("/proc/meminfo") as f:
        mem = {line.split(":")[0]: int(line.split()[1]) for line in f}
    return 100 * mem["MemAvailable"] / mem["MemTotal"]


def disk_used(path):
    d = shutil.disk_usage(path)
    return 100 * d.used / (d.used + d.free)  # like df


def broken_services():
    # auto-restart: units with Restart=always loop there and never get "failed"
    out = subprocess.run(
        ["systemctl", "list-units", "--type=service", "--state=failed,auto-restart",
         "--plain", "--no-legend"], capture_output=True, text=True, check=True).stdout
    return {line.split()[0].removesuffix(".service") for line in out.splitlines()}


def publish(topic, payload, *options):
    subprocess.run(["mosquitto_pub", "-h", BROKER, "-t", topic, "-s", *options],
                   input=json.dumps(payload), text=True, check=True)


host = socket.gethostname()

busy, total = cpu_times()
broken = set()
for _ in range(10):  # a restart loop is visible only part of the time
    broken |= broken_services()
    time.sleep(2)
busy, total = [b - a for a, b in zip((busy, total), cpu_times())]

with open("/sys/class/thermal/thermal_zone0/temp") as f:
    temperature = int(f.read()) / 1000

values = {
    "cpu": round(100 * busy / total),
    "ram": round(ram_available()),
    "disk": round(max(disk_used(d) for d in DISKS if os.path.ismount(d))),
    "temperature": round(temperature),
    "services": ", ".join(sorted(broken))[:255] or "ok",
}
print(host, values)

components = {}
for key, (name, unit, extra) in SENSORS.items():
    components[key] = {
        "platform": "sensor",
        "name": name,
        "unique_id": f"host_status_{host}_{key}",
        "default_entity_id": f"sensor.host_status_{host}_{key}",
        "value_template": "{{ value_json.%s }}" % key,
        "expire_after": EXPIRE_AFTER,
        **extra,
    }
    if unit:
        components[key].update(unit_of_measurement=unit, state_class="measurement")

publish(f"homeassistant/device/host_status_{host}/config", {
    "device": {"identifiers": [f"host_status_{host}"], "name": f"Status {host}"},
    "origin": {"name": "cloudy/scripts/host_status.py"},
    "state_topic": f"host_status/{host}",
    "components": components,
}, "-r")
# Not retained: a dead host must not look alive after a restart of HA.
publish(f"host_status/{host}", values)
