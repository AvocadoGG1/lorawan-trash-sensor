# Pilot location and LoRaWAN coverage (#3)

[All procedures](README.md) · [Issue #3](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/3)

**Goal:** a recommended mount position and network for the pilot, with measurements and packet evidence, or the specific blocker to solve next.

## What the repository already says

- The site is the shared trash containers at an apartment complex ([README](../../README.md#about-the-project)).
- The waste hauler refused anything inside or attached to its containers (2026-11-02). The sensor must mount outside them. The candidate mount is a light pole above the bin enclosure ([HANDOFF.md](../../HANDOFF.md#the-task)).
- The Things Network has no coverage at the site. The network is undecided: Helium or a team-operated gateway. Do not present either as chosen until this test is done.
- The kit prototype guide plans a team gateway on a nearby roof, registered on The Things Network ([kit README](../../firmware/TrashSensorHeltec/README.md)). It is listed there as still needed.
- The firmware uses US915 sub-band 2 (`US915_SUBBAND_MASK` in the rev A sketch; FSB 2 in the kit sketch).
- The decision criteria are in the [pilot review](../pilot-review.md#3-mount-and-gateway-coverage).

The repository has no address, coordinates, photos of the site or packet logs. **Keep it that way:** record the address, the property contact and the permission in a private note, and write only "approved on <date> by the property manager" or "not yet approved" in the issue.

## Equipment

- Tape measure and a laser distance meter, camera, notebook
- Ladder or pole access only if the property allows it. Do not climb or attach anything without permission.
- A LoRaWAN device that works now: the kit's CubeCell AB02S running [`TrashSensorHeltec`](../../firmware/TrashSensorHeltec/README.md) is enough. Use a rev A sensor once one exists.
- Accounts on each candidate network: a Helium LNS (for example a Helium-connected ChirpStack) with credit, and The Things Stack for a team gateway. See [network setup](../network-setup.md).
- A laptop running the listener with a database, so packets are saved: `python server/ttn_listener.py --source <ttn|chirpstack|helium> --db site.db`. See [Seeing the data](../data-listener.md).
- A phone with the Helium coverage map open ([Helium IoT coverage](https://www.helium.com/iot))

## Part A: site and mount

1. Get permission for the visit. Ask the property manager which attachment methods are allowed (hose clamps on the pole, screws into a wall) and who may service the unit.
2. At each candidate position, measure and photograph:
   - pole diameter or shape, or the wall material
   - the planned mount height above the ground
   - distance straight down from the planned probe position to each bin's rim, to the bottom of an empty bin, and to the closed lid
   - how far the lid swings and whether it, or a truck arm, can hit the sensor
   - whether the probe sees into the bin with the lid open, with nothing in the beam (60° wide, so a 30° half-angle cone)
   - how a person reaches the box to open the lid for charging
   - sun exposure through the day, for [#14](sun-temperature.md)
3. Note anything the property manager rules out.

## Part B: coverage

1. Shortlist from the coverage map: note the nearest Helium hotspots shown and their distance. A map is not evidence; only packets are.
2. If a team gateway is an option, record where it would go, how it gets power and internet, and whether that is allowed.
3. Hold the device at the planned mount position and height, antenna vertical, in the same housing if you have one. Bins and lids should be as they normally are.
4. Join the network. Record whether the join succeeded and how many attempts it took. Power-cycle and join a second time.
5. Send a downlink on port 3 to set the minimum 5-minute interval: `python server/downlink.py interval 5`. Confirm arrival in the serial log (`downlink port 3: accepted`), the port 7 settings report (check `interval_in_use_min`), or the next uplink spacing.
6. Collect at least 20 uplinks. Record the frame counters, RSSI, SNR, data rate and which gateways or hotspots heard each one. Note the firmware's US915 airtime floor clamps the actual spacing by data rate (**20 min at DR0, 10 min at DR1, 6 min at DR2, 5 min at DR3+**), so 20 uplinks take about 1.7 h at DR3+, 2 h at DR2, 3.3 h at DR1, or 6.7 h at DR0.
7. Set the interval back: `python server/downlink.py interval 15`.
8. Repeat on another day or at another time of day. Repeat for each candidate network.
9. Summarize the saved packets (add `--dr <0-4>` if the link stayed below DR3 so the airtime floor is applied):
   ```sh
   python tools/bench_log.py pilot site.db --interval 5
   ```

## Pass criteria for a network path (proposed in the pilot review)

| Check | Pass |
|---|---|
| Join | Two successful joins |
| Uplinks | At least 19 of 20 received, on more than one visit |
| Downlink | At least one downlink confirmed |
| Signal | Record RSSI and SNR for later comparison. No threshold is set yet. |

Recommend Helium if it meets the criteria reliably with a supported LNS export. Recommend the team gateway if Helium misses and the team gateway passes with an approved site, power and internet.

## Results

```
Date(s) / tester / commit:
Device and firmware:              Antenna:
Permission status (no names or address):
```

| Mount candidate | Pole/wall | Height m | To rim mm | To empty bottom mm | To closed lid mm | Beam clear? | Service access | Allowed? |
|---|---|---|---|---|---|---|---|---|
| A | | | | | | | | |
| B | | | | | | | | |

| Network | Visit | Joins | Uplinks received / sent | Best RSSI / SNR | Data rate | Downlink OK | Gateways or hotspots | Pass / fail |
|---|---|---|---|---|---|---|---|---|
| Helium | 1 | | | | | | | |
| Helium | 2 | | | | | | | |
| Team gateway | 1 | | | | | | | |
| Team gateway | 2 | | | | | | | |

**Recommendation:** mount ______, network ______. **Open dependencies:** ______
