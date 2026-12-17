# PlotReel

**v0.1.0-alpha.1 · Windows-validated preview for supplied stories**

Turn a short English story into a vertical animated film. Describe the cast, location and actions in JSON. PlotReel records the dialogue locally, times the action to the speech, stages each shot in Blender EEVEE, then adds music, effects and captions.

[Download the Overtime demo (MP4, 3.625 seconds)](https://github.com/christdh213-droid/PlotReel/releases/download/v0.1.0-alpha.1/Overtime.mp4) · [Get the Alpha and checksum](https://github.com/christdh213-droid/PlotReel/releases/tag/v0.1.0-alpha.1)

Start with [Overtime](examples/quick/episode-1.json), a two-line office comedy. The [Lost Property](examples/lost-property/) mystery shows how to carry a cast and props across two episodes. Both examples work as inputs without an AI writer or API key.

Autonomous AI writing is experimental. Validation before publication covered Windows and the supplied demo. Cross-platform installation and hosted CI were unverified at that point. See the [live Windows test runs](https://github.com/christdh213-droid/PlotReel/actions/workflows/tests.yml) for current CI results. This Alpha does not implement autonomous social publishing.

[Story format](docs/STORY_FORMAT.md) · [Example settings](plotreel.example.json) · [Release notes](RELEASE_NOTES.md) · [Third-party notices](THIRD_PARTY.md)

## Before you start

| Requirement | Alpha target |
| --- | --- |
| System | Windows 11 x64, 64-bit CPython 3.13 and [Blender 5.3](https://www.blender.org/download/) with its standard Python installation |
| Graphics | A GPU and driver that can run Blender 5.3 EEVEE. Try one renderer at 360 × 640 first. |
| Memory | The development machine has 32 GB RAM and 12 GB graphics memory. Minimum RAM and VRAM have not been established. |
| Storage | A writable project folder, space for Python packages, about 120 MB for speech files and room for PNG frames. Allow several GB for longer films. |
| Network | Required for the initial package and voice downloads. Supplied stories can then be produced locally. |

The pinned packages were installed on Windows with Python 3.13.15. Other Python versions, macOS and Linux are unverified. The quick demo still needs a working graphics driver even when Blender runs in the background.

## Install in PowerShell

Extract the source into a writable folder. Open PowerShell there, next to `requirements.txt`. Use the Python executable inside the new environment for every command.

```powershell
py -3.13 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install --only-binary=:all: -r requirements.txt
& $py -m pip check
& $py -m plotreel.models
& $py -m plotreel doctor
```

If the Python launcher is unavailable, use `python -m venv .venv` with Python 3.13. In a new PowerShell window, set `$py` again. Run all commands from the extracted folder.

The installer downloads two files from the [Kokoro ONNX v1.0 release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). It verifies [pinned SHA-256 hashes](plotreel/models.py) before replacing either file. Repeating the command skips valid files. For offline setup, transfer the two originals to `models/` and run `& $py -m plotreel.models --check`.

`doctor` checks local dependencies, finds the Blender executable and verifies the speech files. It does not launch Blender, test the GPU or contact a writer. To point it at a different Blender installation, set `$env:BLENDER` to the full path of `blender.exe`. Use `PLOTREEL_MODELS` and `PLOTREEL_CACHE` to override the models and speech cache folders.

## Render the quick demo

```powershell
& $py -m plotreel smoke
```

This runs the local checks, synthesizes two lines, stages one room and starts one Blender process at 360 × 640, 24 fps and four samples. The smoke preset uses the configured Blender path and fixes the other production settings. The test exits with an error if setup, rendering, encoding or verification fails.

- Play `examples/quick/episode-1.mp4`. Look for Ada in the office and listen for “Great. Another Monday.”
- Inspect `examples/quick/work/episode-1/report.json` for timing and verification measurements. Review the captions, camera and action by eye.
- Repeat the command to resume a stopped render. To force a fresh run, move the episode's work folder aside before starting.

## Make your own film

```powershell
Copy-Item -LiteralPath plotreel.example.json -Destination plotreel.json
Copy-Item -LiteralPath examples/quick/episode-1.json -Destination my-story.json
& $py -m plotreel list
& $py -m plotreel check my-story.json
& $py -m plotreel film my-story.json --stills
& $py -m plotreel film my-story.json --width 360
```

Copy the settings once. Edit `my-story.json` using the [story guide](docs/STORY_FORMAT.md). Stills are saved under `work/my-story/stills/`. The final file is `my-story.mp4`. To render the two longer episodes in sequence, use `& $py -m plotreel film examples/lost-property --width 360`.

The example settings favor a small preview and one Blender process. For full size, set `width` to 1080 and `samples` to 16. Without a settings file, the defaults use 1080 × 1920 at 24 fps, three room processes and two town processes. Lower `copies_rooms` and `copies_town` if memory runs low. Keep the frame rate at 24 for this Alpha.

Settings load in order from the built-in defaults, `plotreel.json`, `plotreel.local.json` and command-line overrides. Narrator settings in a supplied story control its speech. The writer uses the configured narrator when creating new stories.

## What verification covers

FFmpeg encodes into a temporary folder on the destination drive. PlotReel decodes the result, checks H.264 video, dimensions, frame rate and frame count, and checks stereo AAC at 48 kHz, finite audio samples and a duration difference under 50 ms. Only then does the MP4 replace the previous output.

This check cannot judge the story, detect every obstructed camera, confirm caption readability or measure lip sync. Keep the work folder until you have reviewed the result. Changed render settings can invalidate cached frames. Avoid concurrent builds of the same episode.

## Optional story writer

For local experiments, install [Ollama](https://ollama.com/) separately and choose a model that fits your hardware.

```powershell
ollama pull qwen3:8b
& $py -m plotreel doctor --writer
& $py -m plotreel new "A lift stops at a floor nobody built" --name lift --seconds 60
& $py -m plotreel film stories/lift --width 360
```

Read `stories/lift/review.json` and the script before filming. The writer ranks concepts, drafts an arc, checks scripts and revises them. Each review uses a fresh request to the configured model. The selected round is marked in the report. Use `write stories/lift` to resume writing from saved answers. The `make` command combines writing and filming and stops on a failed review unless you specify `--anyway`. Direct `film` validates supplied JSON independently of creative scores.

- Set `episodes` from 1 to 12, `seconds` from 15 to 240 per episode, and `complexity` to `simple`, `standard` or `layered`. Duration is a target. The recorded speech determines the timeline.
- `provider` can be `ollama`, `openai` for a compatible endpoint, or `handoff` for manually saved responses. Set the endpoint and model before using a remote service. Remote requests send story content to that provider and may incur charges.
- Keep API keys in the environment variable named by `key_env`. Keep local settings, prompts and generated projects private. The handoff example demonstrates structured input. Local-model writing quality is unverified.

## Tests and limitations

```powershell
& $py -m unittest discover -s tests -v
```

These tests exercise the director, writer, setup and video checks using synthetic media and local mock servers. They do not run Blender, download models or call external AI services. The separate `smoke` command exercises the real render path.

The Alpha supports English, 13 locations and a fixed set of gestures, props and actions. New behavior may require editing the director or Blender code. There is no publishing, scheduling or social analytics integration.

Code is licensed under [GPL-3.0-or-later](LICENSE). The bundled font has its own [OFL notice](plotreel/assets/OFL.txt). See [third-party notices](THIRD_PARTY.md) for software and separately downloaded assets.
