#!/bin/sh
# Runs on moode (Pi 4B). Power-cycles the Pi's USB-A ports when a message
# arrives on MQTT topic moode/usb/cycle (payload ignored). Used to reset the
# Moes IR blaster, which is powered from moode's USB, when it hangs; HA sends
# the message (automation technics_ir_hang_alert).
#
# All four USB-A ports are ganged on the Pi 4B: everything on USB is cycled.
# The USB2 hub 1-1 and the USB3 hub 2 are duals of each other, so both are
# switched (uhubctl README, "Raspberry Pi 4B").
#
# Needs: apt install uhubctl mosquitto-clients; runs as root (uhubctl).
# Install: copy to /usr/local/bin/, moode_usb_cycle.service to /etc/systemd/system/,
# then systemctl enable --now moode_usb_cycle.

BROKER=${BROKER:-cloudy}
TOPIC=${TOPIC:-moode/usb/cycle}
OFF_SECONDS=${OFF_SECONDS:-5}
MIN_INTERVAL=${MIN_INTERVAL:-60}   # ignore requests sooner than this after a cycle

last=0
mosquitto_sub -h "$BROKER" -t "$TOPIC" -q 1 | while read -r _; do
    now=$(date +%s)
    if [ $((now - last)) -lt "$MIN_INTERVAL" ]; then
        echo "request ignored: last cycle $((now - last)) s ago"
        continue
    fi
    echo "cycling USB power (${OFF_SECONDS} s off)"
    uhubctl -l 2 -a off >/dev/null && uhubctl -l 1-1 -a off >/dev/null \
        || echo "uhubctl off failed"
    sleep "$OFF_SECONDS"
    uhubctl -l 1-1 -a on >/dev/null && uhubctl -l 2 -a on >/dev/null \
        || echo "uhubctl on failed"
    echo "USB power back on"
    last=$(date +%s)
done
echo "mosquitto_sub ended"
exit 1
