# Changelog

## 0.5.0

First XPENG release, forked from
[johnbr/ha-tesla-drive-tracker](https://github.com/johnbr/ha-tesla-drive-tracker).

- Follow an XPENG car from the [Xpengtk](https://github.com/xpengtoolkit/xpengtoolkit)
  integration: position, speed, heading, gear, vehicle mode, battery, charging
  state and odometer.
- Draw the live route from a GPSLogger phone tracker, which reports far more
  often than the car's cloud pushes, and fall back to the car's own fix when the
  phone is missing or stale.
- Trip detection, trip distance, duration, average speed and battery used, plus
  `drive_started`, `drive_ended` and `arrived` events for automations.
- The bundled card and its editor, with XPENG model drawings.

Dropped from the Tesla original because XPENG exposes no navigation data:
destination, ETA, time and distance remaining, traffic delay, arrival battery and
the planned route line. Arrival is a zone crossing; "arriving" is the car within
1.5 km of home. The Tesla source's copyright and MIT licence are kept.
