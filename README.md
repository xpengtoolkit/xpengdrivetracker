# XPENG Drive Tracker for Home Assistant

A Home Assistant integration with a bundled Lovelace card that shows an XPENG's
drive live on a map: the car pointing the way it's going, the road it has driven,
the zone it is in, and the trip so far. Its entities give automations hooks for
trips and arrivals.

XPENG publishes no navigation data, so this fork of Tesla Drive Tracker has no
destination, ETA, distance left, traffic delay, arrival battery or planned route
line. What a drive is here, and what the card draws instead, is below.

## Installation

### HACS

1. Open HACS in Home Assistant and search for **XPENG Drive Tracker**.
2. Download it, then restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and choose
   **XPENG Drive Tracker**. Pick the car to follow.

If it doesn't show up in the search yet, add
`https://github.com/xpengtoolkit/xpengdrivetracker` as a custom repository of type
**Integration** in HACS first.

The cars offered come from the
[XPENG (Xpengtk)](https://github.com/xpengtoolkit/xpengtoolkit) integration, so
set that up first.

### Manual

Copy `custom_components/xpeng_drive_tracker` from the
[latest release](https://github.com/xpengtoolkit/xpengdrivetracker/releases/latest)
into the `custom_components` folder of your Home Assistant configuration, then
restart and add the integration as above. The release already contains the built
card.

## What it adds

For each car:

| Entity | What it shows |
|---|---|
| Drive state | `parked`, `driving`, `arriving`, `charging` or `offline` |
| Zone | The zone the car is in, if any, with the fix's source and time as attributes |
| Driving, Arriving | Whether the car is on a drive, and whether that drive is within 1.5 km of home |
| Trip distance, Trip duration, Trip average speed, Trip battery used | The current trip |
| Last trip distance, Last trip duration, Last trip average speed, Last trip battery used | The last finished trip, kept across restarts |

There is no switch. Nothing here hides anything, because there is no destination
to hide.

Every source can be replaced in the integration's options, for example pointing
speed at your own sensor, and the phone tracker is chosen there too. A source
left empty is found automatically.

## Where the data comes from

Two sources, and only the first is required.

The [XPENG (Xpengtk)](https://github.com/xpengtoolkit/xpengtoolkit) integration,
domain `xpeng`, provides the car's position and heading, speed, shift state,
vehicle mode, battery, charging state and odometer. It pushes from the cloud, so
a value is only trusted while it is fresh.

A [GPSLogger](https://www.home-assistant.io/integrations/gpslogger/) phone
tracker is optional. Its positions draw the live trail while the car moves, and
its attributes are the app's own: `speed` in m/s and the heading in `direction`.
There is no `course` attribute, so nothing here looks for one. One phone is
chosen for a car, because a phone rides in the car rather than belonging to it.

## No destination, ETA or route

XPENG exposes no navigation, route or ETA data anywhere: no destination name or
position, no time or distance remaining, no traffic delay, no arrival battery,
and no planned route line. Xpengtk hard-codes the Tesla `active_route_*` fields
to `None`. Its `send_navigation` service can push a destination to the car's head
unit, but nothing reads a route back.

The port dropped all of it. A drive here is a speed, a start and an end, and the
card draws what the car and the phone actually did: where the car is, the road it
has driven, and how far the trip has run. An arrival is a zone crossing:
`arrived` fires when the car enters a zone it has not been in since the drive
began. `arriving`, as a drive state and a binary sensor, means within 1.5 km of
`zone.home` while driving. Nothing here predicts the road.

## The card

The integration registers `custom:xpeng-drive-tracker-card` itself, so there is
no resource to add. With one car it needs no options at all:

```yaml
type: custom:xpeng-drive-tracker-card
```

It draws on Home Assistant's own map, so it needs no API key and follows your
theme. Between fixes it predicts where the car is along its heading, for up to
15 seconds. After 30 seconds without a fix while the car is driving it says how
old the last one is.

| Group | Options |
|---|---|
| Car | `model` (`auto`, `g6`, `g9`, `p7`, `p5`, `g3`, `x9`), `color`, `roof` (`auto`, `glass`, `body`), `marker_style` (`car`, `arrow`, `dot`), `marker_size`, `image` and `image_nose` for your own top-down picture |
| Map | `follow` (`auto`, `car`, `fit`, `off`), `recenter_after`, `speed_zoom`, `height`, `aspect_ratio`, `show_zones`, `when_parked` (`map`, `compact`, `hide`), `smooth_motion` |
| Google Maps | `map_provider` (`home_assistant`, `google`), `google_api_key`, `google_map_type` (`roadmap`, `satellite`, `hybrid`, `terrain`), `show_traffic` |
| Lines | `show_trail`, `trail_color`, `trail_minutes` |
| Info panel | `hud` (`full`, `compact`, `off`), `hud_fields`, `hud_position` (`below`, `above`, or over the map: `top`, `bottom`), `units` (`auto`, `mi`, `km`) |
| Other | `entry_id`, to choose a car when you have more than one |

`show_trail` draws the road the car has driven, using the fixes rather than a
planned route. `trail_minutes` shortens it to the last N minutes; empty means the
whole trip. The info panel's fields are `trip_distance`, `trip_duration`, `speed`,
`battery`, `zone` and `odometer`, and `hud: compact` keeps the first four.

The map is Home Assistant's own unless `map_provider: google` is set. Google Maps
needs your own [Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/get-api-key)
key, restricted to your Home Assistant's address, and each time the map is shown
counts as a map load on that key. If another card on the dashboard has already
loaded Google Maps, this card uses that copy and its key.

```yaml
type: custom:xpeng-drive-tracker-card
map_provider: google
google_api_key: YOUR_KEY
google_map_type: hybrid
show_traffic: true
```

With `follow: auto`, the map stays on the car while it drives and frames the trip
when it stops. Touching the map hands it to you until `recenter_after` seconds
have passed (0 turns that off), and the recentre button takes it back.

The map is `height` pixels tall, 400 by default. To keep it the same shape at any
width instead, the way Home Assistant's own cards and Google Map Card size theirs,
set `aspect_ratio` (`16:9`, `1.2:1`, a bare ratio like `1.78`, or `50%` for a map
half as tall as it is wide). It replaces `height`.

The model comes from the car's device in Home Assistant and can be overridden
with `model`. XPENG reports no paint and no roof colour, so `color` (a name like
`GraphiteGrey`, or a hex such as `#6d7276`) and the integration's Paint option are
the only ways to set one, and the roof is drawn as glass unless `roof: body` is
set. A picture must be a path on this Home Assistant or an https URL.

The integration works in kilometres and km/h internally. The card renders in the
dashboard's length unit, or in `mi` or `km` when `units` is set.

## Events

The integration fires three drive events. Their figures do not follow the
dashboard's units: distance is in kilometres, speed in km/h, duration in seconds
and battery in per cent.

| Event | When | Data |
|---|---|---|
| `xpeng_drive_tracker_drive_started` | Speed, gear or the car's own mode first says it is moving | `from_home`, `battery`, `odometer` |
| `xpeng_drive_tracker_drive_ended` | The car has shown no movement for three minutes | `distance`, `duration`, `average_speed`, `battery_used`, `ended_zone` |
| `xpeng_drive_tracker_arrived` | The car enters a zone it has not been in since the drive began | `zone`, `home` |

Every event also carries `entry_id`, so one automation can tell two cars apart.

`home` is true for the `home` zone. The zone a drive starts in is not announced,
so a drive that begins at home does not fire `arrived` for home on the way back;
the `arriving` state and the `ended_zone` in `drive_ended` cover that. A drive
that starts somewhere else and comes home does fire it.

A drive that starts at home reports `from_home: true` when the first reading knew
where the car was.

For example, to report each finished trip:

```yaml
automation:
  - alias: Report a finished drive
    triggers:
      - trigger: event
        event_type: xpeng_drive_tracker_drive_ended
    actions:
      - action: notify.notify
        data:
          title: Drive ended
          message: >-
            {{ trigger.event.data.distance }} km in
            {{ (trigger.event.data.duration / 60) | round(0) | int }} min,
            {{ trigger.event.data.battery_used }}% used, ending in
            {{ trigger.event.data.ended_zone or "no zone" }}.
```

The same automation is in
[`examples/automation_report_finished_drive.yaml`](examples/automation_report_finished_drive.yaml),
ready to paste into `automations.yaml` or the UI's YAML editor.

For the state alone, `sensor.<car>_drive_state` and the `driving` binary sensor
are ordinary entities, so a state trigger needs no event.

## Recording drives

To look into how the card moves the car, turn on **Record drives for debugging**
in the integration's options. Every change to the view the card reads is then
saved as gzipped JSON lines, one file a day, under
`xpeng_drive_tracker/recordings/<entry id>/` in the configuration folder. That
includes where the car goes. Files older than **Days to keep recordings**, 7 by
default and at most 90, are deleted even after recording is turned off, and
removing the car deletes them all. Backups include whatever is there.

From a checkout of this repository, replay recordings through the card's motion to
see how far off its predictions were and how much it drew the car moving
sideways:

```sh
npm run replay -- 2026-11-16.jsonl.gz
```

`--src <folder>` replays with another copy of the card's `src`, such as a worktree
of `main`, to compare a change with it.

## Requirements

* Home Assistant 2026.10.0 or later. The card needs the map drawing API from that
  release.
* The [XPENG (Xpengtk)](https://github.com/xpengtoolkit/xpengtoolkit) integration,
  set up with at least one car. It supplies position, heading, speed, shift state,
  vehicle mode, battery, charging state and odometer under the `xpeng` domain.
* Optional, for a live trail: Home Assistant's built-in
  [GPSLogger](https://www.home-assistant.io/integrations/gpslogger/) webhook
  integration and the GPSLogger app on a phone that rides in the car.

## Troubleshooting

**A sleeping car sends nothing.** XPENG reports from the cloud, and a car asleep
in a garage can go quiet for an hour, so silence is not a reading of zero. Values
older than five minutes are ignored, except the position and the battery, which a
parked car legitimately leaves alone. Fifteen minutes without a report reads
`offline`, not `parked`.

**The car is slower than the phone.** XPENG refreshes its drive block about every
60 s while the car is awake, which is the best the car can do. GPSLogger posts
every 10–30 s (30 s or 25 m by its defaults), so a phone in the car draws a trail
that follows the road; without one, the card moves in one-minute steps.

**A phone left at home.** The phone's fix is used only while the car is moving and
the fix is less than 120 s old. After that the car's own fix takes over, so the
card never follows a phone around the house.

**The odometer is whole kilometres.** Trip distance comes from the odometer when
it moved, so it is a whole number of kilometres: a 0.6 km trip can read 1 km.
When the odometer did not move at all, the path driven stands in, which is close
but not a survey.

**A trip that never ended.** Three minutes without movement ends a trip. A car
that stops reporting mid-drive is treated as stopped after ten minutes, and a
trip silent for thirty minutes is dropped without an event: the bias is to miss
an event rather than invent one.

**Nothing says whether the car is driving.** If no speed, gear, mode or phone
entity is found, the integration raises a repair issue. Enable those entities in
Xpengtk, or choose your own in the integration's options.

## FAQ

**Why is there no ETA?** Because XPENG does not publish one. There is no
navigation, route or ETA data in the API, and Xpengtk hard-codes the Tesla route
fields to `None`, so any ETA here would be a guess dressed as a measurement. The
card shows what the car does know: where it is, where it has been, how far the
trip has run, and `arriving` when it is within 1.5 km of home.

**Do I need the phone tracker?** No. The car alone is enough for trips, events and
the map. The phone only makes the movement smoother and more current.

**Does the card need an API key?** Only if you choose Google Maps. The Home
Assistant map is the default and needs nothing.

## Privacy

Nothing here is access control. The card's feed is a websocket that the dashboard
already authenticates, and anyone who can log in to Home Assistant can read the
entities.

What the integration does do: diagnostics redact the VIN, the position and the
zone, and recordings are off until you turn them on. With recording on the files
hold where the car goes, so keep that in mind before sharing a configuration
folder or its backups.

## Credit

Maintained by [xpengtoolkit](https://github.com/xpengtoolkit). Forked from
[johnbr/ha-tesla-drive-tracker](https://github.com/johnbr/ha-tesla-drive-tracker)
(MIT), which is where the trip engine, card and tests began.

The car data comes from [Xpengtk](https://github.com/xpengtoolkit/xpengtoolkit).

## License

MIT. This project is not affiliated with or endorsed by XPENG.
