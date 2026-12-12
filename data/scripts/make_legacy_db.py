"""Build the synthetic legacy service-history database in data/legacy/.

Run from the repo root:  python3 data/scripts/make_legacy_db.py
Uses only the Python standard library (sqlite3). A fixed random seed makes the output
the same every time.

Writes:
- data/legacy/schema.sql             the normalized legacy schema (6 tables, lots of columns)
- data/legacy/seed.sql               INSERT statements for every row
- data/legacy/service_history.sqlite schema.sql + seed.sql, ready to query

Planted for the Day 2 redaction lab (all fictional):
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

# Work orders the Day 2 golden set expects for the "what fixed it at other sites" question.
PLANTED_REF_ARRESTOR_IDS = (1037, 1094, 1158, 1203, 1266)

SCHEMA = """\
-- Legacy service-history database (Northwind Radio Systems field service, fictional).
-- Northwind runs MOTOTRBO SLR 5500 repeaters at its radio sites.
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
    serial_number    TEXT NOT NULL UNIQUE,      -- 524TQK0042 (made up)
    model            TEXT NOT NULL,             -- SLR5500
    model_number     TEXT NOT NULL,             -- MDR10QCGANQ1AN (UHF) | MDR10JCGANQ1AN (VHF)
    band             TEXT NOT NULL,             -- UHF | VHF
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
    symptom_code     TEXT NOT NULL,             -- FAN_FAIL, TX_POWER_LOW, ...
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
# Illustrative firmware labels (course data, not Motorola release numbers).
FIRMWARE = ["R02.06.00", "R02.07.00", "R02.07.00", "R02.08.00"]

# The two SLR 5500 models in the manual's model chart (1.9), with their band-specific kits.
MODELS = {
    "UHF": {"model_number": "MDR10QCGANQ1AN", "pa_kit": "PMTE4023", "modem_kit": "WAEE4501"},
    "VHF": {"model_number": "MDR10JCGANQ1AN", "pa_kit": "PMTD4012", "modem_kit": "WAED4531"},
}

# (symptom_code, symptom texts, root cause, resolution code, resolution texts, parts)
# Codes are the operator's own NMS alarm codes (course data), not RDAC alarm names.
# Part numbers in braces are filled from the unit's band; NW-... are Northwind stock codes.
SCENARIOS = [
    ("FAN_FAIL",
     ["Status LED solid amber, RDAC alarm log shows a fan alarm",
      "Loud bearing noise from the front fan grill, fan alarm in RDAC",
      "Fan alarm raised overnight, one of the three front fans not spinning"],
     "Worn fan bearings", "REPLACED_PART",
     ["Replaced the failed fan module: pressed the tab, rocked it out, refitted the new one "
      "until two snaps, fan cable on its jumper. Alarm cleared",
      "Swapped fan module 2; all three fans running, alarm cleared after 2 minutes"],
     [("NW-FAN-5K", "SLR 5000 front fan module (stock)", 1, 48.0)]),
    ("FAN_FAIL",
     ["Fan alarm right after the power supply FRU was swapped",
      "Fan alarm since the last site visit, one fan not turning"],
     "Fan cable not reconnected to its jumper cable after service", "ADJUSTED",
     ["Fan cable was off its jumper cable; reconnected it, alarm cleared within 30 s",
      "Fan bracket tab not engaged and cable loose; refitted until two snaps and reconnected"],
     []),
    ("PA_TEMP_HIGH",
     ["Status LED amber, PA temperature alarm in the afternoons",
      "Tx power rolling back on hot days, PA temperature alarm"],
     "Dust blocking the front fan grill and louvers", "CLEANED",
     ["Cleaned the fan grill and louvers with a cloth and mild detergent solution; "
      "PA temperature down 11 C",
      "Grill packed with dust; cleaned it, rollback stopped"],
     []),
    ("PA_TEMP_HIGH",
     ["Three repeaters in one cabinet, the middle one overheats",
      "PA temperature alarm only on the repeater stacked between two others"],
     "Repeaters stacked without two rack units of spacing", "ADJUSTED",
     ["Re-racked with 2U spacing between repeaters as the installation chapter says; "
      "temperatures back in range"],
     []),
    ("PA_TEMP_HIGH",
     ["PA temperature alarm, shelter very hot", "Several repeaters at the site rolled back power"],
     "Site HVAC failure", "ESCALATED",
     ["HVAC unit failed; raised a facilities ticket and placed a temporary fan in the shelter",
      "Reset the HVAC breaker; room temperature back to 24 C"],
     []),
    ("VSWR_HIGH",
     ["VSWR alarm after heavy rain, Tx power rolled back", "Reflected power high, Tx LED off"],
     "Water ingress at the antenna N-type connector", "REPLACED_PART",
     ["Dried and resealed the N-type connector with self-amalgamating tape; VSWR now 1.3:1",
      "Replaced the corroded jumper at the surge arrestor; VSWR 1.2:1"],
     [("NW-TAPE-SA", "Self-amalgamating tape roll", 1, 9.0)]),
    ("VSWR_HIGH",
     ["VSWR high right after a tower crew visit"],
     "Tx jumper loose at the surge arrestor", "ADJUSTED",
     ["N-type plug on the Tx jumper was hand-loose; tightened it, VSWR 1.25:1"],
     []),
    ("TX_POWER_LOW",
     ["Coverage dropped after the codeplug was rewritten",
      "Output 25 W instead of 50 W after reprogramming"],
     "Channel power reduced in the codeplug", "CONFIG",
     ["Set the channel power back to 50 W in CPS and wrote the codeplug; checked with a "
      "wattmeter through a 20 dB pad"],
     []),
    ("TX_POWER_LOW",
     ["Forward power dropping over several weeks, Status LED amber"],
     "Power amplifier FRU degraded", "REPLACED_PART",
     ["Replaced the PA FRU ({pa_kit}); forward power 49.6 W at the 50 W setting",
      "PA only gave 31 W; swapped the PA FRU ({pa_kit}), no field alignment needed"],
     [("{pa_kit}", "Power Amplifier Structure Kit/ FRU", 1, 1450.0)]),
    ("RX_NO_SIGNAL",
     ["Radios cannot access the repeater, Rx LEDs never light",
      "After the rack rework users get no talk-back, Rx A and Rx B stay off"],
     "Receive coax fitted on the REF BNC instead of the Rx BNC", "ADJUSTED",
     ["Receive coax was on the REF jack; moved it to the Rx BNC (Table 7-1); Rx LEDs green "
      "on the next call"],
     []),
    ("RX_NO_SIGNAL",
     ["Status LED red, receiver fault in the RDAC alarm log"],
     "Modem FRU receiver failure", "REPLACED_PART",
     ["Replaced the Modem FRU ({modem_kit}), then aligned the reference oscillator (10.3): "
      "within 40 Hz"],
     [("{modem_kit}", "SLR 5000 Series Modem Service Kit", 1, 1980.0)]),
    ("REF_LOSS",
     ["Reference LED off, the site uses an external 10 MHz reference"],
     "10 MHz reference cable loose at the REF jack", "ADJUSTED",
     ["BNC on the REF jack was not locked; reseated it, Reference LED solid green"],
     []),
    ("AC_FAIL",
     ["AC fail alarm during a mains outage, Status LED flashing green"],
     "Mains outage; repeater ran on battery revert", "NO_FAULT",
     ["Mains restored by the utility; repeater back on AC, Status LED solid green"],
     []),
    ("AC_FAIL",
     ["Repeater went off air two hours into a mains outage"],
     "Battery string weak, low voltage disconnect tripped", "ESCALATED",
     ["Battery string at 10.6 V under load; escalated to the power team for replacement"],
     []),
]

PLANTED_REF_ARRESTOR = (
    "REF_LOSS",
    ["REF_LOSS after a thunderstorm, Reference LED off, site reference receiver shows no GPS",
     "Lost the external 10 MHz reference after lightning nearby, Reference LED off"],
    "GPS surge arrestor on the site reference receiver failed after lightning", "REPLACED_PART",
    ["Replaced GPS surge arrestor NW-SA-GPS at the cable entry; reference receiver locked "
     "after 12 min, Reference LED solid green",
     "Surge arrestor open circuit; fitted new NW-SA-GPS, antenna current 38 mA, REF_LOSS cleared"],
    [("NW-SA-GPS", "GPS surge arrestor (site reference)", 1, 45.0)],
)

TECH_NOTES = [
    "Measured forward power {fwd:.1f} W, reflected {refl:.1f} W.",
    "Alarm cleared after the action above. Monitored for 30 minutes, no return.",
    "Checked the alarm history: {code} raised {n} times in the last 7 days.",
    "RDAC alarm log clear after the fix; Status LED solid green.",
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
    """A made-up Motorola-style serial: 3 digits, 3 letters, 4 digits (524TQK0042)."""
    letters = "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(3))
    return f"{rng.randint(100, 999)}{letters}{rng.randint(0, 9999):04d}"


def make_equipment(rng: random.Random) -> list[dict[str, object]]:
    """130 SLR 5500 repeaters across the sites. Unit 1 is Day 1's sample, 524TQK0042 at SITE-0042."""
    units = []
    for i in range(1, 131):
        roll = rng.random()
        band = "UHF" if roll < 0.7 else "VHF"
        site = rng.randint(1, 60)
        sn = serial(rng)
        if i == 1:
            band, site, sn = "UHF", 42, "524TQK0042"
        fw = rng.choice(FIRMWARE)
        if i == 1:
            fw = "R02.07.00"
        units.append({
            "equipment_id": i,
            "serial_number": sn,
            "model": "SLR5500",
            "model_number": MODELS[band]["model_number"],
            "band": band,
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
        fwd=rng.uniform(31, 50), refl=rng.uniform(0.3, 8), code=ctx["code"], n=rng.randint(2, 9),
        rpm1=rng.randint(2500, 4200), rpm2=rng.randint(2500, 4200), temp=rng.randint(22, 41),
        fw=ctx["fw"], other=ctx["other"], phone=ctx["other_phone"], email=ctx["other_email"],
        ip=f"10.{rng.randint(10, 99)}.{rng.randint(0, 255)}.{rng.randint(2, 254)}",
        password=rng.choice(["Nw!site2024", "rackAdmin#7", "summer2025", "Tower$42"]),
        community=rng.choice(["nwpublic", "public", "ops-ro-7731", "nwrs-mon"]),
        apikey="fdx_live_" + "".join(rng.choice("abcdef0123456789") for _ in range(24)),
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
        planted = wo_id in PLANTED_REF_ARRESTOR_IDS
        if planted:
            scenario = PLANTED_REF_ARRESTOR
        else:
            scenario = rng.choice(SCENARIOS)
        unit = rng.choice(units)
        code, symptoms, cause, res_code, resolutions, scenario_parts = scenario
        kits = MODELS[str(unit["band"])]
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
            "priority": {"VSWR_HIGH": "P2", "PA_TEMP_HIGH": "P2", "RX_NO_SIGNAL": "P1"}.get(code, rng.choice(["P2", "P3", "P3", "P4"])),
            "symptom_code": code,
            "symptom_text": rng.choice(symptoms),
            "root_cause": None if is_open else cause,
            "resolution_code": None if is_open else res_code,
            "resolution_text": None if is_open else rng.choice(resolutions).format(**kits),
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
                    "part_use_id": part_id, "work_order_id": wo_id, "part_number": part_number.format(**kits),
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
