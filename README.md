# qlocktwo-ha

**THIS INTEGRATION ONLY WORK WITH A CUSTOM MADE QLOCKTWO-LIKE CLOCK, DON'T TRY TO USE IT AGAINST ANYTHING ELSE**

Home Assistant custom integration for the [Qlocktwo word clock](https://github.com/gastush/qlocktwo).
It talks to the clock's HTTP API (default port 8080). You can control every API
endpoint from Home Assistant and read all API data as entities and attributes.

## Entities

The integration polls the clock every 2 seconds by default. You can change the poll interval in the options.

| Entity | Shows | Attributes |
| --- | --- | --- |
| `light.qlocktwo` | Display on/off, RGB color and brightness (0-255) | `rgb_color`, `brightness` |
| `sensor.qlocktwo_color` | Color as `#rrggbb` | `r`, `g`, `b`, `brightness`, `on` |
| `sensor.qlocktwo_power` | `on` or `off` | `on` |
| `sensor.qlocktwo_countdown` | `idle`, `pending`, `countdown` or `fireworks` | `at`, `at_text`, `remaining`, `digit`, `fireworks` |
| `sensor.qlocktwo_alarm` | `HH:MM` or `off` | `at`, `fireworks` |
| `sensor.qlocktwo_image` | `active` or `none` | `active`, `width`, `height`, `pixels` |
| `time.qlocktwo_alarm` | Daily alarm time (`HH:MM:SS`), `unknown` when no alarm is set | - |
| `button.qlocktwo_cancel_countdown` | Cancels the countdown; available while a countdown is pending or runs | - |
| `button.qlocktwo_clear_alarm` | Clears the daily alarm; available while an alarm is set | - |

The light entity turns the display on and off with `POST /power`, and sets
color and brightness with `POST /color`. The sensors show the responses of
`GET /color`, `GET /power`, `GET /countdown`, `GET /alarms` and `GET /image`.
The time entity sets the daily alarm with `POST /alarms` and keeps the current
fireworks time. The buttons call `POST /countdown/cancel` and `POST /alarms`
with `at=null`. The alarm sensor still shows `at` and `fireworks`.

## Options

To change the connection details or poll interval, open the integration and
click **Configure**:

- **Host** and **Port**: address of the Qlocktwo web server. The integration
  checks the connection before it saves.
- **Poll interval**: seconds between polls of the clock, from 1 to 300. The
  default is 2.

When you save, the integration reloads the config entry. Entities and actions
keep their names.

## Events

Home Assistant fires these events when the clock state changes. Polling
detects the change, so events also fire when you start or stop the countdown
from the web page. Each event has `entry_id` to identify the config entry.

| Event | Data | When |
| --- | --- | --- |
| `qlocktwo_countdown_started` | `entry_id`, `at`, `at_text`, `fireworks`, `state` | A countdown starts or its target time changes |
| `qlocktwo_countdown_cancelled` | `entry_id`, `at` | A pending or running countdown is cancelled |
| `qlocktwo_fireworks_started` | `entry_id`, `at`, `at_text`, `fireworks` | The fireworks begin |
| `qlocktwo_fireworks_ended` | `entry_id`, `at`, `fireworks` | The fireworks end and the clock comes back |
| `qlocktwo_alarm_changed` | `entry_id`, `at`, `fireworks`, `previous_at` | The daily alarm is set, changed or cleared |

Example automation that reads a sensor when the fireworks start:

```yaml
triggers:
  - trigger: event
    event_type: qlocktwo_fireworks_started
actions:
  - action: notify.notify
    data:
      message: "Qlocktwo fireworks started"
```

## Actions

All actions target the Qlocktwo config entry. If you have one Qlocktwo, leave
`entry_id` empty. If you have more than one, set `entry_id`.

| Action | Fields | API call |
| --- | --- | --- |
| `qlocktwo.set_color` | `r`, `g`, `b`, `brightness` (optional) | `POST /color` |
| `qlocktwo.set_power` | `on` | `POST /power` |
| `qlocktwo.set_countdown` | one of `at`, `minutes`, `seconds`; `fireworks` (optional) | `POST /countdown` |
| `qlocktwo.cancel_countdown` | - | `POST /countdown/cancel` |
| `qlocktwo.set_alarm` | `at` (`HH:MM`, or `null` to clear), `fireworks` (optional) | `POST /alarms` |
| `qlocktwo.upload_image` | one of `image_path`, `image_base64` | `POST /image` |
| `qlocktwo.clear_image` | - | `POST /image/clear` |

Examples:

```yaml
action: qlocktwo.set_countdown
data:
  minutes: 5
  fireworks: 10
```

```yaml
action: qlocktwo.set_alarm
data:
  at: "07:30"
  fireworks: 10
```

```yaml
action: qlocktwo.set_alarm
data:
  at: null
```

```yaml
action: qlocktwo.upload_image
data:
  image_path: /config/www/clock.png
```

`image_path` is a path on the Home Assistant host. You can also send the image
file data as base64 in `image_base64` (for example with
`image_base64: "{{ image_data | base64 }}"`). The clock accepts PNG, JPEG, GIF
and other image files up to 10 MB. The device rasterizes the file to 11 by 10
pixels.

`at` in `set_countdown` uses the clock's local time in
`YYYY-MM-DDTHH:MM[:SS]` format. The `fireworks` field is in seconds and
defaults to 10.

## Install

### Manual

1. Copy the folder `custom_components/qlocktwo` to
   `<config>/custom_components/qlocktwo` on your Home Assistant host.
2. Restart Home Assistant.
3. Go to **Settings** > **Devices & services** > **Add integration**.
4. Search for **Qlocktwo**.
5. Enter the host name or IP address of the clock (`qlocktwo` works if your
   network resolves it) and the port (default `8080`).

### HACS

Add this repository as a custom repository in HACS (category **Integration**),
install **Qlocktwo**, then restart Home Assistant and add the integration as
described above.

The integration has no extra Python requirements. It is tested with Home
Assistant 2026.12.4.

## Tests

The tests start a fake Qlocktwo HTTP server and run the integration in Home
Assistant. They need Python 3.14 and Home Assistant:

```
python3.14 -m venv .venv
.venv/bin/pip install homeassistant==2026.12.4 pytest-homeassistant==2026.12.4
.venv/bin/pytest -q
```

`pytest-homeassistant` is the Home Assistant test package. Its version matches
the Home Assistant version. Upgrade both together.
