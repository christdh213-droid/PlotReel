# Third-party notices

PlotReel's source is distributed under [GPL-3.0-or-later](LICENSE). This source package includes a font. Blender, FFmpeg, the Python environment, voice weights and optional writing models are installed separately.

## Included font

[Lilita One](https://github.com/google/fonts/tree/main/ofl/lilitaone), copyright © 2011 Juan Montoreano. Reserved Font Name Lilita. The unmodified [font](plotreel/assets/LilitaOne-Regular.ttf) is accompanied by the [SIL Open Font License 1.1](plotreel/assets/OFL.txt). Keep both files together.

## Speech files downloaded by the user

The installer uses [kokoro-onnx model-files-v1.0](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). See the [Kokoro-82M model card](https://huggingface.co/hexgrad/Kokoro-82M), its [voice list](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) and the [Apache 2.0 licence](https://www.apache.org/licenses/LICENSE-2.0). The original downloads stay separate. The speech code creates a local ONNX derivative exposing duration information for timing.

| File | SHA-256 |
| --- | --- |
| `kokoro-v1.0.int8.onnx` | `6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb` |
| `voices-v1.0.bin` | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` |

## Runtime software

The [requirements file](requirements.txt) pins the Python packages. See each installed distribution's metadata and licence files for the full terms and notices, including bundled native libraries.

| Component | Licence or upstream reference |
| --- | --- |
| [Python](https://docs.python.org/3/license.html), typing_extensions | PSF licence |
| [Blender](https://www.blender.org/about/license/) | GNU GPL, see the installed distribution for component notices |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | BSD-2-Clause wrapper. The [FFmpeg executable](https://ffmpeg.org/legal.html) has its own build-dependent terms. The Windows build uses GPL components including x264. |
| [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx), [espeakng-loader](https://github.com/thewh1teagle/espeakng-loader) | MIT wrappers. The loader includes [eSpeak NG](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING), GPL-3.0-or-later. |
| [phonemizer](https://github.com/bootphon/phonemizer) | GPL v3 |
| onnx, ml_dtypes, flatbuffers | Apache-2.0 |
| onnxruntime, attrs, dlinfo, jsonschema, jsonschema-specifications, referencing, rpds-py | MIT |
| pillow | MIT-CMU |
| cloudpickle, joblib, protobuf | BSD-3-Clause |
| numpy | BSD-3-Clause and bundled component notices |
| packaging | Apache-2.0 or BSD-2-Clause |

Optional language models and remote providers carry their own terms. This inventory covers the source distribution. Review the applicable upstream notices before redistributing a Python environment, native binaries or model files.
