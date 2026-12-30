<div align="center">
  <img width="224" alt="Serial ClipPRO" src="https://github.com/user-attachments/assets/2953e1f4-7822-4cbd-99e9-09bf8a27694a" />
  <p><a href="https://serialclip.pro"><b><font size="6">Serial ClipPRO</font></b></a></p>

  <p>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/actions/workflows/testes.yml"><img alt="Tests" src="https://github.com/denishark333/SerialClipPRO-Local-AI/actions/workflows/testes.yml/badge.svg?branch=main" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/denishark333/SerialClipPRO-Local-AI?label=Release&color=7c3aed" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/denishark333/SerialClipPRO-Local-AI/total?style=flat&label=Downloads&color=22c55e" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/denishark333/SerialClipPRO-Local-AI?label=Stars&color=eab308" /></a>
    <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/denishark333/SerialClipPRO-Local-AI?label=License&color=06b6d4" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases/latest"><img alt="Windows" src="https://img.shields.io/badge/Windows-x64-0078d4" /></a>
    <a href="#will-it-run-on-my-pc"><img alt="AI" src="https://img.shields.io/badge/AI-Local%20(Ollama)-8b5cf6" /></a>
  </p>

  <p>
    <a href="https://alternativeto.net/software/serialclippro-local-ai/about/?utm_source=badge&amp;utm_medium=referral"><img alt="Serial ClipPRO | AlternativeTo" src="https://alternativeto.net/static/badges/badge-compact-dark.svg" /></a>
    <br />
    <a href="#star-history">Star History</a>
  </p>

  <p>
    <b>English</b> | <a href="README.pt-BR.md">Português</a>
  </p>
</div>

![Five vertical clips made in Serial ClipPRO, playing side by side on phones: a Free Mode video with the social networks scene, a gameplay stream with a webcam, words passing behind and in front of a person, a split-screen podcast, and a sentence spinning around the speaker](assets/readme/17_celulares_en.webp)

**Your stream lives on in every clip.**

Long streams and no time to edit? Serial ClipPRO analyzes your VODs and prepares vertical clips while you are away from your PC. Then you review them and choose what to post.

**Everything runs on your computer:** no account, no subscription, no credits and no limit on VOD hours. If you prefer, picking the clips can also use [another AI](#which-ai-to-use).

## Download

Download the `Serial-ClipPRO-3.7.0-Setup-x64.exe` installer from the [latest Release](https://github.com/denishark333/SerialClipPRO-Local-AI/releases/latest) or from [serialclip.pro](https://www.serialclip.pro/). After the first install, new versions can be installed from inside the app.

> Download the **Serial ClipPRO** installer. The "Source code (zip)" and "Source code (tar.gz)" files are the source code, not the ready-to-use app.

This README follows the code. Whatever has not reached the installer yet is listed in the [Roadmap](#roadmap).

## Will it run on my PC?

| Your computer | What works |
|---|---|
| Graphics card with **10 GB or more** (NVIDIA or AMD) | Everything, with the recommended model (**Gemma 4 12B**) |
| Card with **6 to 8 GB** | Everything, with the light model (**Llama 3.1 8B**) |
| Card with less memory, or no card | The AI runs, but much slower. **My segments** (no AI) works normally |

- **Transcription** uses an NVIDIA card (with the installer's NVIDIA acceleration); on other cards, it uses the processor. If it takes too long on your PC, there is an optional [cloud transcription](#which-ai-to-use).
- **Rendering** uses NVIDIA, AMD or Intel, and the processor if none is available.
- **Without a graphics card**, for reference: on a Ryzen 9 9900X, a recent processor, each hour of analyzed speech should take about 15 minutes of transcription and 25 to 45 minutes of AI. Older processors take longer. Llama 3.1 used about 8 GB of RAM and Gemma 4 12B about 14 GB.
- Windows 10 or 11, 64-bit. Internet is needed to install, download the models and access VODs.

![Runs on your PC: rendering on NVIDIA, AMD, Intel or CPU](assets/readme/07_local_en.webp)

## Which AI to use?

The app comes with **local AI**, and that is all you need to use everything. If your PC is more modest, or if you already have access to another AI, choose it in **First Steps**:

| Tab | What it is |
|---|---|
| **Local AI** (default) | Runs on your PC with Ollama. The speech text does not leave it. |
| **API Key** | Gemini or Nemotron 3 Ultra (experimental), with your own key. |
| **ChatGPT** | Sign in with your account and use the plan you already have, with no key. |
| **Advanced** | Your own OpenAI-compatible address, such as 9Router or LM Studio. |

With the options outside your PC, only **text** goes to the service: the transcribed speech and what you wrote in the curation settings. The video and rendering stay on your computer. Limits and costs are those of each service.

**What about speech transcription?** It is also local by default: Whisper runs on your PC, free and with no limit, and there is nothing to change. For those who prefer it or need it, such as on a PC without an NVIDIA card, **First Steps** lets you use a larger Whisper in the cloud, from Groq, with your own key. Only then does the speech audio leave your computer; the picture does not.

Details are in the [privacy policy](PRIVACY.md).

## Installation and first run

1. Run the installer and choose the language.
2. Under **Components**, select the AI model according to the table above. The installer downloads and sets up everything (FFmpeg, Node.js, Ollama, Whisper): there is nothing else to install.
3. If the **Ollama** window appears, continue with **local use**.
4. Open Serial ClipPRO and start with a short video before a long VOD.

Prefer to go step by step? **View in steps**, at the top of the Pipeline, opens a guided path. **How to Use**, inside the app, explains each feature with images and common questions. Details about installation, folders and updating are in the [full guide](GUIDE.md).

## What the app does

- Processes VODs from Twitch, YouTube and Kick, as well as local videos.
- Finds the best moments across the whole VOD with AI, quoting the line that justifies each clip.
- **My segments:** mark the segments while watching the video, no AI, and join segments from up to 5 videos into a single clip.
- Works with streams in many languages and of any genre; the **What to look for** field tells it what to prioritize.
- Creates vertical 9:16 clips with animated subtitles and a **title on video** suggested by the AI.
- Puts **your own watermark** on every clip. The app adds no mark of its own.
- Gallery with the AI score and **Text to post** (suggested title, description and hashtags).
- Review of each clip (text and framing) and **Editing** with effects, such as **Animated text**, which goes behind the person.
- **Send to CapCut** (experimental): creates a new project there with the clip split into tracks, with the title and subtitles as editable text.
- **Free Mode:** upload the takes you recorded on your phone and the app makes a vertical video on its own, without the silences, with subtitles and with scenes that come from what you say.
- **Video Queue:** add several videos, each with its own choices, and let the PC process them one at a time.
- **From your phone** (optional): scan a QR Code and use the same app in your phone's browser, with the PC doing the work.
- Interface in English or Portuguese, with a light theme, a dark theme or the same as Windows.

The AI helps with the selection. Review the clips and subtitles before posting.

![The same Clip Editing screen split between the dark and the light theme](assets/readme/13_temas_en.webp)

![Gallery of finished clips, each with the AI evaluation](assets/readme/05_curadoria_en.webp)

## Analysis modes

| Mode | How it works |
|---|---|
| **Hybrid** | Combines audio peaks with samples from the whole VOD. Recommended for long streams. |
| **In-depth** | Transcribes and analyzes the entire source. Slower. |
| **Peaks** | Evaluates every one of the most intense moments and keeps the highest-scoring ones. |
| **My segments** | No AI: you mark each segment (3 s to 3 min). Each segment becomes a clip, or they all become a single one. |

In the AI modes, clips are picked by score across the whole VOD, not by the order in which they appear. No mode is guaranteed to find every interesting moment. Processing time depends on the VOD length, the connection, the hardware and the chosen settings.

## Free Mode: from the phone to a finished video

For people who record themselves talking to the camera, with no stream and no VOD:

1. Record in **takes**, one idea at a time. Made a mistake? Record another one and upload only the good ones.
2. In **Free Mode**, on the PC or [from your phone](#from-your-phone), choose the videos and click **Make my video**.
3. Watch it. The app has already cut the silences, joined the takes, made the subtitles and added the scenes.

**The scenes come from your speech.** "Leave a like and subscribe", "follow me on Twitch", "the link is in the description", "it costs 50 dollars", "in 5 minutes", "first… second…", "that's a myth", "before and after", "dropped 30%": each one brings an animation right when the word is spoken, with your name, your platforms and your photo from **Channel Branding**. Don't like one? **Swap** the design, fix the text or **remove** it.

The app recognizes the words, not the meaning of the sentence, and when in doubt it adds nothing. For now, scenes work in Portuguese and English. Each take can be up to 10 minutes long, and the finished video up to 3. Free Mode does not use the curation AI.

## Several videos at once

In the **Video Queue**, add links or files and choose the mode, the number of clips and the framing for each one. They run one at a time, in the order of the list. The app keeps Windows from going to sleep meanwhile, and a problem in one video does not stop the others. The clips go to the Gallery, with a button for each video.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/readme/14_fila_claro_en.webp">
  <img alt="Video Queue with three videos: one done with its clips ready, one processing and one waiting" src="assets/readme/14_fila_en.webp">
</picture>

## From your phone

On the **Phone** page, turn on the access and point your phone's camera at the QR Code: the same app opens in the browser, with nothing to install. You can start a generation, follow it, review and edit the clips with your finger, and send videos from the phone to **Free Mode**. The PC does all the work and needs to stay on with the app open.

The access comes turned off and works inside your network, not over the internet. Picking files from the computer, deleting clips, sending to CapCut, and the keys and accounts stay on the PC only. Tested on an iPhone, with Safari; we have yet to test it on a real Android phone.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/readme/15_celular_claro_en.webp">
  <img alt="The same app on five phone screens: menu, Gallery, Monitoring, Video Queue and Clip Editing" src="assets/readme/15_celular_en.webp">
</picture>

## Framing

Studio Mode sets how the horizontal stream becomes a vertical clip.

**Podcast:** at each camera change, the app looks at the faces: one large face becomes a close-up, two people become split screen. The framing follows whoever moves, and there is nothing to mark.

![Podcast editor: split screen on the wide shot and close-up on the person speaking](assets/readme/02_podcast_en.webp)

**Webcam + Content:** draw the frame around your webcam, whatever its shape. If it moves to another spot, the app finds it again by the face.

![Webcam + content editor with a non-16:9 webcam and the resulting vertical clip](assets/readme/03_webcam_en.webp)

**React:** like Webcam + Content, but the content centers on the face of whoever is in the video.

![A react stream with the person in the video off center and the two clips: in Webcam + Content her face is cut off; in React, centered](assets/readme/08_react_en.webp)

The layout follows each scene: webcam + content, a close-up on the face or content only.

![The three per-scene layouts: webcam + content, close-up and content only](assets/readme/04_cenas_en.webp)

**Without Studio Mode**, choose one of these options:

- **Fill the screen:** the video takes up the whole clip, with the sides cropped.
- **Whole video:** nothing is cropped, on a blurred or black background.
- **Template:** White frame, Black frame or Blurred background, with the title above and the subtitles below. Turn on **Screen crop** to also show a part of the screen, such as the FPS, the minimap or the scoreboard.

## Your branding and subtitles

On the **Channel Branding** page, which has the **Channel** and **Subtitles** tabs:

- **Watermark:** your logo, signature or channel address as a PNG, at the size and position you want. People who find the clip elsewhere know where to watch the stream.
- **Channel profile:** your name, your channel name, the platforms you use and the profile photo. When the transcription gets your channel name wrong, the app spells it right in the subtitles. The platforms and the photo are used in the [Free Mode](#free-mode-from-the-phone-to-a-finished-video) scenes.
- **Subtitles:** eleven fonts, four styles (the whole phrase, the spoken word highlighted, **Power word**, where one word lands big, or **Speech in the scene**, where your speech passes behind you and lands in front), ten colors, size from 50% to 130% and a draggable height.
- **Platform guide:** the **Shorts**, **Reels** and **TikTok** buttons show where each app places its buttons, so the subtitle is not hidden.
- **Title on video:** a line that stays on screen for the whole clip, suggested by the AI, with its own font and five styles: Plain, Sticker, Box, Torn strip and Black bar.

![Channel Branding: the draft in the app with the TikTok buttons drawn as a guide, and the final clip with the subtitle clear of them, on a podcast close-up](assets/readme/09_marca_en.webp)

## Review and effects

In **Clip Review**, each clip opens in two tabs: **① Text and title** (fix subtitles, change the power word, change start and end) and **② Framing** (for that clip only). **Clip Editing** holds the effects: speed, speed ramp, remove part, replay, freeze, zoom, shake, transitions, Rage, arrow, circle, temporary title, animated text and To Be Continued (with your own song). The gallery cards have shortcuts to both.

**Animated text** has eight movements. In five of them, the text goes behind the person. The cut-out is automatic and done on your PC, only for the part with the effect.

In **Speech in the scene** subtitles, the app picks what goes behind your head, what lands in front and on which words the picture moves closer. In Review, you change that sentence by sentence.

![Clip Review editor with the clip start and end bar and the subtitle for the current line](assets/readme/06_legendas_en.webp)

![Clip Editing with speed ramp, glitch, zoom, freeze, flash and slow replay on the timeline, and the same shot of the final clip before and during the zoom](assets/readme/11_efeitos_en.webp)

**My segments** with **Join** builds a single clip from segments of several videos, and **Text to post** suggests a title, description and hashtags in the stream's language.

![My segments with Join turned on: three segments from two episodes in the list and the final clip, a single video](assets/readme/10_trechos_en.webp)

![A clip with the title on screen and the Text to post window with the title, description and hashtags suggested by the AI](assets/readme/12_publicar_en.webp)

**Send to CapCut** (experimental, optional) is for people who like to finish there: the app creates a new project in CapCut for Windows, with the video, webcam, watermark, title and subtitles on separate tracks. Before creating it, a window shows what goes and what is left out, and the clip in the gallery stays ready. Tested on CapCut versions 9 and 10; Serial ClipPRO is not affiliated with CapCut.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/readme/16_capcut_claro_en.webp">
  <img alt="A clip split into layers: video, webcam, branding, title and subtitles, each on its own track" src="assets/readme/16_capcut_en.webp">
</picture>

The **Social • Publish** tab opens the YouTube, TikTok, Instagram, Kick and Twitch sites inside the app, already in the exported clips folder. Posting is always done by you.

See what changed in each version in the [version history](CHANGELOG.md).

## Roadmap

Checked items already work; the others are still ideas or waiting for a test.

**Ready in the code, coming to the installer in the next version**

- [x] **Animated text:** eight movements in Clip Editing, five of them behind the person.
- [x] **Power word:** a subtitle style with one big word in the chosen color.
- [x] **Speech in the scene:** a subtitle style where the speech passes behind the person and lands in front of them, with a zoom on some words.
- [x] **Free Mode:** takes from your phone become a finished video, with subtitles and with scenes that come from the speech.
- [x] **Channel profile:** the channel name spelled right in the subtitles, your platforms and the profile photo.

**Under consideration**

- [ ] Undo and redo in Clip Editing.
- [ ] Automatic draft in Review and Editing.
- [ ] Canceling an Apply in progress.

**Where you can help**

- [ ] Test the phone access on a real Android device.
- [ ] Test rendering on AMD and Intel graphics cards ([issue 5](https://github.com/denishark333/SerialClipPRO-Local-AI/issues/5)).
- [ ] Write the first tests, if you want to get started with the code ([issue 3](https://github.com/denishark333/SerialClipPRO-Local-AI/issues/3) and [issue 4](https://github.com/denishark333/SerialClipPRO-Local-AI/issues/4)).

There are no dates: the order may change, and an idea under consideration may not make it in. Have a suggestion? Open an [Issue](https://github.com/denishark333/SerialClipPRO-Local-AI/issues).

## Common problems

**Windows shows "Windows protected your PC" (SmartScreen).**
The installer does not have a paid code-signing certificate yet. Click **More info** and **Run anyway**. Download only from this repository's Releases or from [serialclip.pro](https://www.serialclip.pro/), and check the SHA256 published in the release notes.

**My antivirus blocked the app.**
Packaged Python apps are often flagged as a false positive. If you downloaded from the official sources, restore it from quarantine and add an exception for the Serial ClipPRO folder.

**"Local AI Engine Unavailable" or Ollama "Closed".**
The app opens Ollama when it starts, which takes a few seconds. If the message stays, open **Ollama** from the Start menu.

Other cases (YouTube asking for verification, a full disk, a live stream link) are in the [full guide](GUIDE.md#common-problems). Still stuck? Click **Report a problem** in the sidebar and paste the **Copy diagnostics** text into the Issue.

## Support the project

If Serial ClipPRO helps your routine, you can support its development:

- [Support via PayPal](https://www.paypal.com/donate/?business=6KXEQHVYHLLQ8&no_recurring=0&item_name=Host%2FVPS&currency_code=BRL)
- [Support via Pix — LivePix](https://livepix.gg/serialhealer) (Brazil)
- [Support via Ko-fi](https://ko-fi.com/serialhealer)

<div align="center">
  <p><b><font size="6">Support is Voluntary</font></b></p>
  <p><i><font size="6">All funds raised will be used to carry out the code signing process using a digital certificate issued by a Certificate Authority (CA) trusted by Microsoft.</font></i></p>

</div>

# Development

A local app that turns files and VODs from Twitch, YouTube and Kick into vertical clips. React interface, FastAPI API, yt-dlp, FFmpeg, faster-whisper and Ollama.

## Running from source

Development requires Python and Node; processing requires FFmpeg/ffprobe on the PATH and Ollama with at least one model (`llama3.1` by default; `gemma4:12b` recommended). With an NVIDIA card, install `nvidia-cublas-cu12` in the environment to transcribe on the GPU.

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
venv\Scripts\python.exe main.py
```

Open http://127.0.0.1:8765. For development with hot reload, keep the backend running and run `npm run dev` in `frontend`. To stop, press **Ctrl+C** in the `main.py` terminal and wait for the prompt to return.

### Tests

The tests use synthetic media generated by FFmpeg and simulate the network, yt-dlp and the AI models, so they download nothing and load no model.

```powershell
$env:CLIPPRO_DATA_DIR = "$env:TEMP\clippro-testdata"
$env:CLIPPRO_IDIOMA = "pt-BR"
python -m unittest discover -s tests
```

The same suite runs on GitHub Actions on every push and pull request.

### Installer

Prepare an x64 Python environment named `build-env` with `pip install --require-hashes -r requirements-build.lock.txt`, install Inno Setup and run `scripts/build_installer.ps1`. The installer, its SHA256 and its signature (`.sig`) go to `dist/installer/`.

How the pipeline, curation, studio, updater, folders and API work: see the [technical details in the full guide](GUIDE.md#technical-details). To contribute, see the [contributing guide](.github/CONTRIBUTING.md).

---

## Code signing policy

Official downloads are published in this repository's Releases and linked from [serialclip.pro](https://www.serialclip.pro/). Version 3.7.0 uses an Ed25519 signature for in-app updates; it does not have a Windows Authenticode signature. SignPath Foundation signing is being prepared and is not yet approved. See the [Code signing policy](.github/CODE_SIGNING.md) and the [application privacy policy](PRIVACY.md).

The manual [Installer validation workflow](.github/workflows/build-installer.yml) produces an unsigned test installer and build evidence from a `main` commit. It does not publish Releases or use the maintainer's private signing key.

## Star History

<a href="https://www.star-history.com/?repos=denishark333%2FSerialClipPRO-Local-AI&amp;type=timeline&amp;releases=&amp;legend=bottom-right">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=denishark333/SerialClipPRO-Local-AI&amp;type=timeline&amp;theme=dark&amp;legend=bottom-right" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=denishark333/SerialClipPRO-Local-AI&amp;type=timeline&amp;legend=bottom-right" />
    <img alt="Serial ClipPRO star history chart" src="https://api.star-history.com/chart?repos=denishark333/SerialClipPRO-Local-AI&amp;type=timeline&amp;legend=bottom-right" />
  </picture>
</a>

## License

Code under the [MIT](LICENSE) license: free to use, modify and redistribute, including commercially, as long as the copyright notice is kept. Third-party components remain under their own licenses; see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). The bundled fonts use the SIL Open Font License 1.1 or the Apache License 2.0; credits and full licenses are in [assets/fonts](assets/fonts).

Developed by **SerialHealer**.
