# Serial ClipPRO: full guide

[English](GUIDE.md) | [Português](GUIDE.pt-BR.md)

The [README](README.md) introduces the app. This guide holds the details: every option, the folders, updating, common problems and how the app works inside.

# Using the app

## Your watermark

Every clip can carry your channel's identity. When a clip is shared or reposted, your name goes with it, so people who find it elsewhere know where to watch the full stream.

- **Your image, not the app's:** use your logo, a signature or your channel address as a PNG. With a transparent background, it sits over the video without a box around it. Serial ClipPRO adds no mark of its own.
- **Set it up once:** in **Channel Branding**, under **Channel**, upload the PNG (up to 5 MB and 4096 × 4096 pixels). Uploading turns the watermark on.
- **Size and position:** adjust the width on the simulation. In the **Between** position, the watermark follows the split between webcam and content; in **Manual**, you choose the horizontal and vertical position; **Top** keeps it fixed at the top. With the **Podcast** framing, it always uses **Top**.
- **Click Save branding:** it applies to every new run. **Clip Review** keeps the watermark saved with that clip. Clips already generated are not changed.

To turn it off, uncheck **Apply branding to clips** and save; the image stays saved for later.

## Channel profile

Still under **Channel**, the app keeps who you are:

- **Your name or nickname** and **Channel name**: when you mention your channel and the transcription gets it wrong, the app writes the name your way in the subtitles and in the scenes, in every mode. Someone else's channel stays as it was heard. It applies to the next videos.
- **Your channels:** click the logos of the ones you use: Twitch, YouTube, Kick, Instagram, TikTok and Facebook. The field on each one is only for a different name on that platform; empty, the channel name is used.
- **Profile photo:** an image up to 15 MB, which you drag and zoom to adjust the round crop.

The platforms and the photo show up in the [Free Mode](#free-mode) scenes. Without the photo, those scenes show your face, taken from the video itself.

## Subtitle customization

In **Channel Branding**, under **Subtitles**, choose the subtitle appearance independently of the watermark:

- **Eleven fonts:** Bangers, Anton, Oswald, Space Grotesk, Orbitron, Audiowide, Freckle Face, Permanent Marker, Schoolbell, Sora and Edu QLD Hand. The examples show the chosen subtitle style.
- **Four styles:** Classic shows the whole phrase at once; Highlight makes the word being spoken 22% larger; Power word shows the sentence small and white, word by word with the speech, and one big word in the chosen color; Speech in the scene puts the speech inside the picture, with sentences behind the person and sentences in front. All of them keep the outline and shadow for readability.
- **Power word:** the app picks the longest word in the sentence, leaving out the very common ones, and a proper name of two or three words counts as one. You can change the word in Clip Review. The **Glow** switch, next to the colors, shows only in this style and lights up the big word.
- **Speech in the scene:** each sentence has one big word, in the chosen font and color, and the others smaller, in brush lettering. One sentence passes behind the head and the next one lands in front. The app decides from the framing and from where the head is: with no space above it, or with nobody in the video, the sentence stays in front. To go behind, it cuts the person out on your PC, with the same models as Animated text, which is why the clip takes longer to be ready.
- **Zoom in Speech in the scene:** on a few power words, about one every 6 seconds, the picture moves closer to the person. In Webcam + Content only the webcam grows; with the person in full screen, the whole picture does. If they are already close to the camera, the zoom gets smaller or does not happen. The **Zoom** switch is next to the colors, only in this style, and starts on.
- **Ten colors** and **size from 50% to 130%**. Below 100%, the whole subtitle shrinks, letters and width, and stays centered; above 100%, only the letters grow. The selection cards keep a fixed example size; the simulation follows your adjustments.
- **Bottom, Between, Top and Automatic:** Bottom and Top keep subtitles at the chosen edge. Between uses the webcam/content seam, falling back to the bottom without a webcam or in close-up shots. Automatic keeps subtitles at the bottom in Webcam + Content and React. In Podcast, both Between and Automatic follow the shot: at the seam in split screen and at the bottom in close-up. In Speech in the scene, the position applies to the sentences in front: Automatic picks it from the framing (at the seam, with the webcam on top; at the chest, with the person in full screen) and, with Top, the app keeps them all in front.
- **Custom:** drag the subtitle up or down in the simulation (or use the arrow keys) to place it at any height, between 5% and 95%, in every layout, Podcast included. It is saved when you release it.
- **Platform interface:** the **Shorts**, **Reels** and **TikTok** buttons above the simulation draw where each app shows its controls, captions and button column, and a message says whether the subtitle is clear. It is only a guide: it does not change the clip. Reels covers Instagram and Facebook.
- **Subtitles in clips:** the switch next to the title turns burned-in subtitles off in new clips and in Clip Review. Transcription still runs, because curation depends on it, and your subtitle choices stay saved.
- **Automatically saved:** subtitle choices apply to new runs and when applying **Clip Review**, including older clips. They work with branding turned off. Changing them during a run affects the next run. Saving the watermark still uses **Save branding**.

Bangers, yellow, 100% and Automatic remain the defaults. Choosing another appearance does not change an existing video until you regenerate it.

**Title on video:** in the card of the same name, under **Channel**, the **Title in clips** switch turns on a line that stays on screen for the whole clip. It starts off. The curation AI suggests each clip's title, and the suggestion is kept even with the switch off. Pick the color and size in the card and drag the title in the simulation to change its height. Each clip's title is changed or cleared in **Clip Review**.

- **Title font:** by default it is the same as the subtitles; choose another one if you like.
- **Title style:** **Plain**, **Sticker**, **Box**, **Torn strip** or **Black bar**. The title color becomes the color of the text (Plain and Sticker), the box, the strip or the highlighted word on the bar. On the box and the strip, the text comes out black or white, whichever reads better.
- **Highlighted word on the bar:** the app uses the longest one. In Review, click another word to change it for that clip.
- **ALL CAPS:** applies to every style.

## Installation and first run

1. Download the installer from **Releases** and run it, then choose the language (English or Portuguese). The app opens in the same language, and you can switch it later with **PT | EN**.
2. On the **Components** page, choose:
   - **AI models:** select one or more. **Gemma 4 12B** is recommended (needs ~10 GB of video memory); **Llama 3.1 8B** is the lightest. If none is selected, Llama 3.1 is installed.
   - **NVIDIA acceleration (CUDA):** ~4x faster transcription on NVIDIA cards (528 MB download). Selected by default when an NVIDIA card is present.
   - The essential components (app, FFmpeg, Node.js, Ollama, Whisper, WebView2 and curl_cffi) are always installed.
3. Wait for setup to finish: the bar shows each download and check.
4. If the **Ollama** welcome window appears, continue with **local use**. Cloud models are not needed.
5. When it finishes, open Serial ClipPRO from the installer or from the shortcut it created.

After that, just open the **Serial ClipPRO** shortcut. Other models can be installed later with `ollama pull model-name` and selected in **First Steps**.

### Choosing the curation AI

The AI card in **First Steps** has four tabs. Opening a tab that is already set up starts using that AI. During a generation, switching is refused.

- **Local AI** (default): the Ollama models installed on your PC.
- **API Key:** choose a Gemini model or Nemotron 3 Ultra, create the key on the service's website and paste it into the app. It is only saved if it answers a test. Nemotron is experimental: NVIDIA's free access is for testing and evaluation only, without personal data, and it is worth checking the titles it suggests.
- **ChatGPT:** click **Continue with ChatGPT** and sign in on OpenAI's page, in the browser. Curation uses your plan's limit; if it runs out, the generation stops with a notice.
- **Advanced:** for those who already use a program with an OpenAI-compatible address, such as 9Router or LM Studio. Enter the address, the model (**Find models** lists the available ones) and the key, if there is one. `http` addresses work only on this PC and on your home network; outside it, only `https`.

Ollama's cloud models show a **cloud** badge. Whenever the AI in use is outside your PC, a notice appears near **Start Generation**. What is sent is described in the [privacy policy](PRIVACY.md).

### Speech Transcription

The **Speech Transcription** card, in **First Steps**, comes set to **On This PC**: Whisper runs on the computer, free and with no limit, and nothing needs to be changed.

For those who prefer it or need it, such as on a PC where transcription takes too long, the **In The Cloud (API Key)** tab uses a larger Whisper, from Groq, with your key. Create the key on their website and paste it into the app, which tests it before saving. The speech audio goes to Groq, without the pauses; the picture does not. The same audio is not sent again and, if your account's hourly limit runs out, the app shows a countdown and continues on its own. To go back, just open **On This PC**.

### During setup

- An internet connection is required.
- The models are several GB to download and need free disk space.
- Windows may ask for permission to install components.
- If the network fails, retry in the installer or use **Prepare or repair Serial ClipPRO** in the Start menu.
- If a restart is requested, restart the computer and use that same shortcut to finish.
- Setting up Whisper may take a few minutes.

Python and Node.js do not need to be installed on the target computer: setup downloads a Node.js copy used only by the app, without touching one you already have.

## First test

Start with a short video before processing a long VOD:

1. Choose the analysis mode, at the top of the Pipeline panel.
2. Enter a VOD link (Twitch, Kick or YouTube) or select a local file. Streams that are still live are not accepted. Under **Advanced settings**, choose the stream language.
3. Adjust the framing and branding if you want.
4. Start processing.
5. Review the videos in the gallery and export your favorites.

Prefer to go step by step? **View in steps**, at the top of the Pipeline, opens a guided path (Source, Format, Analysis and Moments); **Full panel** goes back to the usual screen. Monitoring shows a time forecast for your machine, based on its latest runs.

Keep the computer on while processing. The app keeps Windows from sleeping during a run; the screen can still turn off.

## Video Queue

To process several videos without staying around, open **Video Queue** in the sidebar.

1. Paste a link in each field or choose files. You start with three fields, and **One more field** opens others, up to 10. The list holds up to 100 videos.
2. Click a field to choose the mode, the number of clips, the advanced settings and Studio Mode for that video only. **Use in the other fields** copies the choices.
3. Click **Start queue**.

The videos run one at a time. Meanwhile, you can add others and reorder, adjust or remove the ones still waiting. **Pause after this video** finishes the current one and stops; **Stop now** interrupts it right away, and that video starts over later. The **Channel Branding** saved when you start is used for the whole queue.

A video with a problem goes to **Already processed** with the reason, and the queue moves on. If the internet drops, it gets one more try after about 10 minutes. The queue only stops when the problem affects every video, such as the AI being down, a full disk or YouTube refusing the downloads. The list is saved: if the app closes, open it and click **Start queue**.

## Free Mode

For people who record themselves talking to the camera. You upload the takes, and the app gives back a vertical video, ready for Shorts, Reels and TikTok. It does not use the curation AI.

1. In the sidebar, open **Free Mode**, on the PC or [on the phone](#using-it-from-your-phone), and choose the videos. You can select several at once.
2. Hold and drag to change the order, and check the **Spoken language**.
3. Click **Make my video**. The app cuts the silences, joins the takes, makes the subtitles, looks for scenes in the speech and saves the video to the Gallery.

**Takes:** up to 30, each up to 10 minutes and 8 GB. The finished video goes up to 3 minutes, without the silences. A take recorded sideways works too: the app follows the person in the vertical frame or, if they do not fit, shows the whole picture on a blurred background. HDR videos, such as the ones from an iPhone, get their colors converted so they do not look washed out.

**The scenes and what brings them:**

| Scene | Examples of what you say |
|---|---|
| **Like and subscribe** | "leave a like", "subscribe to the channel" |
| **Your channels** | "follow me on Twitch" shows only that one; "follow my socials" shows them all |
| **Links in the description** | "the link is in the description" |
| **Number** and **Measurement** | "it costs 50 dollars", "it is 6 feet tall" |
| **Introduction** | "my name is…", "I'm Peter from the channel…" |
| **Time and date** | "in 5 minutes", "on March 15" |
| **List** | "first… second… third…" |
| **Right and wrong** | "that's a myth", "that's true" |
| **Comparison** | "before and after" |
| **Up or down** | "dropped 30%" |
| **Topic objects** | games, travel, movies, music, championships |

These are only examples: there are other ways to say each one. The app recognizes the words, not the meaning of the sentence, and when in doubt it adds nothing. For now, scenes work in Portuguese and English; in other languages, the video comes out with the cuts and the subtitles. Each piece of information shows up only when the word is spoken.

**Once it is ready,** the **Scenes the app added** list shows each one. **Swap** offers other designs and lets you fix what is written, **Remove** leaves the video without it and **Put back** undoes that. The app remakes the video on its own. The result is a clip like any other: it opens in **Clip Review** and in **Clip Editing**, with the subtitles, logo and color from your **Channel Branding**.

**On an iPhone,** the phone itself gets each video ready before handing it to the browser, and with long ones that takes a while. Only then does the upload to the PC start, with a percentage for each take. Keep the screen on until the uploads finish; while the video is being made, you can lock the phone.

The app works with copies of the takes, which stay on your PC until you click **Remove all**. **Clear cache** does not touch them, and the original videos stay where they are.

## Using it from your phone

The same app opens in your phone's browser, with nothing to install. The PC does the work and needs to stay on, with the app open (it can be minimized). It is optional and comes turned off.

1. In the sidebar, open **Phone** and turn on **Phone access**. If Windows asks about the firewall, click **Allow**.
2. Keep the phone on the Wi-Fi of the same router as the PC. The PC can use a cable.
3. Point the camera at the QR Code and tap the link.

What you change on the phone shows up on the PC, and the other way around. Each QR Code lasts 2 minutes and works for one phone; under **Your phones** you see up to 10 devices and can disconnect any of them. It does not work over the internet, and the connection is not encrypted: use it only on networks you trust.

These stay on the PC only: picking files from the computer, deleting clips, sending to CapCut, AI keys and accounts, **Clear cache** and updates. A file already chosen on the PC can be used from the phone. Tested on an iPhone, with Safari; we have yet to test it on a real Android phone.

## Where are the files?

The program is installed in `%LOCALAPPDATA%\Programs\Serial ClipPRO\`. Your data is kept separately in:

`%LOCALAPPDATA%\Serial ClipPRO\`

Paste this path into the File Explorer address bar.

| Folder | Contents |
|---|---|
| `Cortes_Prontos` | Videos shown in the gallery. |
| `Cortes_Exportados` | Copies of clips exported in bulk. |
| `transcricoes` | Cache of transcripts, samples, audio maps and curation. |
| `relatorios_curadoria` | Analysis reports. |
| `cache_revisao` | Source files for reviewing and editing clips, with the person cut-out used by Animated text. |
| `marca` | Channel logo, profile photo and branding settings. |
| `livre` | Copies of the Free Mode takes and the video shown on its page. |
| `fila` | The Video Queue list and the branding used in it. |
| `logs` | Diagnostic logs. |
| `fontes` | Fonts used in the subtitles and the title. |
| `audios_efeitos` | Audio files you chose for the To Be Continued effect. |
| `tools` | FFmpeg, Node.js and, if installed, NVIDIA acceleration. |
| `atualizacao` | Installer downloaded by the in-app updater; deleted automatically after the update. |

Every clip rated by the AI shows a 0 to 10 score in a circle (red from 0 to 3, yellow from 4 to 7, green from 8 to 10), calculated from the interest, clarity and payoff scores; rest the mouse on the video, or click the score, to open the preview with those scores, what happens and the key line, and **Sort by score** puts the best first (Clip Review follows the same order). Automatic suggestions and older clips have no score.

Deleting a clip from the gallery does not delete copies already exported. The **Download** button lets you choose where to save a single video.

## Social media

The **Social • Publish** tab opens the official YouTube, TikTok, Instagram, Kick and Twitch sites in a window inside the app. You sign in once and the login is saved; the **Logged in** badge shows the platforms with a saved session. When you upload, the site's file picker already opens in the **Cortes_Exportados** folder, and publishing ends on the site itself. BiliBili shows up as **Coming soon**.

For the title, description and hashtags, use **Text to post** on each clip in the gallery: the AI suggests them in the stream's language, you edit and copy. The text is saved with the clip.

Logging in and posting are done manually on the platforms' websites. The app does not post automatically.

If a platform refuses to log in inside the built-in window, use **Open in browser**.

## Updating

**From inside the app (3.0.1 and later):**

1. Next to the version, at the top of the app, is the **Check for Updates** button. The app checks quietly on its own when it opens and every 6 hours: when there is a new version, the button lights up green and shows **Update X available**. Click it (or click **Check for Updates** at any time).
2. Read what changed, in the release notes in the interface language, and click **Download update**.
3. When the download is verified, click **Install now**. The app closes, the installer shows its progress and Serial ClipPRO reopens on its own.

The automatic check only asks GitHub whether there is a new version; nothing is downloaded or installed without your click. Installing is blocked while a clip is being processed, reviewed or previewed.

**Manually (needed once to go from 3.0.0 to 3.0.1):**

1. Wait for processing to finish and close the app.
2. Download the new version's installer from **Releases**.
3. Run the installer.

Updates replace the previous version in place (one installation, one shortcut) and keep your videos, settings and models. Check the Release notes for any version-specific instructions.

## Common problems

**Windows shows "Windows protected your PC" (SmartScreen).**
The installer does not have a paid code-signing certificate yet, so Windows does not recognize the publisher. Click **More info** and then **Run anyway**. Download only from this repository's Releases or from [serialclip.pro](https://www.serialclip.pro/). To be sure the file is the original, compare its SHA256 with the one in the release notes (`Get-FileHash` in PowerShell).

**My antivirus blocked or removed the app.**
Apps packaged with PyInstaller (Python) are often flagged by heuristic detection, a false positive. If you downloaded from the official sources above, restore the file from quarantine and add an exception for the Serial ClipPRO folder. You can also report the false positive to your antivirus vendor.

**The top of the app shows "Local AI Engine Unavailable", or Ollama shows "Closed".**
Ollama is not running. The app opens Ollama when it starts, which takes a few seconds; if the message stays, open **Ollama** from the Start menu. If you do not want the app to open or close Ollama, turn the option off in the AI card in **First Steps**. If Ollama shows **Model missing** (yellow), the model chosen in **First Steps** is not installed: choose another one there or install it with `ollama pull model-name`.

**When applying a review, the app says the video is open in another program.**
While a player or editor is using the file, Windows does not allow it to be replaced. Close the program and apply again: the window reopens with your changes.

**The AI outside my PC stopped because of a limit, credit or key.**
The app shows the reason. Blocks already analyzed are kept: once it is sorted out with the service, generate the same video again and the analysis continues from them. If you prefer, go back to **Local AI** in **First Steps**.

**The phone does not open the QR Code page.**
It is almost always one of these four things:

- **Firewall:** in the Windows Start menu, search for "Allow an app through Windows Firewall" and check the Private and Public boxes for Serial ClipPRO.
- **Guest network:** it does not let one device see another. Use the router's main network.
- **Repeater or second router:** it may create another network. Connect the PC and the phone to the same device.
- **Mobile data:** if the phone insists on using 4G or 5G, turn off mobile data while scanning the code.

**YouTube asks to confirm you are not a bot.**
YouTube has temporarily blocked your network, usually after many requests in a row or when using a VPN. It is not a problem with the video: try again later or on another network, or download the video and use the **File** tab.

**"Low free space" or "the disk filled up".**
The app checks the free space before starting. Use **Clear cache**, in the sidebar, (Review bases are usually the largest part) or free up space on the disk that holds the app's data. Clips that were already finished are kept.

**A live stream link is not accepted.**
The app works with complete videos. When the stream ends, use the VOD link, for example `twitch.tv/videos/…` or `kick.com/channel/videos/…`.

Did not find your problem here? See below how to report it.

## Issues and suggestions

The project is under development. To report a problem, open an **Issue** in this repository; the **Report a problem** button, in the app's sidebar, opens the form directly.

The quickest way: in the app, click **Copy diagnostics** (next to Monitoring, or in the **Hardware & Folders** panel, in First Steps) and paste the text into the Issue. It already includes the version, Windows, processor, RAM, graphics cards, AI model, free space and the latest lines of `errors.log`, without your user folder or signed links. Then add:

- Video source and analysis mode used.
- The step where the problem happened.
- The error message and, if possible, a screenshot.

For installation problems, check:

`%LOCALAPPDATA%\Serial ClipPRO\instalacao.log`

For problems updating from inside the app, also check `%LOCALAPPDATA%\Serial ClipPRO\logs\atualizacao.log`.

Review logs before posting them and remove personal information, tokens or private URLs.

# Technical details

## Running from source: details

The commands to run and test the app are in the [README](README.md#running-from-source).

Open http://127.0.0.1:8765. For development with hot reload, keep the backend running and run `npm run dev` in `frontend`; open the URL Vite shows. Under **File**, click **Choose video** to open the Windows file picker (also in local browser mode); the video is used in place, with no upload or copy. Under **Link**, paste the URL into the text field.

Closing the browser tab does not stop the server. To stop it, press **Ctrl+C in the terminal running `main.py`** and wait for the prompt to return before starting again. Shutdown asks the pipeline to cancel and waits for tasks to finish; model calls may take a while to respond. If the port is busy, startup reports the conflict without opening another tab. On desktop, close the window after processing finishes or is cancelled; reviews and previews also block closing while they are running. Force-quitting from Task Manager does not guarantee that subprocesses and temporary files are cleaned up.

`CLIPPRO_DATA_DIR` keeps the test data out of the project folder. The assertions check the Portuguese messages, so `CLIPPRO_IDIOMA` sets that language whatever the Windows language is. The same suite runs on GitHub Actions on every push and pull request. Tests that need FFmpeg are skipped when it is not on the PATH.

## Installer - Windows x64

Distribution uses a single `Serial-ClipPRO-X.Y.Z-Setup-x64.exe` (Inno Setup). The components page shows the essential components (fixed) and the options: AI models and NVIDIA acceleration. After copying the files, the wizard runs `bootstrap.ps1` without a console, with `-Modelos` and `-Gpu`; the script emits `@@PROGRESSO|pct|message` lines, which the wizard uses for its progress bar.

- Models are downloaded through the Ollama API; if Ollama is too old for a model, it is updated and the download is retried. The strongest of the chosen models becomes the curation model (`config_ia.json`).
- yt-dlp needs a JavaScript runtime to open YouTube videos: setup downloads the official Node.js package (pinned version and SHA256) and extracts only `node.exe` and its license into `tools/node`, outside the PATH. It runs for about a second per video. If the download fails, setup continues; from source, a Node.js 22+ or Deno on the PATH is used.
- NVIDIA acceleration downloads the official `nvidia-cublas-cu12` package from PyPI (pinned SHA256) and extracts only `cublas64_12.dll` and `cublasLt64_12.dll` into `tools/cuda`; CTranslate2 already ships cuDNN.
- The **Prepare or repair** shortcut runs the same setup; with no choice made, it keeps the model already configured.

The program lives in `%LOCALAPPDATA%/Programs/Serial ClipPRO/`, separate from the data in `%LOCALAPPDATA%/Serial ClipPRO/`. Updates and uninstalling keep videos, settings and models. Close the app after operations finish or are cancelled before updating.

To build, prepare a stable x64 Python environment named `build-env`, install `requirements-build.lock.txt` (`pip install --require-hashes -r requirements-build.lock.txt`: each package is checked against its SHA-256; after changing a version, run `scripts/travar_hashes.py`), install Inno Setup and run `scripts/build_installer.ps1`. The output, its SHA256 and its signature (`.sig`) go to `dist/installer/`. Each public release needs to be validated on a clean Windows install first.

### In-app updates

The **Check for Updates** button queries the latest GitHub Release (`/api/atualizacao/*`, `core/atualizacao.py`). The header calls `/api/atualizacao/verificar` quietly 5 seconds after opening and every 6 hours, and only lights the button up when there is a new version; downloading and installing depend on the click in the modal. Release notes are shown as Markdown (`NotasMarkdown.jsx`), only in the interface language (the part after `<a id="english"></a>` is the English one). The installer is downloaded to `atualizacao/` in the data folder and accepted only with a valid Ed25519 signature over its version, file name and SHA-256; the public key is embedded in the app. After the download, the app starts the installer with `/SILENT /ATUALIZACAO=1` and closes. In that mode the installer waits for the app to exit (`InitializeSetup` in `ClipPro.iss`), runs `bootstrap.ps1` as a repair (without `-Modelos`, so the model chosen in the app is kept) and only then reopens the app: the setup step opens and closes Ollama, and would close the app's. Every installation deletes `_internal` before copying, so no libraries from the previous version are left behind. The new version deletes the downloaded installer when it opens.

Each Release (tag `vX.Y.Z`) must attach the installer **and** its `.sig`; without the signature, the app sends the user to the Release page. `build_installer.ps1` signs with the private key from `CLIPPRO_CHAVE_ATUALIZACAO` or `%USERPROFILE%\.serialclippro\chave-atualizacao.pem`, which never goes into the repository (`scripts/chave_atualizacao.py gerar` creates the key pair; the app also trusts a backup key kept offline, created with `gerar reserva`, so updates keep working if the main key is ever lost; `-SemAssinatura` skips signing for local tests only).

The installer verifies the signatures of the Microsoft/Ollama installers and the SHA256 of FFmpeg, Node.js and the NVIDIA package. It does not change Defender exclusions or turn Defender off. It writes diagnostics to `instalacao.log`, `self-test.json` and `models-setup.json` in the data folder.

The desktop app blocks closing while the pipeline is running: cancel and wait before closing. A second desktop instance using the same data folder is refused. `CLIPPRO_DATA_DIR` lets you choose a different data directory; in development, data lives in the project root.

## Local processing and hardware

By default, transcription and AI analysis use **Whisper and Ollama on your computer**. The analysis can use [another AI](#choosing-the-curation-ai); transcription only leaves your PC if you turn on [cloud transcription](#speech-transcription); rendering is always local.

- With **NVIDIA acceleration** installed, Whisper transcribes on the GPU; without it, or without an NVIDIA card, it uses the CPU.
- The curation AI model runs in Ollama; Gemma 4 12B needs ~10 GB of video memory to run fully on the card.
- Rendering tries NVIDIA NVENC, then AMD AMF, then Intel QuickSync and, if none is available, the CPU.
- Without a graphics card, estimated per hour of analyzed speech from measurements on a Ryzen 9 9900X (a recent processor): transcription in about 15 minutes; Gemma 4 12B in about 24 minutes with 12 cores and 45 with 4; Llama 3.1 8B in about 27 and 39. Older processors take longer.
- The model selector in **First Steps** checks the video memory of NVIDIA and AMD cards to recommend a model.

Local processing still needs the internet to download models, access VODs and open the social platforms.

## Modes and cost

- **Hybrid:** scans the audio and combines peaks with time coverage. Up to 40 samples of 90 seconds by default (60 minutes of audio to transcribe). It can miss events outside the samples. If the source (without the skipped opening) fits that limit, it is transcribed whole, continuously, with no samples. In longer ones, a clip that touches the edge of a sample gets 30 more seconds of transcript past it, to finish the sentence. The sample limit is separate from the limit on generated clips.
- **Peaks:** one sample per audio peak; all of them are evaluated and clips are picked by score.
- **In-depth** (`contexto` in the API): prepares and transcribes the whole source in chunks; costs more CPU and media reading.
- **My segments** (`manual`): no scan and no curation; each marked segment becomes a clip and only that segment is transcribed, for the subtitles. A file with no audio is accepted. With `juntar`, the segments (from one or more local videos, up to 5 videos and 3 minutes in total) are cut, normalized to the first video's size, frame rate and audio, and joined into a single video (`core/montagem.py`), which then goes on as a single segment; the join points are kept in the review source and show as dashed lines on the Clip Editing timeline.

The scan covers the whole source, even without saving the full VOD; ffmpeg writes its position with `-progress`, and the bar moves from 15% to 25% while the scan runs. On Twitch, analysis uses the audio-only variant; on Kick, the lowest video quality (same audio). The audio map, transcribed samples and evaluated chunks are cached: running the same VOD again only redoes what changed (the map is rebuilt if the VOD grew).

Each clip is then extracted from the source. If the download makes no progress for 60 seconds (for example, a dropped connection to the CDN), FFmpeg is stopped and the whole stretch is downloaded again, up to 3 attempts, so a network hiccup does not hang or break the run. Extraction starts a few seconds before the clip and cuts exactly after decoding: video and audio from separate sources (as on Twitch) come out in sync.

Curation sends each chunk to the configured model along with the stream language and the priorities from the **What to look for** field. The response follows a JSON schema; each moment's key line is checked against the transcript, if it is right next to the clip, the clip extends to include it; short moments are expanded with the neighboring speech, adjacent candidates are merged and boundaries are snapped to complete sentences and pauses. A clip aims at up to 90 seconds and only goes past that, up to 120, to finish the sentence in progress. If the AI approves nothing, the app suggests segments for review based on neutral signals (provided terms and focus, exclamations, questions, repetition, fast speech). With Ollama on your PC, each chunk has up to 9 minutes to be evaluated; with services over the internet, 3. A chunk that runs out of time is not retried, and the analysis moves on to the next.

Final rendering and subtitle review try NVIDIA NVENC, then AMD AMF (`h264_amf`), then Intel QuickSync (`h264_qsv`) and, if all of them fail, the CPU with libx264; an encoder that fails is not retried during the session. If an encoder gets stuck (2 minutes without a new frame), it is stopped and the next one takes over; a render that is only slow is not interrupted. Audio is normalized in two passes to -14 LUFS. The Ollama/Whisper steps check for cancellation at the available points; not every call is interrupted instantly.

Before preparing the media, the pipeline checks that the AI in use responds: with Ollama, that the model is installed; with services, the key or account and the model. Technical failures are not presented as editorial rejection; only chunks that were never evaluated make the curation partial.

## Studio and branding

With **Studio Mode off**, there are three vertical clip options: **Fill the screen** (sides cropped), **Whole video** (on a blurred or black background) and **Template**. The preview phone shows how the clip will look.

- **Templates:** **White frame**, **Black frame** and **Blurred background** show the whole video, centered, with the title in the space above and automatic subtitles in the space below. A subtitle position chosen in Channel Branding is respected. On the frames, a Plain title comes out black or white, with no outline, so it shows on the background.
- **Screen crop:** turn on the switch to show a part of the screen (FPS, minimap, chat, scoreboard) above the video, from start to end of the clip. Place the pink frame on the video and resize it from the corner. It works only in the templates.

The paragraphs below cover the preview, the watermark and **Studio Mode on**.

The studio preview joins **6 stretches of 10 seconds** spread across the VOD (at 10%, 26%, 42%, 58%, 74% and 90%), so the framing can be checked in different moments of the stream, such as different cameras in a podcast. Short or unknown-length sources fall back to a single stretch (30:00 on Twitch, minute 1 for other sources).

Framing uses percentages of the original image. The preview follows the source's aspect ratio and older presets are not rewritten automatically. The webcam frame can have any shape: draw it around the webcam as it is (16:9, square, vertical, panoramic). The magnifier shows the webcam space of the clip as it will come out.

In the **Channel Branding** tab, upload a PNG (up to 5 MB, 4096 pixels per side), adjust size/position (with the controls or by dragging the watermark in the simulation) and save. It can be a logo or transparent text with the channel address. Automatic positioning follows the webcam/content split; without a webcam, the configured vertical position applies. The simulation shows a 16:9 webcam, not the actual rendered video. Each new run gets a stable copy of the logo; videos already generated are not changed.

Uploading a PNG turns branding on automatically. For an image that is already saved but turned off, check **Apply branding to clips** and save. Unchecking and saving turns it off. The terminal reports the branding state at the start of each run.

With studio mode on, the webcam takes a 16:9 area (1080 × 608) above the content without covering it. A 16:9 frame fills that area; with other shapes, the webcam goes in whole and the leftover space gets the same webcam, blurred, with no black bars and without taking space from the content. If, in a scene, the webcam is outside the drawn frame (shifted or on the other side of the screen), the face detector finds it again and the frame follows, keeping its size; only a face of a size compatible with the webcam that stays still in the scene counts, so game characters do not confuse it. With no reliable face, the drawn frame applies. The magnifier shows the frame found in each scene. The layout also switches on its own per scene: with the camera full screen (a large face in the image), the clip becomes a vertical close-up centered on the face; without the webcam in the scene (camera off, break screen or the streamer out of frame), only the content stays, filling the vertical frame. Scenes shorter than 1.5 s keep the previous layout. The content fills the whole area below, keeping the aspect ratio and cutting the sides when needed, with no padding bars. Without a webcam, the content fills the whole vertical clip. In both cases, **Content position** (or dragging the **Vertical clip** frame over the preview) chooses which part of the image is kept, from left (0%) to right (100%); the default is the center (50%).

In **React** (Studio Mode → React), all of this applies, and the content also follows the people in the video: in each scene, a still face in the content, outside the webcam frame, at least 3.5% of the image width and in the same place in two of the three samples, becomes the center of the content crop (and of the whole vertical clip in content-only scenes). With no such face, **Content position** applies. In Webcam + Content, the content always stays at the chosen position.

In both layouts, two phones next to the zoom show the clip layouts (webcam + content; close-up or content only), with the current scene's one lit and marked **This shot**, and a notice below says what happens in the scene. **Pause Preview**, below the video, freezes the video and every crop on the same frame (also in the Review framing editor).

**Podcast** (Studio Mode → Podcast) is meant for podcasts and interviews with several cameras. Each clip switches on its own, shot by shot, between two framings, chosen by the faces, with nothing to mark:

- At each camera change (FFmpeg `scdet`), the YuNet face detector looks at three frames of the shot, on the CPU. The choice between close-up and split screen holds for the whole shot. Within it, the crop follows the face with smoothed movement: small gestures do not move it, and when the person leaves the center it catches up without jumping.
- **Close-up**, when one large face is shown: a single vertical crop centered on it, with subtitles at the bottom.
- **Split screen**, when two or more faces are shown (or one small face, on the wide shot): the two largest become the top and bottom halves of the clip, each centered on the person, with subtitles on the seam. **Swap who is on top** changes the order.
- In the editor, the preview shows each shot the way the clip will come out, with the same analysis and math: the current shot's frames appear over the video with a name and a color (**Left** in cyan, **Right** in yellow, **Close-up** in lilac), and the split-screen and close-up montages sit side by side, each part bordered in its frame's color and the current shot's montage marked **This shot**. Analyzing the preview takes a few seconds the first time.
- By default, each half zooms in on the face (an area about 6 times the face width, between 30% and 50% of the image, with room above the head). If you adjust the two 9:8 areas in the editor (**Adjust split-screen areas**), the app keeps their size and height and only slides them to the face, always within their half of the video.
- Shots with no visible face (someone turned away, only the table) and shots shorter than 1.5 s where the analysis is unsure keep the previous framing. With no face anywhere in the clip, the whole clip uses split screen.

The watermark always goes at the top. If you also choose Top for subtitles, check their placement against the logo. **How it Works**, in the Podcast editor, opens the Podcast section of **How to Use**.

Subtitles appear in groups of up to 5 words, breaking on pauses and sentence endings. In the Power word and Speech in the scene styles, the app splits the sentences differently, preferably with the power word at the end. The split is made when the clip is generated: an older clip takes these styles in Review, but keeps the sentences it already had. Choose their font, style, color, size and position in [Subtitle customization](#subtitle-customization). The Podcast subtitle positions described above apply to **Automatic** and **Between**; **Top** and **Bottom** override them. Timings come from the transcript; changing the appearance does not fix recognition or sync errors.

## Free Mode: how it works

The assembly uses the same run as the Pipeline (`core/livre.py`), with a different preparation: `core/silencio.py` finds the pauses in the sound, and `core/takes.py` cuts and joins the takes into a 1080 x 1920 video, always on whole frames, so the mouth and the voice stay together. The frame rate is the one from the fastest take, up to 60.

After the transcription, `core/cenas_fala.py` and `core/cenas_frases.py` look in the speech for the sentences that bring a scene, with rules written for Portuguese and English and no language model. `core/cenas.py` draws the scenes over the picture and, when the design asks for it, behind the person, with the same cut-out as Animated text. The scenes are kept in the video's review source, which is why you can swap one without making everything again.

The channel name is fixed by `core/nomes.py`, in every mode, and only when the sentence is about the person's own channel.

## Clip review (beta)

![Clip Review editor with the clip start and end bar and the subtitle for the current line](assets/readme/06_legendas_en.webp)

The gallery and the review use the same ordering: most recent runs first, and the clip's original number in ascending order within each run. Edits do not change this order and deletions do not renumber the rest. The review opens on the list of saved clips; files that exist only in Exports are in a separate filter (**Only in Exports**). The cards show the run identifier to tell apart equal numbers from different sessions.

**Clip Review** fixes what the app generated and **Clip Editing** finishes the clip with effects. Both are in the sidebar, open clips that have a review source available and also open directly from the **Review** and **Edit** buttons on each card of the Pipeline gallery. **Review clip** opens the Review editor, in two tabs:

- **① Text and title:** the subtitle list, with start and end in seconds, **Start/End at current position** and **Play segment**; you can fix text and add or delete subtitles, and timings must be in order with no overlap. In the Power word and Speech in the scene styles, each subtitle shows its big word: click it to pick another one, or **Let the app pick** to go back. In Speech in the scene, each subtitle also has its **Place** (Behind or In front) and its **Zoom**, already set to what the app picked; a change applies only to that sentence. Whatever cannot be done is grayed out, and the subtitle at the current moment gives the reason. The **Title on video** field holds the AI's suggestion (up to 70 characters; empty, the clip has no title). The vertical preview builds the clip with its framing and shows the title and subtitles in the Channel Branding style; drag the subtitle there to change its height in this clip only (**Back to the Branding default** undoes it). The bar under the preview changes the clip's start and end: drag the handles, type the times or use the 0.1 s arrows. New clips keep up to 15 seconds before and after the chosen range; older clips are limited to the material already saved. **Restore initial boundaries** goes back to the original choice.
- **② Framing:** the same editor as Studio Mode over that clip's original: turn the webcam on or off, pick the layout, move or resize the areas and change the content position. The change applies only to that clip and is saved in its review source after a successful render; the Studio Mode default does not change.

In **Clip Editing**, **Edit clip** opens the effects over the range Review left (the top shows the range and how many effects fell outside it). Stop the video at the spot and pick from the library: **Speed** (0.5x to 4x, all at once), **Speed ramp** (speeds up and comes back gradually), **Remove part**, **Replay** and **Slow replay** (the play repeats right after it; the subtitle hides during the repeat), **Freeze** (the image and the sound stop for 0.5 to 3 s), **Impact zoom** (at the center or toward a corner), **Shake**, the transitions **Flash**, **Fade to black**, **Blur** and **Glitch**, and also **Rage** (reddish image, shake and scribbles), **Arrow** and **Circle** (click the clip's vertical screen to mark the spot), **Temporary title** (in the Channel Branding title style, only for that stretch), **Animated text** (a moving text, which can go behind the person) and **To Be Continued** (the image freezes and the clip ends on the arrow). The app does not include music: in To Be Continued, use audio of your own. The app finds the song's turn and lines it up with the freeze, with fine adjustment if needed; third-party songs can be detected by the platforms' Content ID. Each effect becomes a block on the timeline (Audio and time, Image, Mood, Images and text and Transition tracks, with the audio waveform); drag the whole block to move it without changing its length, drag its edges to change its start and end (each effect lasts at least 0.3 s, and a time effect stops at its neighbor's edge), or click it for the options and to delete it. Up to 40 effects per clip. In clips made with **Join the segments**, dashed lines mark the joins. The preview is fast, on the horizontal original; the exact result comes out when you apply.

**Animated text:** write the text, pick one of the eight movements and adjust the font, size and color. In **Orbit**, **Ring**, **Peek**, **Wall** and **Fan**, the text goes behind the person; **Bounce**, **Rise** and **Poster** stay in front. To go behind, the app cuts the person out with MODNet and PP-HumanSeg, models that come in the package and run on your PC, only for the part with the effect. The second one looks at the head up close and leaves the chair out. The panel shows the progress, and you can keep editing. If nobody shows up in that part, or if the cut-out fails, the text only shows in front. To change the place, click the clip's vertical screen.

**Apply Corrections** (Review) and **Apply Edits** (Editing), at the top of the editor, send the whole clip: one page does not undo what the other did. Each one shows the range, the effects and the subtitle appearance for confirmation and redoes only the chosen range, the vertical composition, effects, title, branding and subtitles. It keeps the watermark and framing saved with the clip (or your new framing), and applies the **current subtitle and title settings from Channel Branding**, including when editing older clips. Once the video is validated, it replaces the saved clip. Exported copies are left untouched: export again to update them. If something fails, the previous video stays available and the window reopens with your changes.

Review sources live in `cache_revisao/<unique id>/`: the horizontal original (with the 15 s margin for new clips), the run's logo and a JSON file with the session, final video, framing and subtitles. New pipelines only use their own temporary files and do not remove these sources. Clips created before review sources existed show **Base unavailable** and cannot be reviewed.

The sidebar gathers the pages: under **Work**, Pipeline & Clips, Free Mode, Video Queue, Clip Review, Clip Editing, Channel Branding, Social • Publish, Copyrights & Channels and Phone; under **Help**, First Steps, How to Use and What's New; at the bottom, **Report a problem**, **Support the project**, **Clear cache** and the free disk space. **Collapse** leaves only the icons. **How to Use** explains each feature in more detail, with common questions and an example image in the interface language. Sections sit in a sidebar by category: **Start Here** (The interface, Choosing the AI, Speech Transcription, Curation, My segments, Channel Branding, Templates, Video Queue, Phone, Free Mode), **Studio Mode** (Webcam + Content, React, Podcast) and **After the Clip** (Clip Ratings, Clip Review, Clip Editing, Send to CapCut, Publish). The **How it Works** button, on the pages and in each layout's editor, opens the section for that feature. **First Steps** keeps the setup (dependencies, AI model, checklist) and ends with a shortcut to Curation. **Clear cache** shows on the button how much space can be freed (from 100 MB) and, before you confirm, what goes and what stays. It removes only what no clip uses: review sources of clips no longer in Prontos or Exportados, old studio previews and leftovers from interrupted runs. The sources of the clips in the gallery and in Exportados, the open video's preview, final clips and exports stay. Cleanup also removes transcript/report JSON files unused for more than 30 days, old activity logs and Social website cache, keeping website logins and errors.log. The pipeline, applying a review and clearing the cache cannot run at the same time.

When a review is applied, unedited phrases keep each word's real timing; in edited phrases and older sources, timing is estimated from each word's length.

By default, Whisper **Small** transcribes speech in every mode (in My segments, only the marked segments), on the NVIDIA GPU when available and on the CPU otherwise. The first run may download the model.

## Gallery and desktop

To select several clips without aiming at each checkbox, **Ctrl + click** anywhere on a clip selects or clears it, and **Shift + click** selects every clip between the last one clicked and this one. A plain click still plays the video. **Open folder**, next to **Export Selected**, opens `Cortes_Exportados` in File Explorer, so exported clips are easy to find when uploading them somewhere else.

In the gallery, deleting releases the players before removing the files. The result separates clips that were deleted, missing and locked; copies in `Cortes_Exportados` are kept.

On desktop, **Download** opens the native "Save as" dialog and copies the clip to the chosen location. Bulk export still uses `Cortes_Exportados` and shows that folder in the result dialog. **Support the project**, in the sidebar, opens the support links (Pix, PayPal and Ko-fi) in the default browser.

**Text to post**, on each clip, asks the same AI used for curation for a title, a description and hashtags based on what is said in the clip, in the stream's language and with the game terms from the advanced settings. It only runs when you click **Suggest with AI**, with generation stopped. The text is editable and saved with the clip; **Suggest again** replaces it and **Back to the previous text** undoes it.

On desktop, "Open site" in the Social tab opens a separate WebView2 window of the same app; in the browser, it opens another tab. Sessions are stored in the local WebView2 profile, and these windows do not get the Python bridge of the main interface. The sites' file requests are intercepted through the WebView2 DevTools protocol (`Page.setInterceptFileChooserDialog`): the app opens its own picker in `Cortes_Exportados` and hands the file over with `DOM.setFileInputFiles`; if that fails, the Windows picker is used. The **Logged in** badge only checks the name of each site's session cookie, never its value.

## Folders and API

- `core/`: analysis, transcription, selection, composition, branding and execution.
- `api/`: routes, validation, branding and dependency diagnostics.
- `frontend/src/`: React interface.
- `desktop.py`: WebView2 window; `main.py`: server for the browser.
- `Cortes_Prontos/`, `Cortes_Exportados/`: videos; exporting copies the MP4 files.
- `temp_clip_cache/`: previews and temporary files; `transcricoes/`: full cache.
- `relatorios_curadoria/`: decisions and timings; `marca/`: PNG/settings.
- `logs/`: desktop diagnostics. Old clips are not deleted when a new run starts.
- `atualizacao/`: installer downloaded by the updater, removed after the update.

Interface texts live in `frontend/src/i18n/` (`pt.js`, `en.js`); backend messages shown on screen live in `core/textos.py` and follow the interface language.

Main routes: `POST /api/iniciar-pipeline`, `POST /api/stop-pipeline`, `GET /api/status`, `GET /api/clips`, `POST /api/gerar-preview`, `GET/POST /api/studio-config`, `POST /api/exportar-selecionados`, `POST /api/deletar-selecionados`, `GET /api/relatorios-curadoria/{nome}`, `GET/PUT/DELETE /api/marca`, `GET/PUT /api/marca/imagem`, `GET /api/ambiente`, `GET/PUT /api/social`, `GET/PUT /api/ia` (local model; the API Key, ChatGPT account and custom address routes are in `api/ia.py`), `/api/transcricao` (who transcribes and the service's key), `/api/fila` (list, order, start, pause and stop), `/api/livre` (Free Mode takes, assembly and scenes), `/api/celular` (turning it on, QR Code and devices), `GET/POST /api/painel` (the controls shared by the PC and the phone), `GET/PUT /api/interface`, `GET /api/atualizacao/verificar`, `GET /api/atualizacao/status`, `POST /api/atualizacao/{baixar,cancelar,instalar}`.

The main server only answers on `127.0.0.1`. Phone access is a second server (`core/servidor_celular.py`), on the local network address, on a free port from 8770 to 8779, and it only exists while it is on. It refuses anything not on the list in `api/porta_celular.py`: a new route does not reach the phone until it is added there.

Pipeline parameters: `entrada`, `max_cortes`, `ignorar_inicio_segundos`, `modo_curadoria` (`hibrido`, `contexto`, `picos` or `manual`), `trechos` (in manual mode: start, end and, when joining, each segment's `fonte`), `juntar`, `termos_jogo`, `limite_amostras`, `idioma`, `foco`.

## Diagnostics

The executable accepts `--self-test`: it checks imports, the frontend, the WebView2 runtime, access to Kick (curl_cffi), the presence and loading of the packaged models (YuNet, MODNet and PP-HumanSeg), and the updater's signature check without opening a window or downloading models, and writes `self-test.json` to the data folder. It does not validate window rendering or the full pipeline.
