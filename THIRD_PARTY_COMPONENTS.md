# Third party components and distribution notices

**English** | [Português](#componentes-e-avisos-de-distribuição)

Serial ClipPRO's own source code is MIT-licensed. Dependencies, native libraries, fonts and model weights retain their respective licenses. This document describes the package and installation downloads; it does not claim SignPath approval or replace the original license terms.

## Notices supplied with new builds

New desktop builds include `THIRD_PARTY_NOTICES/`. Its `index.json` records the paths and SHA-256 hashes of original notice files collected from the build environment and the snapshots in `third_party/`. Original bytes are preserved. The directory includes Python runtime notices, available Python/frontend dependency notices, font/model notices and the original source snapshots listed in `third_party/sources.json`.

The inventory also identifies build tools. Their presence in the environment does not mean that every listed package is redistributed in the application. Components whose wheels omit notices require the corresponding upstream references; an automated collection is not a certification that every native dependency's obligations have been met.

This is an addition to future build outputs. It does not modify the already-published 3.2.4 installer, its hash or signature.

## Python and frontend

The build's Python versions are fixed in `requirements-build.lock.txt`. The generated index records the versions actually installed, their declared license expressions and the notice files present in those distributions. This includes PyAV, faster-whisper, ONNX Runtime, pywebview, pythonnet, Pillow, certifi, cryptography and their dependencies. Original ONNX Runtime third-party notices are included when supplied by the installed distribution.

React, React DOM, scheduler and Tailwind declare MIT in the frontend lock. Their available notice files, together with build-tool notices, are collected from the installed `node_modules` tree. Application dependencies are installed with `npm ci` for the CI build.

PyInstaller has a bootloader exception; its GPL license does not automatically change the application's license. See the [upstream explanation](https://pyinstaller.org/en/stable/license.html). Other dependency licenses remain applicable.

## Native libraries and external components

| Component | Delivery and license references |
| --- | --- |
| CTranslate2 4.8.2 | Its source is MIT. This does not relicense vendor libraries in its wheel. [Source license](https://github.com/OpenNMT/CTranslate2/blob/v4.8.2/LICENSE). |
| NVIDIA cuDNN | The inspected CTranslate2 wheel includes `cudnn64_9.dll`, version 9.10.2.21. The [versioned NVIDIA SDK terms](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.10.2/reference/eula.html) are preserved as a source snapshot. |
| NVIDIA cuBLAS | Optional setup downloads `nvidia-cublas-cu12` 12.9.2.10 with a pinned hash. Its original wheel license is included in the source notices; binaries are downloaded separately, not added by the notice collector. NVIDIA terms remain distinct from MIT/Apache. |
| Node.js 24.24.0 | Setup downloads the official Windows x64 package from nodejs.org with a pinned hash and keeps only `node.exe` and its `LICENSE` in the app's data folder. It is a separate executable, not part of the PyInstaller package. [License](https://github.com/nodejs/node/blob/v24.24.0/LICENSE). |
| yt-dlp-ejs 0.9.0 | JavaScript bundled in the package and run by Node.js to open YouTube videos. It declares Unlicense, MIT and ISC. [Source](https://github.com/yt-dlp/ejs). |
| PyAV and bundled FFmpeg | PyAV source declares BSD-3-Clause. Its native FFmpeg and codec libraries have separate terms. See the exact-version references below. |
| Python, OpenSSL, SQLite, libffi | The Python runtime's combined license notices are copied from the Python installation used to build. Additional vendor obligations are not replaced by the application's MIT license. |
| Microsoft runtime and WebView2 | SDK/loaders may accompany pywebview; the WebView2 Runtime is checked/prepared on the user's PC. Microsoft components keep their applicable terms. No blanket claim that every DLL is a System Library is made. |
| Intel OpenMP, numeric and codec runtimes | Native dependencies must be considered separately from the Python wrapper's metadata. Available notices and upstream references must be retained when distributing them. |

### PyAV 18.1.1 provenance

The [PyAV v18.1.1 vendor manifest](https://github.com/PyAV-Org/PyAV/blob/v18.1.1/scripts/ffmpeg-8.1.json) selects [pyav-ffmpeg 8.1.3-1](https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.3-1). The Windows x86-64 vendor archive published in that release has SHA-256 `e35e85e109dc1ecca15860a6070d9be6eb366159e4d21833ea214b7f68aa30c1`.

The inspected DLLs report LGPL version 3 or later and list x264/x265 in their configuration. That label alone does not establish the applicable terms for every codec or a commercial license grant. The upstream [source/wheel licensing discussion](https://github.com/PyAV-Org/PyAV/issues/2270) and [FFmpeg legal documentation](https://ffmpeg.org/legal.html) distinguish these cases. Source/build references identify provenance; they do not, alone, establish fulfillment of corresponding-source or commercial-license obligations.

The project does not claim to have purchased a commercial codec license. Resolving the exact redistribution route and complete native notices remains part of release preparation. Do not describe the entire installed package as BSD or MIT based only on PyAV's source metadata.

FFmpeg/ffprobe obtained by setup from Gyan are separate executables outside the PyInstaller package. Setup also accepts an existing installation. The [Gyan release URL](https://www.gyan.dev/ffmpeg/builds/) can change version over time; each downloaded build's notices and terms apply.

## Models downloaded during setup

The weights in this table are not embedded in the installer. Setup obtains them through Ollama or prepares Whisper on the user's computer. The model license texts below were retrieved on 2026-12-03; Ollama tags can change. Text snapshots and their source hashes are recorded in `third_party/sources.json`.

| Resource | License identified | Delivery |
| --- | --- | --- |
| `gemma4:12b` | Apache 2.0 in the queried license layer | Ollama download |
| `qwen3.5:9b` | Apache 2.0 in the queried license layer | Ollama download |
| `qwen3:14b` | Apache 2.0 in the queried license layer | Ollama download |
| `llama3.1:latest` | Llama 3.1 Community License Agreement | Ollama download; fallback when no model is selected |
| Whisper Small conversion | MIT, per [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) | Download/preparation on the user's PC |

The Ollama software and individual model weights have different licenses. Llama's license must not be described as MIT or Apache. Other models selected by the user are subject to their own terms.

## Fonts, YuNet, MODNet and PP-HumanSeg

See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for credits and original font, YuNet, MODNet and PP-HumanSeg notices. Seven fonts use SIL OFL 1.1; Permanent Marker and Schoolbell use Apache 2.0; YuNet (face detection) uses MIT; MODNet (person cut-out) and PP-HumanSeg (head cut-out, without the chair) use Apache 2.0. The three models are small ONNX files that ship inside the package. These texts accompany their assets and are also copied into the notice directory.

## Componentes e avisos de distribuição

O código do ClipPRO permanece MIT. Bibliotecas, componentes nativos, fontes e modelos mantêm suas próprias licenças. Os novos builds incluem `THIRD_PARTY_NOTICES/`, com textos originais, versões, caminhos e hashes. O índice distingue o inventário do ambiente de uma afirmação de que todas as ferramentas sejam redistribuídas no app.

As tabelas acima descrevem bibliotecas incluídas e downloads da instalação. cuDNN/cuBLAS seguem termos NVIDIA; Llama 3.1 tem licença própria. O Node.js 24.24.0 é baixado do nodejs.org na instalação, com a própria licença, como programa separado; o yt-dlp-ejs 0.9.0 vai no pacote (Unlicense, MIT e ISC). Os pesos dos modelos de IA da tabela são baixados separadamente; três modelos pequenos, o YuNet (MIT), o MODNet e o PP-HumanSeg (Apache 2.0), vão dentro do pacote. As licenças originais consultadas e suas origens constam de `third_party/sources.json`.

O PyAV 18.1.1 aponta para o vendor `pyav-ffmpeg 8.1.3-1`. Sua licença BSD não descreve, sozinha, FFmpeg, codecs e runtimes incluídos no wheel. Os links acima documentam a origem e os termos discutidos pelo upstream; não representam uma licença comercial adquirida nem certificação de todas as obrigações de redistribuição. A documentação de fontes correspondentes e dos avisos nativos deve acompanhar a preparação da distribuição.

Este trabalho apenas acrescenta documentos ao empacotamento. Não muda a GPU, os modelos ou o comportamento da instalação/uso; não altera retroativamente a Release 3.2.4. A inclusão dos avisos não implica aprovação da SignPath Foundation. O tratamento dos componentes com termos próprios será apresentado à Foundation na candidatura.
