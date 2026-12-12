# SLR 5500 rear-panel wiring (approved excerpt)

Source: slr5500-wiring · Version: 1.0 · Section: Northwind site standard, rear panel

How an SLR 5500 is cabled at a Northwind site, one row per rear-panel port. The connector
types come from the Basic Service and Installation Manual (MN001437A01-AA, Table 7-1 and
12.3.1.5); the "nothing" rows are Northwind's own site policy. Each row is something a
technician can check in a photo of the rear panel: is the right kind of cable plugged into
this port, or is the port empty as it should be? Course data: the policy is made up.

| Port | Must have | Cable |
| --- | --- | --- |
| Tx | cable | transmit coax (LMR-400) with an N-type plug, to the transmit surge arrestor |
| Rx | cable | receive coax (RG-58) with a BNC plug, to the receive surge arrestor |
| REF | nothing | no external reference at Northwind sites: leave the REF jack open |
| AUX | nothing | no third-party controller at Northwind sites |
| Ethernet 1 | cable | site LAN, blue patch cable with an RJ-45 plug |
| Ethernet 2 | nothing | Ethernet 2 is not used (not supported at this time, MN001437A01-AA 7.2.7) |
| AC | cable | C13 power cord to a grounded outlet |

A photo shows whether a cable is plugged into a port. It can't show where the far end
goes (the cables leave the photo into the cable manager), whether a connector is tight, or
whether the signal is good: check those on site (12.4 Post installation checklist).
