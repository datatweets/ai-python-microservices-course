"""Build the synthetic legacy service-history database in data/legacy/.

Run from the repo root:  python3 data/scripts/make_legacy_db.py
Uses only the Python standard library (sqlite3). A fixed random seed makes the output
the same every time.

Writes:
- data/legacy/schema.sql             the normalized legacy schema (6 tables, lots of columns)
- data/legacy/seed.sql               INSERT statements for every row
- data/legacy/service_history.sqlite schema.sql + seed.sql, ready to query

Planted for the Class 2 redaction lab (all fictional):
- technician full names and phone numbers in work-order notes,
- email addresses, IP addresses and street addresses in notes,
- a few "password: ...", "SNMP community: ..." and API-key-looking strings,
- personal data in columns that flattening must drop (sites.street_address,
  sites.landlord_contact, work_orders.customer_contact, technicians.*).
The technician ids (TECH-0007) are safe to keep.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "legacy"
SEED = 20261127

# Work orders the Class 2 golden set expects for the "what fixed it at other sites" question.
PLANTED_GNSS_ARRESTOR_IDS = (1037, 1094, 1158, 1203, 1266)

SCHEMA = """\
-- Legacy service-history database (Northwind field service, fictional).
-- Normalized, wide and full of columns nobody needs for search: that's the point.

CREATE TABLE sites (
    site_id          TEXT PRIMARY KEY,          -- SITE-0042
    site_name        TEXT NOT NULL,
    region           TEXT NOT NULL,
    street_address   TEXT NOT NULL,             -- personal/location data: never embed
    city             TEXT NOT NULL,
    postal_code      TEXT NOT NULL,
    latitude         REAL,
    longitude        REAL,
    landlord_contact TEXT,                      -- name and phone: never embed
    access_notes     TEXT,
    lease_ref        TEXT,
    created_at       TEXT NOT NULL
);

CREATE TABLE equipment (
    equipment_id     INTEGER PRIMARY KEY,
    serial_number    TEXT NOT NULL UNIQUE,      -- NW-7Q2K9P4M
    model            TEXT NOT NULL,             -- RX-200 | RX-300 | PX-50
    firmware_version TEXT NOT NULL,
    site_id          TEXT NOT NULL REFERENCES sites(site_id),
    rack_position    TEXT,
    installed_on     TEXT NOT NULL,
    asset_tag        TEXT,
    purchase_order   TEXT,
    warranty_code    TEXT
);

CREATE TABLE technicians (
    technician_id    TEXT PRIMARY KEY,          -- TECH-0007 (safe to keep)
    full_name        TEXT NOT NULL,             -- personal data
    phone            TEXT NOT NULL,             -- personal data
    email            TEXT NOT NULL,             -- personal data
    employer         TEXT NOT NULL,
    home_base        TEXT,
    hired_on         TEXT
);

CREATE TABLE work_orders (
    work_order_id    INTEGER PRIMARY KEY,
    ticket_ref       TEXT NOT NULL UNIQUE,      -- SR-001042: the legacy source id
    equipment_id     INTEGER NOT NULL REFERENCES equipment(equipment_id),
    site_id          TEXT NOT NULL REFERENCES sites(site_id),
    technician_id    TEXT NOT NULL REFERENCES technicians(technician_id),
    opened_at        TEXT NOT NULL,
    closed_at        TEXT,
    status           TEXT NOT NULL,             -- open | closed | cancelled
    priority         TEXT NOT NULL,             -- P1..P4
    symptom_code     TEXT NOT NULL,             -- PA_FAN_FAIL, TX_POWER_LOW, ...
    symptom_text     TEXT NOT NULL,
    root_cause       TEXT,
    resolution_code  TEXT,
    resolution_text  TEXT,
    labor_minutes    INTEGER,
    billing_code     TEXT,
    cost_center      TEXT,
    sla_tier         TEXT,
    crm_case_ref     TEXT,
    customer_contact TEXT,                      -- name and phone: never embed
    dispatch_notes   TEXT,
    legacy_flags     TEXT,
    etl_batch_id     TEXT,
    row_version      INTEGER NOT NULL DEFAULT 1,
    created_by       TEXT,
    updated_by       TEXT,
    updated_at       TEXT
);

CREATE TABLE work_order_notes (
    note_id              INTEGER PRIMARY KEY,
    work_order_id        INTEGER NOT NULL REFERENCES work_orders(work_order_id),
    author_technician_id TEXT NOT NULL REFERENCES technicians(technician_id),
    created_at           TEXT NOT NULL,
    body                 TEXT NOT NULL          -- free text: names, phones, secrets...
);

CREATE TABLE parts_used (
    part_use_id      INTEGER PRIMARY KEY,
    work_order_id    INTEGER NOT NULL REFERENCES work_orders(work_order_id),
    part_number      TEXT NOT NULL,
    description      TEXT NOT NULL,
    quantity         INTEGER NOT NULL,
    unit_cost        REAL,
    supplier_ref     TEXT
);

CREATE INDEX idx_notes_work_order ON work_order_notes(work_order_id);
CREATE INDEX idx_parts_work_order ON parts_used(work_order_id);
"""

FIRST_NAMES = [
    "Dana", "Marcus", "Priya", "Tomasz", "Lena", "Owen", "Amara", "Felix", "Ines", "Jonah",
    "Keiko", "Rafael", "Sofia", "Victor", "Hanna", "Elliot", "Maya", "Gideon", "Noor", "Callum",
]
LAST_NAMES = [
    "Whitfield", "Okafor", "Raman", "Kowalczyk", "Marsh", "Brennan", "Adeyemi", "Lindqvist",
    "Castell", "Pryce", "Moriyama", "Duarte", "Albrecht", "Thorne", "Vasquez", "Holloway",
    "Strand", "Achebe", "Farrow", "Delacroix",
]
PLACES = [
    "Harbor Point", "Cedar Ridge", "Millbrook", "Stonegate", "Fallow Creek", "Iron Hill",
    "Westmere", "Kestrel Bay", "Ashford Gap", "Pine Hollow", "Redcliff", "Oakvale",
    "Silver Lake", "Thornbury", "Brightwater", "Eastfield", "Larkspur", "Granite Falls",
    "Marlow Heath", "Copperton",
]
STREETS = ["Quarry", "Harbor", "Ridge", "Mill", "Station", "Beacon", "Tower", "Orchard", "Canal"]
STREET_TYPES = ["Road", "Street", "Avenue", "Lane", "Drive", "Way"]
REGIONS = ["North", "South", "East", "West", "Central"]
FIRMWARE = {
    "RX-200": ["4.2.0", "4.2.1", "4.2.1", "4.3.0"],
    "RX-300": ["5.0.2", "5.1.0", "5.1.3", "5.1.3"],
    "PX-50": ["1.3.2", "1.4.0", "1.4.0"],
}

# (models, symptom_code, symptom texts, root cause, resolution code, resolution texts, parts)
SCENARIOS = [
    (("RX-200",), "PA_FAN_FAIL",
     ["FAN LED blinking red, fan 2 not spinning", "PA fan alarm on front panel, loud bearing noise",
      "PA_FAN_FAIL raised overnight, both fans slow"],
     "Worn fan bearings", "REPLACED_PART",
     ["Replaced PA fan assembly NW-FAN-200, both fans above 2400 rpm after replacement",
      "Replaced fan assembly; tightened mounting screws to spec; alarm cleared"],
     [("NW-FAN-200", "PA fan assembly (2 fans + harness)", 1, 86.0)]),
    (("RX-200",), "PA_FAN_FAIL",
     ["Fan alarm after site visit by another crew", "PA_FAN_FAIL intermittent since Tuesday"],
     "Fan connector J7 not fully seated", "ADJUSTED",
     ["Reseated fan harness at J7 and J8, alarm cleared within 30 s",
      "Connector J8 was half out; reseated and monitored for 1 hour"],
     []),
    (("RX-200",), "PA_FAN_FAIL",
     ["False fan alarms after upgrade to 4.2.0, fans sound normal"],
     "Firmware 4.2.0 fan threshold bug", "FIRMWARE",
     ["Upgraded firmware to 4.2.1; no further fan alarms", "Upgraded to 4.3.0, alarm gone"],
     []),
    (("RX-200", "RX-300"), "TX_POWER_LOW",
     ["Tx power low after storm", "Users report poor coverage at the edge, TX LED amber"],
     "Water in jumper cable", "REPLACED_PART",
     ["Replaced wet jumper cable between TX OUT and arrestor; forward power back to 39.5 W",
      "Found water in N-type connector; replaced jumper and resealed"],
     [("NW-JMP-N1M", "N-type jumper 1 m", 1, 24.5)]),
    (("RX-200",), "TX_POWER_LOW",
     ["Output power 25 W instead of 40 W after firmware upgrade"],
     "Power setting reset by upgrade", "CONFIG",
     ["Set output power back to 40 W in web console; verified with power meter"],
     []),
    (("RX-200", "RX-300"), "TX_POWER_LOW",
     ["Forward power dropping slowly over several weeks"],
     "PA module degraded", "REPLACED_PART",
     ["Replaced PA module; forward power 40.2 W at 40 W setting",
      "PA module only gave 29 W; swapped module and recalibrated"],
     [("NW-PA-2", "PA module PA-2", 1, 1240.0)]),
    (("RX-200", "RX-300", "PX-50"), "VSWR_HIGH",
     ["VSWR alarm after heavy rain, transmitter shut down", "VSWR_HIGH, carrier off air"],
     "Water ingress at antenna connector", "REPLACED_PART",
     ["Dried and resealed antenna connector with self-amalgamating tape; VSWR now 1.3:1",
      "Replaced corroded jumper at the duplexer; VSWR 1.2:1"],
     [("NW-TAPE-SA", "Self-amalgamating tape roll", 1, 9.0)]),
    (("RX-200", "RX-300"), "VSWR_HIGH",
     ["VSWR high right after tower crew visit"],
     "Feeder on wrong duplexer port", "ADJUSTED",
     ["Feeder was on the RX port; moved to the TX port per label; VSWR 1.25:1"],
     []),
    (("RX-200", "RX-300", "PX-50"), "TEMP_HIGH",
     ["Temperature alarm in afternoon, shelter very hot", "TEMP_HIGH critical, transmitter restarted"],
     "Site HVAC failure", "ESCALATED",
     ["HVAC unit failed; raised facilities ticket; temporary fan placed in shelter",
      "Reset HVAC breaker; room temperature back to 24 C"],
     []),
    (("RX-200", "PX-50"), "TEMP_HIGH",
     ["Heatsink temperature creeping up for weeks"],
     "Clogged air filter", "CLEANED",
     ["Air filter completely clogged; replaced with NW-FLT-200 and cleaned old one",
      "Cleaned heatsink fins and filter; temperature down 12 C"],
     [("NW-FLT-200", "Air filter (foam)", 1, 12.0)]),
    (("RX-200",), "SYNC_LOSS",
     ["SYNC LED blinking amber, GPS lost", "SYNC_LOSS alarm, radio in holdover"],
     "GPS antenna blocked", "ADJUSTED",
     ["New building blocks sky view; moved GPS antenna to roof edge, 9 satellites tracked"],
     []),
    (("RX-200",), "SYNC_LOSS",
     ["Holdover expired, radio stopped transmitting"],
     "Timing card fault", "REPLACED_PART",
     ["Replaced timing card TMC-2; locked to GPS in 6 minutes"],
     [("NW-TMC-2", "Timing card TMC-2", 1, 610.0)]),
    (("RX-300",), "SYNC_LOSS",
     ["E-41 SYNC_LOSS at certain hours only", "E-41 returns every afternoon"],
     "Too few satellites at some hours", "ADJUSTED",
     ["Relocated GNSS antenna away from the tower leg; tracking 11 satellites"],
     []),
    (("RX-300",), "SYNC_LOSS",
     ["E-41 clears but comes back within a day"],
     "GTM-3 timing module fault", "REPLACED_PART",
     ["Replaced GTM-3 timing module (rev C); holdover test passed"],
     [("NW-GTM-3", "GNSS timing module GTM-3", 1, 780.0)]),
    (("RX-300",), "PA_FAN_FAIL",
     ["E-28 fan B below 3000 rpm"],
     "Fan module worn", "REPLACED_PART",
     ["Hot-swapped fan module B with NW-FAN-300, both fans above 3300 rpm"],
     [("NW-FAN-300", "Fan module (hot-swap)", 1, 64.0)]),
    (("PX-50",), "PA_FAN_FAIL",
     ["PX-50 fan tray alarm, modules limited to 70 %"],
     "Fan tray connector loose", "REPLACED_PART",
     ["Replaced fan tray NW-FT-50 within 60 s window; modules back to full output",
      "Fan tray connector reseated; alarm cleared"],
     [("NW-FT-50", "PX-50 fan tray", 1, 210.0)]),
    (("PX-50",), "TX_POWER_LOW",
     ["Shelf output 2 dB low, one module LED flashing red"],
     "PA module failed", "REPLACED_PART",
     ["Replaced PXA-50 module in slot 3; shelf output back to 380 W"],
     [("PXA-50", "PX-50 PA module", 1, 1890.0)]),
    (("RX-200", "RX-300"), "PSU_VOLT_LOW",
     ["DC input low alarm during mains outage"],
     "Battery string weak", "ESCALATED",
     ["Battery string at -41 V under load; escalated to power team for battery replacement"],
     []),
]

PLANTED_GNSS = (
    ("RX-300",), "SYNC_LOSS",
    ["E-41 SYNC_LOSS after thunderstorm, E-45 GNSS antenna current 0 mA",
     "Lost GNSS timing after lightning nearby, holdover running, E-45 active"],
    "GNSS surge arrestor failed after lightning", "REPLACED_PART",
    ["Replaced GNSS surge arrestor NW-SA-GPS at the cable entry; reference locked after 12 min",
     "Surge arrestor open circuit; fitted new NW-SA-GPS, antenna current 38 mA, E-41 cleared"],
    [("NW-SA-GPS", "GNSS surge arrestor", 1, 45.0)],
)

TECH_NOTES = [
    "Measured forward power {fwd:.1f} W, reflected {refl:.1f} W.",
    "Alarm cleared after the action above. Monitored for 30 minutes, no return.",
    "Checked the alarm history: {code} raised {n} times in the last 7 days.",
    "Fan tach readings {rpm1} rpm and {rpm2} rpm after the fix.",
    "Shelter temperature {temp} C at arrival.",
    "Took photos of the rack before and after, attached to the ticket.",
    "Customer informed. No further action needed.",
    "Spare part taken from van stock, please replenish.",
    "Firmware is {fw}. No upgrade needed today.",
    "Weatherproofing on outdoor connectors looked old; recommend a full check next visit.",
]

PII_NOTES = [
    "Called {other} on {phone} for a second opinion before swapping the part.",
    "Escalated to {other} ({email}), who approved the replacement.",
    "Send the report to {email} and copy {other}.",
    "Gate at {address} was locked, waited 20 minutes for the landlord.",
    "Remote check from the NOC at {ip} confirmed the alarm cleared. Contact {other}, {phone}.",
    "Night shift contact is {other}, mobile {phone}.",
]

# Secrets are rare (a few dozen notes), like in a real ticket system.
SECRET_NOTES = [
    "Logged into the controller from laptop {ip}; password: {password}",
    "SNMP community: {community} was still the default, changed it during the visit.",
    "Pulled the alarm history with api_key={apikey} from the NMS export tool.",
]


def sql_value(value: object) -> str:
    """Render a Python value as a SQLite literal."""
    if value is None:
        return "NULL"
    if isinstance(value, int | float):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def insert(table: str, row: dict[str, object]) -> str:
    """One INSERT statement."""
    cols = ", ".join(row)
    vals = ", ".join(sql_value(v) for v in row.values())
    return f"INSERT INTO {table} ({cols}) VALUES ({vals});"


def phone(rng: random.Random) -> str:
    """A fictional 555-01xx phone number in one of three formats."""
    area, line = rng.choice(["212", "312", "415", "617", "720"]), rng.randint(100, 199)
    return rng.choice([f"({area}) 555-0{line}", f"{area}-555-0{line}", f"+1 {area} 555 0{line}"])


def make_sites(rng: random.Random) -> list[dict[str, object]]:
    """60 fictional radio sites, SITE-0001..SITE-0060."""
    sites = []
    for i in range(1, 61):
        place = PLACES[(i - 1) % len(PLACES)]
        name = f"{place} {['North', 'South', 'Hill', 'Tower', 'Depot'][(i - 1) // 20 + (i % 2)]}"
        landlord = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        sites.append({
            "site_id": f"SITE-{i:04d}",
            "site_name": name,
            "region": REGIONS[i % len(REGIONS)],
            "street_address": f"{rng.randint(10, 9800)} {rng.choice(STREETS)} {rng.choice(STREET_TYPES)}",
            "city": place,
            "postal_code": f"{rng.randint(10000, 99999)}",
            "latitude": round(rng.uniform(39.0, 45.0), 5),
            "longitude": round(rng.uniform(-90.0, -75.0), 5),
            "landlord_contact": f"{landlord}, {phone(rng)}",
            "access_notes": rng.choice(["Key safe at gate, code 4471", "Call landlord before visit",
                                        "Escort required", "24/7 access"]),
            "lease_ref": f"L-{rng.randint(1000, 9999)}",
            "created_at": f"20{rng.randint(15, 22)}-0{rng.randint(1, 9)}-1{rng.randint(0, 9)}",
        })
    return sites


def serial(rng: random.Random) -> str:
    """NW- plus 8 upper-case letters or digits."""
    return "NW-" + "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))


def make_equipment(rng: random.Random) -> list[dict[str, object]]:
    """130 units across the sites. Unit 1 is Class 1's sample radio NW-7Q2K9P4M at SITE-0042."""
    units = []
    for i in range(1, 131):
        roll = rng.random()
        model = "RX-200" if roll < 0.55 else ("RX-300" if roll < 0.85 else "PX-50")
        site = rng.randint(1, 60)
        sn = serial(rng)
        if i == 1:
            model, site, sn = "RX-200", 42, "NW-7Q2K9P4M"
        fw = rng.choice(FIRMWARE[model])
        if i == 1:
            fw = "4.2.1"
        units.append({
            "equipment_id": i,
            "serial_number": sn,
            "model": model,
            "firmware_version": fw,
            "site_id": f"SITE-{site:04d}",
            "rack_position": f"R{rng.randint(1, 4)}-U{rng.randint(1, 40)}",
            "installed_on": f"20{rng.randint(18, 25)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "asset_tag": f"AT-{rng.randint(100000, 999999)}",
            "purchase_order": f"PO-{rng.randint(10000, 99999)}",
            "warranty_code": rng.choice(["W3", "W5", "NONE"]),
        })
    return units


def make_technicians(rng: random.Random) -> list[dict[str, object]]:
    """18 technicians with fictional names, phones and emails (personal data)."""
    techs = []
    for i in range(1, 19):
        first, last = FIRST_NAMES[i - 1], LAST_NAMES[(i * 7) % len(LAST_NAMES)]
        techs.append({
            "technician_id": f"TECH-{i:04d}",
            "full_name": f"{first} {last}",
            "phone": phone(rng),
            "email": f"{first.lower()}.{last.lower()}@northwind-fs.example",
            "employer": rng.choice(["Northwind Field Services", "Bluecrest Contractors"]),
            "home_base": rng.choice(PLACES),
            "hired_on": f"20{rng.randint(10, 24)}-{rng.randint(1, 12):02d}-01",
        })
    return techs


def fill_note(template: str, rng: random.Random, ctx: dict[str, object]) -> str:
    """Fill one note template with readings or planted personal data."""
    return template.format(
        fwd=rng.uniform(28, 41), refl=rng.uniform(0.3, 6), code=ctx["code"], n=rng.randint(2, 9),
        rpm1=rng.randint(2500, 4200), rpm2=rng.randint(2500, 4200), temp=rng.randint(22, 41),
        fw=ctx["fw"], other=ctx["other"], phone=ctx["other_phone"], email=ctx["other_email"],
        ip=f"10.{rng.randint(10, 99)}.{rng.randint(0, 255)}.{rng.randint(2, 254)}",
        password=rng.choice(["Nw!site2024", "rackAdmin#7", "summer2025", "Tower$42"]),
        community=rng.choice(["nwpublic", "public", "ops-ro-7731", "nwrs-mon"]),
        apikey="nwk_live_" + "".join(rng.choice("abcdef0123456789") for _ in range(24)),
        address=ctx["address"],
    )


def make_work_orders(rng, sites, units, techs):
    """300 work orders with ~900 notes and their parts. Returns (orders, notes, parts)."""
    site_by_id = {s["site_id"]: s for s in sites}
    orders, notes, parts = [], [], []
    start = datetime(2024, 1, 8, 7, 0)
    span_minutes = int((datetime(2026, 11, 20) - start).total_seconds() // 60)
    note_id = part_id = 1
    for wo_id in range(1001, 1301):
        planted = wo_id in PLANTED_GNSS_ARRESTOR_IDS
        if planted:
            scenario = PLANTED_GNSS
            unit = rng.choice([u for u in units if u["model"] == "RX-300"])
        else:
            unit = rng.choice(units)
            scenario = rng.choice([s for s in SCENARIOS if unit["model"] in s[0]])
        _, code, symptoms, cause, res_code, resolutions, scenario_parts = scenario
        tech = rng.choice(techs)
        other = rng.choice([t for t in techs if t is not tech])
        opened = start + timedelta(minutes=rng.randint(0, span_minutes))
        is_open = opened > datetime(2026, 11, 1) and rng.random() < 0.5
        closed = None if is_open else opened + timedelta(hours=rng.randint(2, 96))
        site = site_by_id[str(unit["site_id"])]
        orders.append({
            "work_order_id": wo_id,
            "ticket_ref": f"SR-{wo_id:06d}",
            "equipment_id": unit["equipment_id"],
            "site_id": unit["site_id"],
            "technician_id": tech["technician_id"],
            "opened_at": opened.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "closed_at": closed.strftime("%Y-%m-%dT%H:%M:%SZ") if closed else None,
            "status": "open" if is_open else "closed",
            "priority": {"VSWR_HIGH": "P2", "TEMP_HIGH": "P2"}.get(code, rng.choice(["P2", "P3", "P3", "P4"])),
            "symptom_code": code,
            "symptom_text": rng.choice(symptoms),
            "root_cause": None if is_open else cause,
            "resolution_code": None if is_open else res_code,
            "resolution_text": None if is_open else rng.choice(resolutions),
            "labor_minutes": None if is_open else rng.randint(30, 300),
            "billing_code": rng.choice(["BC-100", "BC-220", "BC-310"]),
            "cost_center": f"CC-{rng.randint(4000, 4999)}",
            "sla_tier": rng.choice(["GOLD", "SILVER", "BRONZE"]),
            "crm_case_ref": f"CRM-{rng.randint(1000000, 9999999)}",
            "customer_contact": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}, {phone(rng)}",
            "dispatch_notes": f"Site at {site['street_address']}, {site['city']}. {site['access_notes']}",
            "legacy_flags": rng.choice(["0x0000", "0x0004", "0x0010"]),
            "etl_batch_id": f"ETL-2026-{rng.randint(1, 52):02d}",
            "row_version": rng.randint(1, 6),
            "created_by": tech["email"].split("@")[0].replace(".", ""),
            "updated_by": "etl_service",
            "updated_at": (closed or opened).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        ctx = {
            "code": code, "fw": unit["firmware_version"], "other": other["full_name"],
            "other_phone": other["phone"], "other_email": other["email"],
            "address": f"{site['street_address']}, {site['city']}",
        }
        for n in range(rng.choice([1, 2, 3, 3, 3, 4, 4, 5])):
            roll = rng.random()
            if roll < 0.03:
                template = rng.choice(SECRET_NOTES)
            elif roll < 0.33:
                template = rng.choice(PII_NOTES)
            else:
                template = rng.choice(TECH_NOTES)
            body = fill_note(template, rng, ctx)
            if n == 0:
                body = f"Arrived on site. {body} - {tech['full_name']}"
            notes.append({
                "note_id": note_id,
                "work_order_id": wo_id,
                "author_technician_id": tech["technician_id"],
                "created_at": (opened + timedelta(minutes=40 * (n + 1))).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "body": body,
            })
            note_id += 1
        if not is_open:
            for part_number, description, qty, cost in scenario_parts:
                parts.append({
                    "part_use_id": part_id, "work_order_id": wo_id, "part_number": part_number,
                    "description": description, "quantity": qty, "unit_cost": cost,
                    "supplier_ref": f"SUP-{rng.randint(100, 999)}",
                })
                part_id += 1
    return orders, notes, parts


def main() -> None:
    """Generate the schema, the seed SQL and the SQLite file."""
    rng = random.Random(SEED)
    sites = make_sites(rng)
    units = make_equipment(rng)
    techs = make_technicians(rng)
    orders, notes, parts = make_work_orders(rng, sites, units, techs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "schema.sql").write_text(SCHEMA, encoding="utf-8")
    lines = ["-- Generated by data/scripts/make_legacy_db.py. Do not edit by hand.", "BEGIN;"]
    for table, rows in [("sites", sites), ("equipment", units), ("technicians", techs),
                        ("work_orders", orders), ("work_order_notes", notes), ("parts_used", parts)]:
        lines += [insert(table, row) for row in rows]
    lines.append("COMMIT;")
    seed = "\n".join(lines) + "\n"
    (OUT_DIR / "seed.sql").write_text(seed, encoding="utf-8")

    db_path = OUT_DIR / "service_history.sqlite"
    db_path.unlink(missing_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    conn.executescript(seed)
    conn.execute("VACUUM")
    conn.close()
    print(f"wrote data/legacy/: {len(sites)} sites, {len(units)} units, {len(techs)} technicians,")
    print(f"  {len(orders)} work orders, {len(notes)} notes, {len(parts)} parts rows")


if __name__ == "__main__":
    main()
