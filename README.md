# WeMo Crockpot Custom Integration for Home Assistant

Local-only Home Assistant custom integration for the **Belkin WeMo Crock-Pot Smart Slow Cooker** (powered by `pywemo`).

## Features

- **Mode Control (`select`)**: Switch between **Off**, **Warm**, **Low**, and **High** cooking modes.
- **Built-in Timer Control (`number`)**: Set the Crock-Pot's hardware timer using **Timer Hours** (`0–24 h`) and **Timer Minutes** (`0–59 m`), clamped to the configured maximum (up to `1440` minutes / 24 hours).
- **Atomic Mode + Timer Service (`wemo_crockpot.set_cooking`)**: Set cooking mode and hardware timer in a single device command.
- **Sensors (`sensor`)**: Monitor current mode, remaining time (total minutes, hours, minutes), and cooked time.
- **Unplugged-Friendly**: Automatically retries connection when the Crock-Pot is unplugged at Home Assistant startup (`ConfigEntryNotReady`), and supports **Reconfigure** if the device's IP address changes.
- **Safety Options**: Optional configurable maximum timer limit and optional interlock requiring a non-zero timer before enabling `Low` or `High` mode.

## Installation

### HACS (Custom Repository)
1. Open **HACS** → **Integrations** → menu (`⋮`) → **Custom repositories**.
2. Add `https://github.com/guptaadhip/wemo_crockpot` with category **Integration**.
3. Install **WeMo Crockpot** and restart Home Assistant.

### Manual Installation
1. Copy `custom_components/wemo_crockpot` into `<config_directory>/custom_components/wemo_crockpot`.
2. Restart Home Assistant.

### Setup
1. Go to **Settings** → **Devices & Services** → **Add Integration** → **WeMo Crockpot**.
2. Enter your Crock-Pot's local IP address (a static DHCP reservation is recommended).
3. If the IP ever changes, use the integration's **Reconfigure** option to update it without losing entities or history.

## Entities

All entities belong to a single Crock-Pot device:

| Platform | Entity | Description |
|----------|--------|-------------|
| `select` | **Mode** | Choose `Off`, `Warm`, `Low`, or `High` |
| `number` | **Timer Hours** | Hours portion of built-in timer (`0–24`) |
| `number` | **Timer Minutes** | Minutes portion of built-in timer (`0–59`) |
| `sensor` | **Mode Status** | Current mode string reported by device |
| `sensor` | **Remaining Time** | Total remaining timer duration (minutes) |
| `sensor` | **Remaining Time Hours** | Hours portion of remaining time |
| `sensor` | **Remaining Time Minutes** | Minutes portion of remaining time |
| `sensor` | **Cooked Time** | Elapsed cooking time (minutes) |

## Usage Examples

### Atomic Mode + Timer (Recommended)
Set to **Low** for **8 hours (480 minutes)** in one call:
```yaml
action: wemo_crockpot.set_cooking
target:
  entity_id: select.crockpot_mode
data:
  mode: "Low"
  timer_minutes: 480
```

### Setting Mode or Timer Individually
```yaml
action: select.select_option
target:
  entity_id: select.crockpot_mode
data:
  option: "Warm"
```

```yaml
action: number.set_value
target:
  entity_id: number.crockpot_timer_hours
data:
  value: 6
```

## Network & Safety Notes

- The WeMo Crock-Pot's local UPnP/SOAP interface runs over **unauthenticated plaintext HTTP** (ports `49152–49155`). Because it controls a heating appliance, consider placing the Crock-Pot on an isolated IoT VLAN and restricting firewall access to those ports to your Home Assistant host.
- You can configure optional safety guardrails (**Configure** on the integration card):
  - **Maximum timer duration** (`30–1440` minutes)
  - **Require a non-zero timer before enabling Low or High mode**
