# SkyTruth Live Hardware & Bill of Materials

SkyTruth Live is designed as an **indoor window-sill 1090 MHz ADS-B observatory** (receive only, zero transmission) that runs 24/7 on a Raspberry Pi 5 (or any existing laptop via USB) and fuses local radio frames with public ADS-B network feeds and FAA/NAV CANADA NOTAM notices.

## Parts List (Reference Designators)

| Ref | Part | Role | Approx. Cost |
| :--- | :--- | :--- | :---: |
| **U1** | Raspberry Pi 5 (4 GB) + Active Cooler | Runs `readsb` 1090 MHz decoder, SkyTruth Beta-binomial detector, NOTAM correlator, and static map publisher | ~C$110 |
| **U2** | FlightAware Pro Stick Plus (USB SDR) | Filtered + amplified 1090 MHz ADS-B receiver, receive only | ~C$45 |
| **A1** | 1090 MHz indoor/window dipole or collinear antenna | Vertically polarised 1090 MHz antenna suction-mounted high on a clear window | ~C$25 |
| **W1** | 1 m shielded USB-3 extension + short SMA coax | Keeps the SDR away from Pi 5 RF switching noise and routes neatly to the window glass | ~C$15 |
| **U3** | u-blox NEO-M9N GNSS USB board (optional) | Local roof/window GNSS baseline monitor that flags ground-level jamming near the receiver | ~C$85 |
| **A2** | Active GPS/GNSS ceramic puck antenna (optional) | Sits on the windowsill with clear sky view, at least 50 cm from the 1090 MHz antenna | ~C$20 |

**Minimum laptop/window setup (`U2 + A1 + W1` only):** ~C$85.
**Standalone 24/7 Pi 5 window observatory (`U1 + U2 + A1 + W1`):** ~C$195.
**Full build with local GNSS ground check (`+ U3 + A2`):** ~C$300.

> **Legal note:** SkyTruth Live is strictly **receive-only**. Never transmit on 1090 MHz or GNSS frequencies.
