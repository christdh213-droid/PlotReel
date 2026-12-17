# PlotReel v0.1 Alpha 1

**Candidate tag** `v0.1.0-alpha.1` · **Python version string** `0.1.0a1`

This preview is for people who want to animate short, structured English stories on a local Windows computer. Start with [installation and the quick demo](README.md#install-in-powershell).

## Included

- A JSON story format, a two-line office scene and a two-episode mystery.
- Speech-driven staging, procedural characters and sets, Blender EEVEE rendering, music, effects and captions.
- Pinned Python packages and a checksum-verifying Kokoro installer.
- An offline film readiness check. Use `doctor --writer` separately for optional writing configuration.
- A revision selection fix for both arcs and scripts. A draft that satisfies the review criteria takes priority over a higher average that failed a criterion.
- Temporary MP4 encoding, full decoding and basic media checks before replacement. See the episode's `work/<episode>/report.json`.
- A Windows lightweight test workflow and an explicit `python -m plotreel smoke` render test.

## Validation boundary

The Windows smoke test completed with Python 3.13, cached Kokoro speech, Blender 5.3 EEVEE and FFmpeg. The quick scene rendered all 87 frames at 360 × 640 and 24 fps. Both speech lines and all four caption cues passed timing checks. A second-machine installation and the hosted GitHub workflow remain unverified.

## Known limitations

The optional prompt writer is experimental. Lost Property was prepared through manual handoff. Characters, settings and actions come from a limited vocabulary. Review creative results and captions before using a film. Rendering requires a compatible graphics setup and enough space for cached PNGs. There is no unattended production service or social publishing integration.

When reporting an issue, include the PlotReel version, OS, Python and Blender versions, the failing command and a minimal story. Remove account details, private paths, tokens and original prompts from logs before sharing.
