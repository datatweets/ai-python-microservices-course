"""Write synthetic device logs (syslog style) to data/logs/, one file per equipment serial.

Run from the repo root, after make_legacy_db.py:  python3 data/scripts/make_logs.py
Uses only the Python standard library. A fixed seed makes the output repeatable.

20 serials from the legacy database, 30 days (2026-10-27 to 2026-11-25). Each file has a
daily heartbeat, alarm episodes (PA_FAN_FAIL, TX_POWER_LOW, VSWR_HIGH, TEMP_HIGH,
SYNC_LOSS: raised, details, cleared) and operator activity. Operator logins carry an IP
address and an operator email: Class 2 redacts both before anything is embedded.

Line format:
  2026-11-02T03:14:07Z rx200-site-0042-a nwrs-ctl[812]: MAJOR PA_FAN_FAIL raised serial=... key=value ...
"""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = DATA_DIR / "logs"
SEED = 4471
START = datetime(2026, 10, 27)
DAYS = 30

OPERATORS = ["ops.lena.marsh", "ops.gideon.thorne", "noc.amara.adeyemi", "noc.felix.strand"]

# alarm -> (severity, raised detail, follow-up detail, cleared detail)
EPISODES = {
    "PA_FAN_FAIL": ("MAJOR", "fan={fan} rpm={rpm} min_rpm={min_rpm}",
                    "PA output reduced by 3 dB to protect heatsink temp_c={temp}",
                    "fan={fan} rpm={ok_rpm}"),
    "TX_POWER_LOW": ("MAJOR", "fwd_w={low_w} setting_w={set_w} delta_db=-{delta}",
                     "TX LED amber; coverage degraded",
                     "fwd_w={set_w}"),
    "VSWR_HIGH": ("CRITICAL", "vswr={vswr} fwd_w={fwd} refl_w={refl}",
                  "transmitter shut down; retry in 300 s",
                  "vswr=1.3 after retry"),
    "TEMP_HIGH": ("MINOR", "heatsink_c={hot} threshold_c=70 intake_c={intake}",
                  "fans at 100 %",
                  "heatsink_c=58"),
    "SYNC_LOSS": ("MAJOR", "ref=gps sats={sats} antenna_ma={ma}",
                  "holdover started; max {hold} h",
                  "ref=gps sats=9 locked"),
}
ALARMS_BY_MODEL = {
    "RX-200": ["PA_FAN_FAIL", "TX_POWER_LOW", "VSWR_HIGH", "TEMP_HIGH", "SYNC_LOSS"],
    "RX-300": ["PA_FAN_FAIL", "TX_POWER_LOW", "VSWR_HIGH", "TEMP_HIGH", "SYNC_LOSS"],
    "PX-50": ["PA_FAN_FAIL", "TX_POWER_LOW", "VSWR_HIGH", "TEMP_HIGH"],
}


def stamp(moment: datetime) -> str:
    """ISO-8601 UTC timestamp."""
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def pick_units(rng: random.Random) -> list[tuple[str, str, str, str]]:
    """20 (serial, model, firmware, site) rows, always including Class 1's NW-7Q2K9P4M."""
    conn = sqlite3.connect(DATA_DIR / "legacy" / "service_history.sqlite")
    rows = conn.execute(
        "SELECT serial_number, model, firmware_version, site_id FROM equipment ORDER BY equipment_id"
    ).fetchall()
    conn.close()
    first, rest = rows[0], rows[1:]
    return [first, *rng.sample(rest, 19)]


def episode_lines(rng, alarm, at, host, pid, base):
    """Raised, follow-up and cleared lines for one alarm episode."""
    severity, raised, follow, cleared = EPISODES[alarm]
    values = {
        "fan": rng.choice([1, 2]), "rpm": rng.choice([0, 0, 1180, 1960]), "min_rpm": 2400,
        "temp": rng.randint(66, 74), "ok_rpm": rng.randint(2900, 3600),
        "low_w": round(rng.uniform(18, 30), 1), "set_w": 40.0, "delta": round(rng.uniform(2.1, 4.5), 1),
        "vswr": round(rng.uniform(3.1, 5.2), 1), "fwd": round(rng.uniform(8, 20), 1),
        "refl": round(rng.uniform(2, 6), 1), "hot": rng.randint(71, 78), "intake": rng.randint(35, 46),
        "sats": rng.choice([0, 1, 2, 3]), "ma": rng.choice([0, 3, 140]), "hold": 8,
    }
    duration = timedelta(minutes=rng.randint(12, 600))
    prefix = f"{host} nwrs-ctl[{pid}]:"
    return [
        (at, f"{prefix} {severity} {alarm} raised {base} {raised.format(**values)}"),
        (at + timedelta(seconds=rng.randint(5, 90)), f"{prefix} {severity} {alarm} {follow.format(**values)}"),
        (at + duration, f"{prefix} INFO {alarm} cleared {base} {cleared.format(**values)}"),
    ]


def operator_line(rng, at, host, pid, base):
    """A login or a config change, with an IP address and an operator email (to be redacted)."""
    user = f"{rng.choice(OPERATORS)}@northwind-ops.example"
    ip = f"10.{rng.randint(40, 49)}.{rng.randint(0, 255)}.{rng.randint(2, 254)}"
    if rng.random() < 0.7:
        return (at, f"{host} nwrs-auth[{pid + 3}]: NOTICE AUTH login ok {base} user={user} src={ip} via=ssh")
    trap = f"10.44.0.{rng.randint(10, 30)}"
    return (at, f"{host} nwrs-ctl[{pid}]: NOTICE CONFIG snmp trap target set to {trap} {base} by user={user} src={ip}")


def device_log(rng: random.Random, serial: str, model: str, fw: str, site: str, index: int) -> str:
    """All lines for one device over 30 days, sorted by time."""
    host = f"{model.lower().replace('-', '')}-{site.lower()}-{'abcd'[index % 4]}"
    pid = rng.randint(300, 2000)
    base = f"serial={serial} model={model} fw={fw}"
    lines = []
    for day in range(DAYS):
        at = START + timedelta(days=day, minutes=rng.randint(0, 5))
        temp, fwd, vswr = rng.randint(34, 48), round(rng.uniform(38.5, 40.4), 1), round(rng.uniform(1.1, 1.4), 2)
        lines.append((at, f"{host} nwrs-ctl[{pid}]: INFO HEARTBEAT {base} uptime_h={24 * (day + 3)} "
                          f"heatsink_c={temp} fwd_w={fwd} vswr={vswr} sync=locked"))
    for _ in range(rng.randint(1, 4)):
        alarm = rng.choice(ALARMS_BY_MODEL[model])
        at = START + timedelta(days=rng.randint(0, DAYS - 2), minutes=rng.randint(60, 1380))
        lines += episode_lines(rng, alarm, at, host, pid, base)
    for _ in range(rng.randint(2, 5)):
        at = START + timedelta(days=rng.randint(0, DAYS - 1), minutes=rng.randint(420, 1080))
        lines.append(operator_line(rng, at, host, pid, base))
    lines.sort(key=lambda item: item[0])
    return "".join(f"{stamp(at)} {text}\n" for at, text in lines)


def main() -> None:
    """Write one .log file per device."""
    rng = random.Random(SEED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.log"):
        old.unlink()
    total = 0
    for index, (serial, model, fw, site) in enumerate(pick_units(rng)):
        text = device_log(rng, serial, model, fw, site, index)
        (OUT_DIR / f"{serial}.log").write_text(text, encoding="utf-8")
        total += text.count("\n")
    print(f"wrote data/logs/: 20 devices, {total} lines")


if __name__ == "__main__":
    main()
