<img src="custom_components/samsung_soundbar/brand/icon.png" alt="" width="64" height="64" align="right">

# Samsung Soundbar

Control a Samsung soundbar from Home Assistant over your own network, without the SmartThings cloud. It uses the soundbar's built-in IP control.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-samsung-soundbar&category=integration)

## Features

- **Media player.** Power, volume, mute, input (HDMI 1, HDMI 2, TV over eARC or ARC, optical, Bluetooth, Wi-Fi) and sound mode (Standard, Surround, Game, Music, DTS Virtual:X, Adaptive Sound).
- **Audio format.** A sensor shows what is playing, such as PCM or Dolby Atmos.
- **Subwoofer.** Buttons step the subwoofer level up and down.
- **Found automatically.** Home Assistant offers the soundbar as soon as it sees it. The soundbar is known by its permanent device id, not its IP address: when DHCP gives it a new address, the integration finds it again on its own. No static IP needed.
- **Reachable.** A diagnostic sensor turns off when the soundbar can't be reached (unplugged, or IP control switched off), so dashboards and automations can tell you, instead of the player just going grey.
- **Instant feedback.** Changes show right away and are confirmed a moment later, once the soundbar reports them.

Playback and casting stay with Google Cast or AirPlay, which Home Assistant and Music Assistant already find on their own.

## Setup

1. In the SmartThings app, open the soundbar, then its settings, and switch on **IP control**.
2. Install from Home Assistant Marketplace and restart Home Assistant.
3. Add **Samsung Soundbar** when Home Assistant offers it in **Settings → Devices & services**, or add it there yourself with the soundbar's IP address.

Use **Reconfigure** on the integration to change the address by hand.

## Good to know

- The soundbar gives out one access token at a time. When another app (such as SmartThings) takes it, the integration gets a new one by itself.
- Not every model offers every input or sound mode. A choice the soundbar does not offer shows an error and changes nothing.
- The soundbar does not report its subwoofer level, so the subwoofer has step buttons rather than a slider.
- Tested with the HW-Q990H. Other 2024 and later soundbars with IP control should work the same way.

## Contributing

Pull requests are welcome. Describe the change and how you tested it.

[MIT license](LICENSE).
