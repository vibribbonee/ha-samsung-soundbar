<img src="custom_components/samsung_soundbar/brand/icon.png" alt="" width="64" height="64" align="right">

# Samsung Soundbar

Controls a Samsung soundbar from Home Assistant over your own network, without the SmartThings cloud, using the soundbar's IP control.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-samsung-soundbar&category=integration)

![Volume, input, sound mode and audio format on a dashboard](docs/soundbar.jpg)

## What you get

- **Media player**: power, volume, mute, input (HDMI, TV ARC/eARC, optical, Bluetooth, Wi-Fi) and sound mode.
- **Audio format**, such as PCM or Dolby Atmos.
- **Subwoofer** up and down buttons.
- **Reachable** sensor, off when the soundbar is unplugged or IP control is off.

It's found automatically and followed by its device ID, so a new IP address from your router doesn't break it.

Playing music and casting stay with Google Cast or AirPlay.

## Setup

1. In the SmartThings app, open the soundbar's settings and turn on **IP control**.
2. Install with the button above and restart Home Assistant.
3. Add **Samsung Soundbar** when Home Assistant offers it, or add it yourself with its IP address.

## Good to know

- If another app takes the soundbar's access token, the integration gets a new one by itself.
- Not every model has every input or sound mode; choosing a missing one shows an error.
- The soundbar doesn't report its subwoofer level, so there are step buttons instead of a slider.
- Tested with the HW-Q990H. Other 2024 and later models with IP control should work.

## License

[MIT](LICENSE)
