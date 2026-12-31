---
name: oryon-characters-speech
description: "Use for character models, faces, lip sync, speech audio, facial expression and body animation in ORYON."
---

# Characters that look and speak like people

## Models
- One distinct model, voice and idle style per named character.
- Sources: Microsoft Rocketbox (MIT) or MPFB (CC0 base assets). Adjust clothing and skin for Kerala
  characters in Blender. Record source and licence in ASSET_MANIFEST.md.
- Import as Humanoid. Required: viseme or ARKit blendshapes, eyes, jaw.

## Lip sync
- Install uLipSync from `https://github.com/hecomi/uLipSync.git#upm`, plus Burst and Mathematics.
- Put uLipSync on the same GameObject as the playing AudioSource; map vowels to the mouth blendshapes.
- Calibrate profiles from real Sarvam clips, English and Malayalam, per voice.
- Smooth the weights; close the mouth on silence; stop audio and mouth together on interruption.

## Life
Blinking, gaze at the speaker, idle breathing, turn-to-face, talk gestures, emotion blendshapes.
Remove the whole-body bounce in `JepaAgentVisual.cs`.

## Check
PlayMode test: mouth weights move during a clip and return near zero after it. Then watch a close-up
recording with sound: the test cannot tell you whether it looks right.
