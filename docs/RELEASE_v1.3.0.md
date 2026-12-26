# KP26 Shrink OS v1.3.0

Advanced interface, with the normal page, colours, logo and design unchanged.

## Added

- Advanced button in the existing mode row; the Advanced page appears only when selected, and Exact / Smart / Max shrink return to the unchanged normal page.
- All facilities with limits, minus/plus buttons, sliders, direct entry and select/choose presets: target size, quality, resolution width and height, video bitrate, audio bitrate, frame rate cap, encoding passes, denoise, sharpen and estimate inputs.
- Format and behaviour choices: target size on/off, aspect ratio, fit, image/video/audio format, metadata, transparency, colour profile and upscaling.
- Timestamp controls: preserve original, use file modified time, use sealing time, or a custom timestamp.
- Audio controls: bitrate, format, channels and sample rate.
- Preset library with create, read, update, duplicate and delete, plus reset and JSON export.
- Live effective-settings summary with output-size and saving estimate.
- Quality, resolution and video/audio bitrates wire into the existing encoders when Advanced is active.

## Notes

- Built with DOM nodes only, like the rest of the UI; no HTML is written from strings.
- Settings and presets stay on the device in local storage.
