---
name: mac-camera
description: Capture photos from Mac built-in camera using imagesnap CLI. Outputs timestamped files with hostname.
version: 1
author: niean
license: MIT
tags: [macos, camera, imagesnap, photo, capture]
trigger: take photo, capture camera, mac camera, webcam, screenshot camera
---

# Mac Camera Capture

Capture photos from the Mac built-in camera (FaceTime/MacBook camera) using `imagesnap`.

## Prerequisites

```bash
brew install imagesnap
```

## File Naming Convention

```
camera_photo_{hostname}_{YYMMDDhhmmss}.jpg
```

Example: `camera_photo_my-macbook_260519220800.jpg`

## Standard Flow

```bash
# Ensure output directory exists
mkdir -p /tmp/hermes/cache

# Generate filename
HOSTNAME=$(hostname -s)
TIMESTAMP=$(date +"%y%m%d%H%M%S")
FILENAME="camera_photo_${HOSTNAME}_${TIMESTAMP}.jpg"
OUTPUT="/tmp/hermes/cache/${FILENAME}"

# Capture (1.5s warmup for camera auto-exposure)
imagesnap -w 1.5 "$OUTPUT"

echo "Captured: $OUTPUT"
```

## Pitfalls

- **Warmup delay required**: use `-w 1.5` (seconds) for auto-exposure. Without it, photos are dark/overexposed.
- **macOS permission**: first run may trigger a camera access permission dialog. Must approve in System Settings → Privacy & Security → Camera.
- **Device name**: varies by model (e.g. MacBook Air shows `MacBook Air相机`). To list available devices: `imagesnap -l`.
- **NSKVONotifying warning**: `objc: class 'NSKVONotifying_AVCapturePhotoOutput' not linked` is harmless, ignore it.
- **Output directory**: ensure the output directory exists before capture.
- **macOS only**: `imagesnap` is macOS-specific. Not available on Linux/Windows.
