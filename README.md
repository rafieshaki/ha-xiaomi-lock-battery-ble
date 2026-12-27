# Xiaomi Lock Battery (Bluetooth)

*[Version française](README.fr.md)*

This integration was built to work around two weaknesses in firmware 2.7.0 of the **Xiaomi Self-Install Smart Lock**:

1. **The energy-saving mode, meant to turn off the Wi-Fi, also stops Matter/Thread.** Home Assistant then loses the lock and can no longer control it.
2. **If, like me, you prefer to pair it only through Matter/Thread in Home Assistant, two things are missing:** the battery percentage, and the ability to open the door when the lock is already unlocked (retracting the latch).

So the only way to keep the battery percentage was to leave the Wi-Fi on all the time. But **a smart lock connected to Wi-Fi uses a lot of battery**: we were draining it to know how much was left.

This integration reads the battery over Bluetooth, in a few seconds, after each locking. You can turn off the lock's Wi-Fi from your router, without the energy-saving mode: Matter/Thread keeps working, and Home Assistant still knows the battery level.

**And the icing on the cake:** once a day, the integration also asks Xiaomi whether a new firmware is out for this lock. Home Assistant tells you as it does for any other update, even with the Wi-Fi off, because the question goes to Xiaomi's server and not to the lock. With a bit of luck, that firmware will one day fix the two weaknesses above. 😉

It only reads. Opening the door is not part of it: it contains no command to lock, unlock or retract the latch.

## Why Wi-Fi drains a lock

Wi-Fi has to keep its link with the access point alive day and night, even when nobody touches the door. The motor only runs for a few seconds a day.

- **Yale Assure Pro 2:** 4 to 5 months with Wi-Fi, more than 12 months with Bluetooth only ([source](https://help.butterflymx.com/hc/en-us/articles/52457865398036-Yale-Smart-Lock-Wi-Fi-Connect-Bridge-Bluetooth-Mode-Battery-Life-What-to-Expect)).
- **Yale Assure Lock 2:** about 3 months with the Wi-Fi module, up to 12 without ([source](https://digitaltrends.com/home/how-to-improve-yale-assure-lock-2-battery-life)).
- **Nuki:** of all its connections, built-in Wi-Fi gives the shortest battery life ([source](https://help.nuki.io/hc/en-001/articles/360017591517-Optimize-the-battery-life-of-the-Smart-Lock)).
- **Xiaomi:** the energy-saving mode of this very lock works by turning off its Wi-Fi.
- **My lock, Wi-Fi on:** about 0.9 point lost a day with 3 or 4 uses a day. That is less than 4 months on a full charge, when Xiaomi announces 6 months with 8 to 10 uses a day.

## Why not something simpler

Besides the energy-saving mode, I tried:

| Attempt | Result |
|---|---|
| Turning the Wi-Fi on only 30 minutes a day | The lock did not always come back on Wi-Fi. |
| Polling the lock every minute through Wi-Fi | About 1 % of battery lost per hour, with the door idle. |

## What I measured

One lock, one apartment, December 2026:

| | Wi-Fi on | Wi-Fi off |
|---|---|---|
| Period | 5 to 16 December | 26 to 27 December |
| Battery | about 1 point lost for every 4 lock/unlock cycles | no point lost after 7 cycles |

The Wi-Fi-off measurements have just started: I will update this table as the weeks go by. Your own measurements are welcome in the issues.

## What you get

- **Lock battery** and **Keypad battery**, in percent
- **Last reading** and **Result**
- A **Read battery** button
- **Firmware**, which shows a new version in Home Assistant's updates and never installs it
- An automatic reading one minute after each locking, if you choose the lock to follow

A reading takes about 4 to 5 seconds. If it fails, the integration tries again at once, then a last time 5 minutes later. It never insists if the lock rejects the key.

## Compatibility

Tested only on the Xiaomi Self-Install Smart Lock, model `xiaomi.lock.d100e`, firmware 2.7.0, with its keypad, on Home Assistant 2026.12.3. Other models are not supported.

You need:

- a Bluetooth adapter or an ESPHome Bluetooth proxy within range of the lock, with active connections allowed;
- [Xiaomi Miot](https://github.com/al-one/hass-xiaomi-miot), signed in to the Xiaomi account that owns the lock, with the lock enabled in it. It is used to get the Bluetooth key, then to ask Xiaomi for the latest firmware version: keep it installed.

If the lock is polled by Xiaomi Miot, set a long interval for it (for example `interval_seconds: 86400` in Miot's customization), or the polling will drain the battery.

## A message to Xiaomi

This lock is a success: fast, and truly local with Matter over Thread. Three firmware improvements would make this integration useless, and that would be the best news:

1. an energy-saving mode that turns off the Wi-Fi **without stopping Matter/Thread**;
2. the battery level **reported over Matter**;
3. a way to retract the latch **over Matter**, even when the lock is already unlocked.

## Installation

**With HACS:** open the menu, choose *Custom repositories*, add `https://github.com/rafieshaki/ha-xiaomi-lock-battery-ble` with the type *Integration*, download it, then restart Home Assistant.

**By hand:** copy `custom_components/serrure_ble` into the `custom_components` folder of your configuration, then restart.

## Setup

1. Close the Xiaomi Home app on your phone. The lock accepts one Bluetooth connection at a time.
2. In Home Assistant, add the integration **Xiaomi Lock Battery (Bluetooth)**.
3. Choose the lock to follow, for example its Matter entity. Leave it empty to read only with the button.
4. If a **security code** is requested, enter it. I had never set one in the app, and the code I type on the keypad worked. A wrong code is only detected at the first reading ("Key rejected"): remove the integration and add it again.
5. Press **Read battery**.

Once it works, you can block the lock's Wi-Fi from your router or access point. Matter over Thread keeps working. The Xiaomi app then only reaches the lock over Bluetooth, and firmware updates need the Wi-Fi back.

## Security

The Bluetooth key of the lock also allows opening the door with other software. This integration:

- gets it from your own Xiaomi account, through Xiaomi Miot;
- keeps it in Home Assistant's configuration, like the other integrations' credentials, so **protect your backups**;
- never shows it, logs it, or includes it in the diagnostics;
- does not store the security code.

## Troubleshooting

- **Lock not seen:** no connectable Bluetooth adapter hears the lock, or a phone is connected to it.
- **Empty Bluetooth answer** or **Bluetooth connection failed:** usually temporary. The diagnostics file tells which adapter or proxy was used.
- **Key rejected:** wrong security code, or the lock was paired again since the setup.

## Thanks

This would not exist without open source:

- [mehesbalazs/xiaomi-scooter-4-pro-2](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2), for the Xiaomi Bluetooth login, written for a scooter;
- [Alcares/hass-yunmi-kettle-ble](https://github.com/Alcares/hass-yunmi-kettle-ble), for the use of Home Assistant's Bluetooth proxies, written for a kettle;
- [al-one/hass-xiaomi-miot](https://github.com/al-one/hass-xiaomi-miot);
- [Edley2035/cuco-plug-v3-ota-lab](https://github.com/Edley2035/cuco-plug-v3-ota-lab), for the way to ask Xiaomi for the latest firmware version, found with a smart plug;
- [fpxmouse/loock_lock_esp32](https://github.com/fpxmouse/loock_lock_esp32), whose documentation helped to understand the security code.

The code was written with Claude (Anthropic) and tested on my own lock.

This project is not affiliated with Xiaomi. MIT license.
