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
