---
doc_id: slr5500-bsim-aa
title: MOTOTRBO SLR 5000 Series Repeater Basic Service and Installation Manual (excerpts)
model: SLR5500
version: MN001437A01-AA
published: 2015-03-01
source: manual
publisher: Motorola Solutions
excerpt_of: MN001437A01-AA, Initial Release, March 2015
---


# 1. SLR 5000 Series Repeater

## 1.2 Description

The Motorola SLR 5000 Series Repeater provides a modular, flexible analog and digital
station. It can be configured as a stand-alone repeater or as a repeater connected to a
back-end network, as in IP Site Connect mode. As a repeater, it listens on one uplink
frequency and re-transmits on a downlink frequency, providing the RF interface to the
field subscribers.

When configured for digital operation, the repeater operates in TDMA mode, which divides
one channel into two virtual channels using time slots, so the user capacity is doubled.

The SLR 5000 series uses the field replaceable unit (FRU) concept of field repair to
maximize system uptime. The base model FRUs are:

- Modem FRU
- Power Amplifier FRU
- Power Supply FRU
- Front Panel FRU

## 1.3 Operating features

Standard features of an SLR 5000 series model include:

- MOTOTRBO Conventional Operation (2-Slot TDMA, 4FSK Modulation) and Analog Conventional
  Operation (FM)
- Continuous Duty Cycle Operation over -30 °C to +60 °C
- Female N-type Antenna Connector (Tx) and Female BNC Antenna Connector (Rx)
- Ethernet Port (Network) and front mounted USB Port (Service)
- 12 configurable GPIO ports (Digital), 4 configurable GPI ports and 2 configurable GPO
  ports (Analog)
- Power for third party controllers (1 Amp)
- 1.5 PPM Frequency Stability (Temperature AND 1-Year Aging) (VHF and UHF)
- External Reference Capability
- Switching Power Supply operates from 85 – 264 VAC (47 – 63 Hz)
- Multi-Power Source configurable (AC, DC, or AC with Battery Revert)
- Integrated 3 A battery charger
- Station Diagnostic Tests – Fixed Set of Tests run upon Start-up
- Physical Dimensions: 1.75" H x 19" W x 14.6" D (44 x 483 x 370 mm) 1RU
- Weight: 19 pounds (8.62 kg) excluding cabinet or other peripheral equipment

## 1.4 Frequency ranges and power levels

| Frequency Band | Bandwidth | Power Level |
| --- | --- | --- |
| VHF | 136 – 174 MHz | 1 – 50 W |
| UHF | 400 – 470 MHz | 1 – 50 W |

## 1.5 Specifications

Table 1-2, SLR 5000 Series Repeater General Specifications (All Bands):

| Parameter | Specifications |
| --- | --- |
| Number of Channels | 64 |
| Frequency Generation | Synthesized |
| Input Voltage AC | 100 – 240 VAC (47–63 Hz) |
| Input Voltage DC | 11.0 – 14.4 VDC |
| Power Supply Type | Switching |
| Station Weight | 19 lbs (8.62 kg) |
| Temperature Range | -30 °C to +60 °C (-22 °F to +140 °F) |
| Humidity Range | RH of 95%, non-condensing at 50 °C (122 °F) |
| Antenna Connectors | Tx: N-Type, Rx: BNC |
| Modes of Operation | Half-Duplex/ Duplex |
| Rack Unit | 1 |

Table 1-3, SLR 5000 Series Repeater Specifications (selected rows):

| Parameter | VHF | UHF |
| --- | --- | --- |
| Standby current (AC Line 117 V / 220 V) | 0.18 A / 0.25 A | 0.18 A / 0.25 A |
| 50 W Transmit at Rated Power (AC Line 117 V / 220 V) | 1.5 A / 0.9 A | 1.5 A / 0.9 A |
| Standby (13.6 VDC) | 0.73 A | 0.73 A |
| 50 W Transmit at Rated Power (13.6 VDC) | 9.5 A | 9.5 A |
| Internal Frequency Stability | 0.5 PPM (temperature) | 0.5 PPM (temperature) |
| Electronic Bandwidth | 136 – 174 MHz | 400 – 470 MHz |
| Receiver Sensitivity (12 dB SINAD) | 0.3 uV | 0.3 uV |
| Receiver Sensitivity (5% BER) | 0.3 uV | 0.3 uV |
| Rated Output Power (Continuous Duty) | 1 – 50 W | 1 – 50 W |
| Intermodulation Attenuation | 40 dB | 40 dB |
| FCC Identifier | ABZ99FT3094 | ABZ99FT4096 |

Input power figures are typical with battery charging disabled and nominal VSWR
conditions (VSWR < 1.5:1).

## 1.6 Theory of operation

The repeater acquires inbound signals through its external receive (Rx) antenna, then
amplifies, filters and demodulates them into data or voice packets. The data is forwarded
to the repeater's transmitter and/or delivered through a wired interface to networked
repeaters, consoles or other infrastructure.

The repeater consists of a Modem, Power Amplifier (PA), Front Panel and Power Supply (PS).
These modules are the field replaceable units (FRU).

- **Modem.** Holds the Receiver, Exciter and Station Control subsystems. The Receiver and
  Exciter have self-contained calibration (no field tuning is needed). The Station Control
  subsystem runs the repeater software, provides the USB port for the Customer Programming
  Software (CPS), the Tuner application and Repeater Diagnostic and Control (RDAC), the
  Ethernet port for IP site connectivity and remote RDAC, and the configuration and fault
  management of all subsystems including the PS and PA. It also generates the internal
  station reference.
- **PA.** Amplifies the intermediate level RF signal from the Modem (about +36 dBm) and
  delivers it to the transmitter antenna port. It also provides harmonic attenuation,
  VSWR detection, RF power control, meters for diagnostics, and power rollback for
  temperature, VSWR and voltage. No field alignment is needed for the PA.
- **Front Panel.** LED indications for the status of the repeater, and a USB service port
  for configuration and alignment.
- **PS.** Provides DC power to the Modem, PA and Front Panel, and auxiliary power (nominal
  13.6 VDC) to third party controllers. It operates in three input modes: AC Input Only,
  DC Input Only, and AC with Battery Revert. It also provides AC Failure detect signaling to
  the Modem, output over-current protection and an integrated 2 stage 3 amp battery charger.

## 1.7 Basic repeater level troubleshooting – RDAC and LEDs

Diagnostic tests are available for the Modem, PA and Power Supply modules. If a problem
occurs during station operation, it is logged as an alarm that is read with the Repeater
Diagnostic and Control application (RDAC). The station maintains an Alarm Log with the
name of each alarm since the last power up; the alarm messages help identify the FRU that
failed and the fault condition. The operator can evaluate the problem locally or remotely.

After booting up the repeater, the 7 LEDs (Power/ Status, Tx Slot 1, Tx Slot 2, Rx Slot 1,
Rx Slot 2, Network, and Reference) flash in unison.

Table 1-5, SLR 5000 Series Front Panel LED Definitions:

| LED | Color | State | Status Indication |
| --- | --- | --- | --- |
| Power/Status | Off | Off | Off |
| Power/Status | Green | Flashing | Operating Normally, with DC power |
| Power/Status | Green | Solid | Operating Normally, with AC power |
| Power/Status | Red | Flashing | Repeater is Disabled (by customer) |
| Power/Status | Red | Solid | Not Operational – Major Alarm |
| Power/Status | Amber | Flashing | Check Alarm Log – Alarm occurred and cleared but remains latched (configurable) |
| Power/Status | Amber | Solid | Repeater Operational – Minor Alarm |
| Tx A / Tx B | Off | Off | Transmitter is not transmitting |
| Tx A / Tx B | Green | Solid | Tx slot or Analog (at desired power) |
| Tx A / Tx B | Amber* | Solid | Tx slot or Analog (at less than desired power) |
| Tx A / Tx B | Red* | Solid | Tx Fail |
| Tx A / Tx B | Red* | Flashing | Tx Inhibit |
| Rx A / Rx B | Off | Off | No receive carrier detected |
| Rx A / Rx B | Green | Solid | Rx slot or Analog (qualifier met) |
| Rx A / Rx B | Amber* | Solid | Rx slot or Analog (non-qualified) |
| Ethernet/ Network Connectivity | Off | Off | No Ethernet connection |
| Ethernet/ Network Connectivity | Green | Solid | Connectivity/ Linked |
| Ethernet/ Network Connectivity | Green | Flashing | Attempting to connect to the system |
| Reference | Off | Off | No External Reference is present |
| Reference | Green | Solid | Locked to External Reference (1 pps, 5 MHz, 10 MHz) |

(*) Not supported in initial release. All LEDs flashing in unison indicate the repeater
is booting up.

The RDAC application is needed when the Status LED is red (solid or flashing). This
status indicates a minor or major alarm. RDAC identifies the specific alarm and the
probable diagnosis, to help find the FRU at fault.

## 1.9 Model chart

SLR 5500, VHF, 136 – 174 MHz: model **MDR10JCGANQ1AN** (136 – 174 MHz, 1 – 50 W, SLR 5500
Repeater).

| Item | Description |
| --- | --- |
| WAED4531_ | SLR 5000 Series Modem Service Kit |
| PMTD4012_S | Power Amplifier Structure Kit/ FRU |
| PMPN4026_S | Power Supply Structure Kit/ FRU |
| PMLN6490_S | Front Panel Board Structure Kit/ FRU |
| MN001442A01 | Quick Start Guide |

SLR 5500, UHF, 400 – 470 MHz: model **MDR10QCGANQ1AN** (400 – 470 MHz, 1 – 50 W, SLR 5500
Repeater).

| Item | Description |
| --- | --- |
| WAEE4501_ | SLR 5000 Series Modem Service Kit |
| PMTE4023_S | Power Amplifier Structure Kit/ FRU |
| PMPN4026_S | Power Supply Structure Kit/ FRU |
| PMLN6490_S | Front Panel Board Structure Kit/ FRU |
| MN001442A01 | Quick Start Guide |

The model number is read position by position: region (MD = Europe/Middle East/Africa/
Australia, AZ = Asia, LA = Latin America, AA = North America), R = Repeater, 10 = SLR
5000, band (J = 136–174 MHz, Q = 400–470 MHz), power level (C = 1–50 Watt), G = LED front
panel, then performance, add-on boards, preselector, package and version.

# 5. SLR 5000 Series Power Supply

## 5.1 General description

The power supply, with front-to-rear airflow, operates from either an AC or DC input and
provides the DC operating voltage for the repeater. It also provides an integrated battery
charger for a negatively grounded 12 VDC (nominal) battery system. Features:

- Power Factor Correction (PFC), Over-Voltage Protection (OVP), Over-Current Protection
  (OCP) and Reverse Polarity Protection.
- Configurable Battery Charger Voltage and configurable Low Voltage Disconnect (LVD).
- Configurable Power Source Preference: when both AC and DC sources are present, select
  which one the repeater uses.
- **Battery Revert**: if the AC source is interrupted, the power supply transfers to a DC
  source until AC is restored, for uninterrupted service as long as DC power lasts.

A user supplied external 12 V (nominal) battery system is required for battery backup.
The power supply cooling fan is replaceable and external to the power supply itself (see
11.5.2.4 and 11.6.1.6).

## 5.2 Specifications

| Parameter | Value or Range |
| --- | --- |
| Input Voltage Range (AC) | 100 – 240 VAC |
| Input Frequency Range | 47–63 Hz |
| Steady State Output Voltage | 13.6 ± 0.25 VDC |
| Output Current (Max) | 23 A (excluding charger current) |
| Output Ripple | 30 mVp-p @ 25 °C (77 °F) |

# 7. SLR 5000 Series Back Panel

## 7.1 Connector type and primary function

The back panel is the electrical interface between the repeater and the user's system: RF
peripheral equipment, power, system controllers, LANs and maintenance equipment. Table 7-1
lists the connectors by location, left to right as seen from the rear.

| Location | Connector Type | Function(s) |
| --- | --- | --- |
| 1 | C14 (IEC 60320) | AC Power Inlet and Repeater Power Switch |
| 2 | Molex 42818-0212 | DC Power Inlet and DC Charger Outlet |
| 3 | Option Dependent | Option 1 (GNSS): not supported at this time (no connection) |
| 4 | Option Dependent | Option 2 (WLAN): not supported at this time (no connection) |
| 5 | Type A Socket | USB: not supported at this time |
| 6 | RJ-45 – Jack | Ethernet 2: not supported at this time |
| 7 | RJ-45 – Jack | Ethernet 1 |
| 8 | DB25 – Female | Aux: Rx Audio, Tx Audio, PTT, COR, Accessory Power, 1 PPS, and GPIO |
| 9 | BNC – Female | Receiver RF (Rx) |
| 10 | BNC – Female | Frequency Reference Input (REF) |
| 11 | T30 TORX Screw | Bonding Ground Connection |
| 12 | N-Type – Female | Transmitter RF (Tx) |

## 7.2.1 AC power inlet

The AC power inlet is a C14 socket (IEC 60320) and accepts C13 power cords. Pin 1 Earth,
pin 2 Line, pin 3 Neutral: 100 – 240 VAC (Line to Neutral), 4 A (max). The repeater power
switch next to it has ON (fully powered) and STANDBY positions.

## 7.2.2 DC power inlet / DC charger outlet

A Molex 42818-0212 panel mount receptacle for Molex 42816-0212 plugs. Pin 1 Positive,
pin 2 Negative: 11 – 14.4 VDC, 17 A (max).

## 7.2.6 Ethernet 1

Fully compliant with IEEE 802.3 and 802.3u. Supports 10Base-T and 100Base-Tx rates, full
and half duplex and flow control. Pins 1/2 Tx+/Tx-, pins 3/6 Rx+/Rx-, pins 4, 5, 7, 8
unused. Ethernet 1 carries IP Site Connect traffic and remote RDAC.

## 7.2.8 Auxiliary (Aux) connector pinout

The Aux connector supports the analog interface to the repeater: audio, station control,
station indicators, accessory power, and timing. Table 7-7:

| Pin | Assignment | Type | Signal Characteristics |
| --- | --- | --- | --- |
| 1 | Tx Audio 1 | Audio | Transmit Audio: nominal input 80 mVrms for 60% deviation with scaling factor 100%. 600 Ω input impedance. |
| 2 | GPIO 1 | Digital | Output Logic Low 0.5 VDC max; Output High open collector with 10 k pull-up to 5 V; Input Low 0 – 0.8 VDC; Input High 3.0 – 14 VDC |
| 3 | Rx Audio 2* | Audio | Receiver Audio: nominal output 330 mVrms (into 50 k Ohm) with 60% deviation receive signal. 1000 Ω output impedance. |
| 4 | GPIO 2 | Digital | Output Logic Low 0.5 VDC max; Output High open collector with 10 k pull-up to 5 V; Input Low 0 – 0.8 VDC; Input High 3.0 – 14 VDC |
| 5 | GPIO 10 / Analog Input 2* | Digital | Digital levels as GPIO 1; Analog 0 – 5 VDC |
| 6 | GPIO 9 / Analog Input 1* | Digital | Digital levels as GPIO 1; Analog 0 – 5 VDC |
| 7 | Rx Audio 1 | Audio | Receiver Audio: nominal output 330 mVrms (into 50 k Ohm) with 60% deviation receive signal. 1000 Ω output impedance. |
| 8 | GPIO 6 | Digital | Digital levels as GPIO 1 |
| 9 | Ground | Ground | |
| 10 | GPIO 7 / Analog RSSI Out* | Digital or Analog | Digital levels as GPIO 1. Analog RSSI: typically 0.5 VDC for -120 dBm to 2.7 VDC for -60 dBm carrier, about 50 mV/dBm |
| 11 | GPIO 11 / Analog Input 3* | Digital or Analog | Digital levels as GPIO 1; Analog 0 – 5 VDC |
| 12 | GPIO 12 / Analog Input 4* | Digital or Analog | Digital levels as GPIO 1; Analog 0 – 5 VDC |
| 13 | Tx Data | Digital or Analog | Transmit Data/ PL/ DPL: nominal input 80 mVrms for 20% deviation with scaling factor 100%. 600 Ω input impedance. |
| 14 | 1 PPS In/ Out* | Digital | Digital levels as GPIO 1 |
| 15 | GPIO 3 | Digital | Digital levels as GPIO 1 |
| 16 | Ground | Ground | |
| 17 | Ground | Ground | |
| 18 | Ground | Ground | |
| 19 | Ground | Ground | |
| 20 | Fused B+ | Power | 13.6 VDC when the repeater is sourced by AC; 11 – 14.4 VDC when sourced by DC. 1 A (max). |
| 21 | GPIO 8 / Analog Output 2* | Digital or Analog | Digital levels as GPIO 1; Analog 0 – 5 VDC |
| 22 | Tx Audio 1 | Audio | Transmit Audio: nominal input 80 mVrms for 60% deviation with scaling factor 100%. 600 Ω input. |
| 23 | GPIO 4 | Digital | Digital levels as GPIO 1 |
| 24 | GPIO 5 | Digital | Digital levels as GPIO 1 |
| 25 | Tx Audio 2* | Audio | Transmit Audio: nominal input 80 mVrms for 60% deviation with scaling factor 100%. 600 Ω input. |

(*) Not supported in initial release.

## 7.2.9 Frequency reference

The Frequency Reference port (REF) is a BNC (female) connector. External frequency
reference signals accepted for normal operation:

| Frequency (MHz) | Waveform | Level (Vpp) | Impedance (Ω) | Note |
| --- | --- | --- | --- | --- |
| 5 | Sine | 1.5 – 5.3 | 100 k | AC Coupled |
| 5 | Square | 1.5 – 5.3 | 100 k | AC Coupled |
| 10 | Sine | 1.5 – 5.3 | 100 k | AC Coupled |
| 10 | Square | 1.5 – 5.3 | 100 k | AC Coupled |

Square wave duty cycle range is 45 – 50%. The impedance is that of the repeater's
reference port. The REF port is an input for a reference signal only; it is not an
antenna port.

## 7.2.10 Receiver RF

The Receiver RF port (Rx) is a BNC (female) connector. The coax from the receive antenna
system connects here.

## 7.2.11 Transmitter RF

The Transmitter RF port (Tx) is an N-Type (female) connector. The coax to the transmit
antenna system connects here.

## 7.2.12 Bonding ground connection

The repeater Bonding Ground Connection is an M6 x 1 x 3 mm screw (T30 Torx).

# 10. SLR 5000 Series Programming and Tuning

## 10.3 Reference oscillator alignment

This alignment adjusts the reference oscillator of the repeater. Do it as maintenance
schedules and regulations require, or if the Modem FRU has been replaced.

1. Connect the repeater's transmitter antenna port to the Communication Analyzer.
2. Power the repeater from either an AC or DC source.
3. Click "Read" in the Tuner to read the repeater's tuning softpot values.
4. Select "Ref Oscillator" under the TX menu in the tree view.
5. Configure the current operating frequency into the Communications Analyzer.
6. Click "PTT Toggle" to key up the repeater.
7. Adjust the working softpot value until the frequency is within the performance
   specification (+/- 40 Hz for UHF and VHF) from the frequency point.
8. Click "PTT Toggle" to de-key the repeater.
9. Click "Write" to save the tuned softpot value into the repeater codeplug.

The Tuner runs on a Windows PC connected to the front panel USB port with a standard
Type "A" to Type "B" USB cable; a 20 dB pad and a wattmeter sit between the Tx port and
the service monitor.

# 11. SLR 5000 Series Maintenance and Disassembly/Reassembly

## 11.2 Routine maintenance

The repeater operates under software control and needs minimal routine maintenance.
Virtually all operating parameters are monitored and self-corrected by the Modem and its
firmware. Provided the equipment is installed in an area that meets the environmental
requirements, the only routine maintenance task required is the calibration of the
repeater reference oscillator circuit (10.3).

## 11.3 Preventive maintenance

Periodic visual inspection and cleaning is recommended.

- **Inspection.** Check that the external surfaces are clean and that all external controls
  and connections are in order. Inspecting the interior circuitry is not recommended.
- **Cleaning.** Clean smudges and grime from the exterior enclosure with a soft,
  non-abrasive cloth moistened in a 0.5% solution of mild dishwashing detergent and water.
  Rinse with a second cloth moistened in clean water, and clean dirt or debris from the
  fan grill and louvers on the front side. Clean the repeater with a soft dry cloth while
  it is in service.
- The only factory recommended liquid for cleaning circuit boards is isopropyl alcohol
  (100% by volume). Do not use high-pressure air to hasten drying. Do not apply isopropyl
  alcohol to the top cover and enclosure.

## 11.4 Safe handling of CMOS and LDMOS devices

CMOS and LDMOS devices in the station are susceptible to damage by electrostatic or high
voltage charges. Damage can be latent, so failures can occur weeks or months later. Use
handling precautions during disassembly, troubleshooting and repair, especially in low
humidity.

## 11.5.2.4 Fan disassembly

1. Press the tab below the fan module until it disengages.
2. Rock the fan module up and away from the frame and remove.
3. Repeat the steps above for the remaining two fan modules.

## 11.6.1.6 Fan installation

1. Orient the fan module so that the cables are out at the lower left.
2. Rest the bottom tab of the mounting bracket onto the main frame opening with proper
   orientation.
3. Push the fan assembly towards the main frame until both tabs are fully snapped and
   engaged. Two audible snaps should be heard.
4. Repeat the steps above for the remaining two fans.
5. Connect the three fan cables to their corresponding jumper cables.

For each fan, look inside the fan shroud to make sure both the top and bottom mounting
bracket tabs are fully engaged with the teeth of the base frame.

## 11.9 Torque charts

Torque all screws to the recommended value when assembling the repeater. Table 11-2:

| Driver Type | N-m (± 0.1) | in-lb (± 1) | kg-cm (± 1.2) |
| --- | --- | --- | --- |
| Torx T10 (Front Housing/Panel) | 1.1 | 10 | 11.5 |
| Torx T10 (Protective Covers) | 1.3 | 12 | 13.8 |
| Torx T10 (Power Inserts) | 0.7 | 6.5 | 7.5 |
| Torx T20 | 1.7 | 15 | 17.3 |
| Torx T30 | 2.3 | 20 | 23.0 |
| ¾ Inch (19 mm) Hex Nut Driver | 2.3 | 20 | 23.0 |
| 16 mm Hex Nut Driver | 1.7 | 15 | 17.3 |

Do not over torque the power screws (T10, 6.5 in-lb) from the Power Supply Module into the
PA and Modem boards: damage may occur. Observe the correct polarity of the modem power
supply connection.

# 12. SLR 5000 Series Installation

## 12.1.4 AC and DC input power requirements

The switching power supply operates from 100 – 240 VAC at 47 – 63 Hz. A standard 3-prong
line cord is supplied; use a standard 3-wire grounded outlet that can supply a maximum of
500 VA. For a nominal 110/ 120 VAC input the source must supply 5 A (minimum); per R56 the
circuit and breaker feeding the repeater should be no less than 15 A.

The DC source operates from 11 VDC to 14.4 VDC (17 A max). It must be located in the same
building as the repeater and meet the requirements of a SELV circuit.

## 12.1.4.3 Ground connection

The repeater has a ground screw on the back panel (location 11 in Table 7-1). Connect the
ground screw to the site ground point. The wire used for this connection must be 8 AWG
minimum.

Mounting only ONE REPEATER PER CABINET is recommended: more than one degrades the thermal
specifications at high ambient temperatures. Make sure the repeater ambient temperature
does not exceed +60 °C (+140 °F). Without cabinet fans, up to three repeaters can be
mounted in a 76.2 cm (30 in) or larger cabinet with two rack units of spacing between
each, for a thermal specification of -30 °C to +40 °C.

## 12.1.6 Site grounding and lightning protection

Ground and lightning protection is one of the most important considerations at a
communications site. RF transmission cables and AC and DC power lines must all be
protected to prevent lightning energy from entering the site. All antenna cables and AC
and DC power cabling should be properly grounded and lightning protected. Failure to
provide proper lightning protection may result in permanent damage to the repeater.
Motorola recommends the Quality Standards Fixed Network Equipment Installation Manual R56.

## 12.3.1.5 RF antenna connections

The transmit and receive antenna RF connections use two separate connectors. Coax cables
from the receive and transmit antennas must be connected to their respective connectors:
transmit to the N-type Tx connector, receive to the BNC Rx connector (Table 7-1).

## 12.4 Post installation checklist

After the repeater has been mechanically installed and all electrical connections made,
turn ON the circuit breaker for the AC outlet that supplies the Power Supply Module.

Operation can be verified by observing the state of the 7 LEDs on the front panel and by
exercising radio operation. After power-on (or a reset) the 7 LEDs light for about one
second to show they work, go off for one second, then indicate the operational status of
the repeater (Table 1-5). Then back up the repeater's codeplug data with the Customer
Programming Software (CPS).

## 12.5.1 General bonding and grounding requirements

Cabinets and racks include a rack grounding bar. Equipment added to the cabinet or rack
should be attached to the grounding bar using solid or stranded 6 AWG copper wires. See
the Motorola R56 manual for proper bonding and grounding at a site.
