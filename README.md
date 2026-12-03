<div align="center">
  <img width="256" alt="Serial ClipPRO" src="https://github.com/user-attachments/assets/2953e1f4-7822-4cbd-99e9-09bf8a27694a" />
  <p><b><font size="6">Serial ClipPRO</font></b></p>

  <p>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/actions/workflows/testes.yml"><img alt="Tests" src="https://github.com/denishark333/SerialClipPRO-Local-AI/actions/workflows/testes.yml/badge.svg?branch=main" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/denishark333/SerialClipPRO-Local-AI?label=release&color=7c3aed" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/denishark333/SerialClipPRO-Local-AI/total?label=downloads&color=22c55e" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/denishark333/SerialClipPRO-Local-AI?label=stars&color=eab308" /></a>
    <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/denishark333/SerialClipPRO-Local-AI?label=license&color=06b6d4" /></a>
    <a href="https://github.com/denishark333/SerialClipPRO-Local-AI/releases/latest"><img alt="Windows" src="https://img.shields.io/badge/Windows-x64-0078d4" /></a>
    <a href="#local-processing-and-hardware"><img alt="AI" src="https://img.shields.io/badge/AI-local%20(Ollama)-8b5cf6" /></a>
  </p>

  <p>
    <a href="https://alternativeto.net/software/serialclippro-local-ai/about/?utm_source=badge&amp;utm_medium=referral"><img alt="Serial ClipPRO | AlternativeTo" src="https://alternativeto.net/static/badges/badge-compact-dark.svg" /></a>
  </p>

  <p>
    <b>English</b> | <a href="README.pt-BR.md">Português</a>
  </p>
</div>

![Serial ClipPRO: local AI finds the best moments of your VODs and turns them into vertical clips with subtitles](assets/readme/01_capa_en.webp)

**Your stream lives on in every clip.**

Long streams and no time to edit? Serial ClipPRO analyzes your VODs and prepares vertical clips while you are away from your PC. Then you review them and choose what to post.

This repository holds the source code, the installer packages and the public releases of the Windows app.

## Download

Go to **Releases** in this repository and download the installer attached to the version you want (`Serial-ClipPRO-3.2.4-Setup-x64.exe` for version 3.2.4). From 3.0.1 on, new versions can also be installed from inside the app (see [Updating](#updating)).

> Download the **Serial ClipPRO** installer. The automatic "Source code (zip)" and "Source code (tar.gz)" files contain the source code, not the ready-to-use app.

## What the app does

- Processes VODs from Twitch, YouTube and Kick, as well as local videos.
- Finds the best moments across the whole VOD with local AI, quoting the line that justifies each clip.
- Works with streams in many languages and of any genre; the **What to look for** field tells it which moments to prioritize.
- Creates vertical 9:16 clips with animated subtitles: the word being spoken is highlighted.
- Puts **your own watermark** on every clip: your logo, signature or channel address, wherever you want it.
- Lets you adjust the webcam framing and choose which part of the content goes into the vertical clip.
- **Podcast** framing for multi-camera podcasts and interviews: each clip switches on its own between split screen (two people) and close-up.
- Offers a gallery to review, download, export and delete clips.
- Lets you review and fix the subtitles and the framing of each clip.
- Gathers shortcuts to the platforms so you can post manually.
- Interface in English or Portuguese, and updates from inside the app whenever you choose.

The AI helps with the selection. Review the clips and subtitles before posting.

![Gallery of finished clips, each with the AI evaluation](assets/readme/05_curadoria_en.webp)

## Your watermark

Every clip can carry your channel's identity. When a clip is shared or reposted, your name goes with it, so people who find it elsewhere know where to watch the full stream.

- **Your image, not the app's:** use your logo, a signature or your channel address as a PNG. With a transparent background, it sits over the video without a box around it. Serial ClipPRO adds no mark of its own.
- **Set it up once:** in the **Channel Branding** tab, upload the PNG (up to 5 MB and 4096 × 4096 pixels). Uploading turns the watermark on.
- **Size and position:** adjust the width on the simulation. In the **Between** position, the watermark follows the split between webcam and content; in **Manual**, you choose the horizontal and vertical position; **Top** keeps it fixed at the top. With the **Podcast** framing, it always uses **Top**.
- **Click Save branding:** it applies to every new run. **Subtitle Review** keeps the watermark saved with that clip. Clips already generated are not changed.

To turn it off, uncheck **Apply branding to clips** and save; the image stays saved for later.

## Subtitle customization

In **Channel Branding**, choose the subtitle appearance independently of the watermark:

- **Nine fonts:** Bangers, Anton, Oswald, Space Grotesk, Orbitron, Audiowide, Freckle Face, Permanent Marker and Schoolbell. Each font branches into **Classic** and **Highlight** examples, with its name displayed in its own font.
- **Two styles:** Classic shows the whole phrase at once; Highlight makes the word being spoken 22% larger. Both keep the outline and shadow for readability.
- **Ten colors** and **size from 80% to 130%**. The selection cards keep a fixed example size; the simulation on the left follows your adjustments.
- **Bottom, Between, Top and Automatic:** Bottom and Top keep subtitles at the chosen edge. Between uses the webcam/content seam, falling back to the bottom without a webcam or in close-up shots. Automatic keeps subtitles at the bottom in Webcam + Content and React. In Podcast, both Between and Automatic follow the shot: at the seam in split screen and at the bottom in close-up.
- **Automatically saved:** subtitle choices apply to new runs and when applying **Subtitle Review**, including older clips. They work with branding turned off. Changing them during a run affects the next run. Saving the watermark still uses **Save branding**.

Bangers, yellow, 100% and Automatic remain the defaults. Choosing another appearance does not change an existing video until you regenerate it.

## Framing

Studio Mode sets how the horizontal stream becomes a vertical clip.

**Podcast:** for podcasts and interviews with several cameras. At each camera change, the app looks at the faces: one large face becomes a close-up, two people become split screen, each centered. There is nothing to mark.

![Podcast editor: split screen on the wide shot and close-up on the person speaking](assets/readme/02_podcast_en.webp)

**Webcam + Content:** draw the frame around your webcam, whatever its shape. Vertical, square or panoramic webcams go in whole, with the leftover space filled by the same webcam, blurred, and no black bars. If the webcam moves to another spot, the app finds it again by the face.

![Webcam + content editor with a non-16:9 webcam and the resulting vertical clip](assets/readme/03_webcam_en.webp)

**React:** for reaction content, where you watch a video with people in it. It works like Webcam + Content, and the content centers, scene by scene, on the face of whoever is in the video. For games, stay on Webcam + Content: fixed portraits in the interface and cutscenes would be mistaken for people.

![The same react stream in both tabs: in Webcam + Content the person in the video is cut off; in React, centered](assets/readme/08_react_en.webp)

The layout also follows each scene: webcam on screen gives webcam + content, the camera full screen gives a close-up on the face, and without the webcam only the content stays.

![The three per-scene layouts: webcam + content, close-up and content only](assets/readme/04_cenas_en.webp)

The technical details are in [Studio and branding](#studio-and-branding).

## What's new in version 3.2.4

- **More subtitle choices:** nine fonts, Classic and Highlight for each, ten colors, adjustable size and four positions, with a font diagram grid and an interactive simulation in Channel Branding.
- **Clearer Subtitle Review:** the editor identifies its simplified preview and shows the current font, style, color, size and position before regenerating a clip. The clip's saved watermark and framing are retained unless you edit its framing.
- **More resilient pipelines:** stalled audio operations are monitored, temporary curation failures can be retried, cancellation responds during curation and FFmpeg's child processes are stopped too. A face detector failure falls back to the configured framing.
- **Preview and playback fixes:** the studio waits for preview generation; paused players no longer hold media files open. The installed Whisper model loads from disk, and `av` was updated to 18.1.1.
- **Clearer AI status:** red means Ollama is unavailable; yellow means Ollama is available but the selected model is missing. This checks model availability in the installed list, not whether every inference will succeed.
- **Cache and diagnostics:** cleanup includes unused transcript/report JSON files older than 30 days, old activity logs and Social website cache while keeping logins. Expected errors have clearer messages, and the package self-test checks the YuNet face model.

## What's new in version 3.2.3

- **Clips that finish the sentence:** videos that fit the Hybrid sample limit are transcribed whole, with no seams. In longer VODs, when a clip touches the edge of a sample, the app transcribes the speech that follows to close the sentence. A clip only goes past 90 seconds, up to 120, to finish the sentence in progress.
- **React tab:** for reaction content. It works like Webcam + Content, and the content follows the faces of the people in the video in each scene. Webcam + Content keeps the position you chose, the right choice for games.
- **Assembled preview in the studio:** in Webcam + Content and React, two phones next to the zoom show the clip as it will come out (webcam + content, and close-up or content only), with **This shot** on the current scene. **Pause Preview** freezes the video and every crop so you can frame calmly.
- **Smarter Clear cache:** removes only what no clip uses (sources of deleted clips, old previews and leftovers from interrupted runs) and shows on the button how much space can be freed.
- **More stability:** clips from Twitch VODs come out with video and audio in sync; the studio preview no longer hangs on a network drop; the suggestion of where the webcam is no longer sticks to the edge; a moved local video shows a clear warning instead of opening another file; the most common link errors show up as a clear sentence.

## What's new in version 3.2.2

- **A 0 to 10 score on each clip:** clips approved by the AI get a score in a colored circle (red from 0 to 3, yellow from 4 to 7, green from 8 to 10). **Show evaluation** holds the partial scores and the reason. **Sort by score** puts the best first in the gallery, and Subtitle Review follows the same order.
- **Publish without hunting for files:** in the **Social • Publish** tab, the file picker of YouTube, TikTok and the other sites opens straight in the Cortes_Exportados folder. Each site shows a **Logged in** badge when its session is saved in the app.
- **How to Use reorganized:** sections by category (Start Here, Studio Mode and After the Clip), with the new Curation, Channel Branding, Clip Ratings, Subtitle Review and Publish sections. The **How it Works** button sits next to each feature and opens its section.
- **Updates stand out:** the app checks for a new version on its own, in the background, and the button lights up when there is one. The release notes are shown formatted, in the interface language.
- **Simpler First Steps:** only the setup stays, with a shortcut to Curation.

## What's new in version 3.2.1

- **YouTube on restricted networks:** clips always come from a format with video. When the network only lets the audio through (common with VPN or CGNAT), the app says so right away with a clear message, instead of failing at the end of the render.
- **Refused links get a second chance:** if the platform refuses a clip's download (403) or the link expires, the app asks for fresh links before trying again, instead of repeating the refused one and losing the run.
- **Faster selection in the gallery:** **Ctrl + click** on a clip selects or clears it, and **Shift + click** selects a whole range, with no need to aim at each checkbox.
- **Open folder:** the **Export Selected** button gained a second half that opens the export folder in File Explorer, ready for uploading the clips anywhere.
- **Webcam editor:** in scenes without the webcam, the magnifier goes dark, and in close-up scenes the content frame is hidden, matching what the clip will show.
- **yt-dlp updated** (2026.11.23), tested end to end with YouTube, Twitch and Kick VODs; downloading the YouTube audio is about twice as fast.
- **Steadier logs:** messages no longer use emoji, which could break a run when the output was saved to a file.

## What's new in version 3.2.0

- **Podcast with face tracking:** Automatic picks on its own, at each camera change, between a close-up centered on the face and split screen with each person centered, using the YuNet face detector. Reference frames are no longer needed. The editor preview shows each shot as it will come out: the **Left**, **Right** and **Close-up** frames with a name and a color over the video, and the split-screen and close-up montages side by side, with the current shot's marked **This shot**.
- **Webcam in any shape:** the webcam frame is no longer locked to 16:9. Vertical, square or panoramic webcams go in whole into the 16:9 space of the clip, and the leftover space gets the same webcam, blurred, with no black bars.
- **Webcam + content per scene:** if the webcam moves in a scene, the app finds it again by the face (a click on the "Webcam found again" frame moves your frame there). With the camera full screen, the scene becomes a close-up on the face; without the webcam, only the content stays.
- **How to Use:** Webcam + content and Podcast sections with an example image, steps and questions; **How it Works**, in each editor, opens its section.
- **Save before generating:** changed, unsaved framing is saved when generation starts, and the editor warns about pending changes.
- **Watermark:** can be positioned by dragging it in the simulation.
- **Updater:** validates GitHub's certificate through Windows itself, fixing the "CERTIFICATE_VERIFY_FAILED" error on some PCs.
- **Video without audio:** a local file with no audio track is reported right at the start, with a clear message.
- **Security:** dependencies updated (Pillow, certifi, filelock and others), with every Dependabot alert resolved.

## What's new in version 3.1.0

- **Podcast mode:** under Studio Mode → **Podcast**, multi-camera podcasts and interviews get split screen on the wide shot and a single vertical crop on the close-up, switching on their own, shot by shot. Mark one wide frame and one close-up in **Automatic**, and the app recognizes each camera by comparing every shot with them, with no face detection.
- **How to Use:** a new tab, next to **First Steps**, explains each feature in more detail, with common questions and a short example video in the interface language. **How it Works**, in the Podcast editor, opens it right at that section.
- **Watermark at the top:** the new **Top** position keeps the watermark fixed at the top of the clip. Podcast always uses it, so it never competes with the subtitles.
- **Steadier downloads:** if extracting a clip stops making progress for 60 seconds (for example, a dropped connection to the Twitch CDN), FFmpeg is stopped and the stretch is downloaded again, up to 3 times, instead of hanging the run.
- **Studio preview in 6 stretches:** the preview joins 10-second stretches from different points of the VOD, so the framing can be checked against different moments and cameras.

## What's new in version 3.0.1

- **Update from inside the app:** the **Check for updates** button next to the version shows whether a new version exists and what changed, and installs it in one click. The app only checks when you ask and only updates if you want to. Each installer is verified by its digital signature before it runs, and videos, settings and your AI model are kept.
- **English interface:** a **PT | EN** switcher below the header translates the whole interface, including the processing messages. The installer is also in English and Portuguese: the language you pick there is the one the app opens in (otherwise it follows Windows).
- **Off-center vertical crop:** drag the frame to choose which part of the content appears in the clip, great for HUDs, chats or action away from the center.
- **Framing per clip:** in **Subtitle Review**, fix the webcam or the crop of a single clip when the camera moved or changed size during the stream, without reprocessing the VOD and without changing the other clips.
- **AMD and Intel GPUs:** rendering now uses AMD AMF (tested on a Radeon GPU) and Intel QuickSync, besides NVIDIA NVENC, and falls back to the CPU when none is available. The model selector now also reads the video memory of AMD cards.
- **Clearer progress:** on long VODs, the progress bar moves while the audio is mapped and shows the point being read (e.g. "04:12:30 of 11:31:59"). The stream language is always visible next to **Advanced settings**, and the **AI Engine** card shows the AI model in use.

## What's new in version 3.0

- **Rebuilt curation:** clips that start and end on complete sentences, short moments expanded with the surrounding context, and the key line of each clip checked against the transcript.
- **Your choice of AI model:** Gemma 4 12B (recommended), Llama 3.1 8B (lightweight) and others; pick during installation and switch any time in the app.
- **Stream language** and **What to look for**, with ready-made presets for MMORPG, FPS, Just Chatting and Podcast.
- **Highlighted subtitles:** the word being spoken grows; the classic style is still available in the Channel Branding tab.
- **Kick:** VODs with the new identifier work, and live stream links are refused with a hint to use the VOD instead.
- **Faster:** transcription on NVIDIA GPUs (optional during installation), and steps already done are reused when the same VOD is processed again.
- **Customizable installer:** you choose the models and NVIDIA acceleration, and setup runs inside the wizard with a progress bar.

## Installation and first run

1. Download the installer from **Releases** and run it, then choose the language (English or Portuguese). The app opens in the same language, and you can switch it later with **PT | EN**.
2. On the **Components** page, choose:
   - **AI models:** select one or more. **Gemma 4 12B** is recommended (needs ~10 GB of video memory); **Llama 3.1 8B** is the lightest. If none is selected, Llama 3.1 is installed.
   - **NVIDIA acceleration (CUDA):** ~4x faster transcription on NVIDIA cards (528 MB download). Selected by default when an NVIDIA card is present.
   - The essential components (app, FFmpeg, Ollama, Whisper, WebView2 and curl_cffi) are always installed.
3. Wait for setup to finish: the bar shows each download and check.
4. If the **Ollama** welcome window appears, continue with **local use**. Cloud models are not needed.
5. When it finishes, open Serial ClipPRO from the installer or from the shortcut it created.

After that, just open the **Serial ClipPRO** shortcut. Other models can be installed later with `ollama pull model-name` and selected in **First Steps**.

### During setup

- An internet connection is required.
- The models are several GB to download and need free disk space.
- Windows may ask for permission to install components.
- If the network fails, retry in the installer or use **Prepare or repair Serial ClipPRO** in the Start menu.
- If a restart is requested, restart the computer and use that same shortcut to finish.
- Setting up Whisper may take a few minutes.

Python and Node.js do not need to be installed on the target computer.

## First test

Start with a short video before processing a long VOD:

1. Enter a VOD link (Twitch, Kick or YouTube) or select a local file. Streams that are still live are not accepted.
2. Choose the analysis mode and, under **Advanced settings**, the stream language.
3. Adjust the framing and branding if you want.
4. Start processing.
5. Review the videos in the gallery and export your favorites.

Keep the computer on and prevent it from sleeping while processing.

## Analysis modes

| Mode | How it works |
|---|---|
| **Hybrid** | Combines audio peaks with samples spread across the whole VOD. Recommended for long streams. |
| **Audio peaks** | Evaluates every one of the most intense moments of the VOD and keeps the highest-scoring ones. |
| **Full context** | Transcribes and analyzes the entire source, which takes longer to process. |

In all three modes, clips are picked by score across the whole VOD, not by the order in which they appear. No mode is guaranteed to find every interesting moment. Processing time depends on the VOD length, the connection, the hardware and the chosen settings.

## Local processing and hardware

Transcription and AI analysis use **Whisper and Ollama on your computer**.

- With **NVIDIA acceleration** installed, Whisper transcribes on the GPU; without it, or without an NVIDIA card, it uses the CPU.
- The curation AI model runs in Ollama; Gemma 4 12B needs ~10 GB of video memory to run fully on the card.
- Rendering tries NVIDIA NVENC, then AMD AMF, then Intel QuickSync and, if none is available, the CPU.
- The model selector in **First Steps** checks the video memory of NVIDIA and AMD cards to recommend a model.

Local processing still needs the internet to download models, access VODs and open the social platforms.

![Runs on your PC: rendering on NVIDIA, AMD, Intel or CPU](assets/readme/07_local_en.webp)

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
| `cache_revisao` | Source files for reviewing clip subtitles. |
| `marca` | Channel logo image and its settings. |
| `logs` | Diagnostic logs. |
| `tools` | FFmpeg and, if installed, NVIDIA acceleration. |
| `atualizacao` | Installer downloaded by the in-app updater; deleted automatically after the update. |

Every clip rated by the AI shows a 0 to 10 score in a circle (red from 0 to 3, yellow from 4 to 7, green from 8 to 10), calculated from the interest, clarity and payoff scores; **Show evaluation** shows those scores and the reason, and **Sort by score** puts the best first (Subtitle Review follows the same order). Automatic suggestions and older clips have no score.

Deleting a clip from the gallery does not delete copies already exported. The **Download** button lets you choose where to save a single video.

## Social media

The **Social • Publish** tab opens the official YouTube, TikTok, Instagram, Kick and Twitch sites in a window inside the app. You sign in once and the login is saved; the **Logged in** badge shows the platforms with a saved session. When you upload, the site's file picker already opens in the **Cortes_Exportados** folder, and publishing ends on the site itself. BiliBili shows up as **Coming soon**.

Logging in and posting are done manually on the platforms' websites. The app does not post automatically.

If a platform refuses to log in inside the built-in window, use **Open in browser**.

## Updating

**From inside the app (3.0.1 and later):**

1. Next to the version, at the top of the app, is the **Check for updates** button. The app checks quietly on its own when it opens and every 6 hours: when there is a new version, the button lights up green and shows **Update X available**. Click it (or click **Check for updates** at any time).
2. Read what changed, in the release notes in the interface language, and click **Download update**.
3. When the download is verified, click **Install now**. The app closes, the installer shows its progress and Serial ClipPRO reopens on its own.

The automatic check only asks GitHub whether there is a new version; nothing is downloaded or installed without your click. Installing is blocked while a clip is being processed, reviewed or previewed.

**Manually (needed once to go from 3.0.0 to 3.0.1):**

1. Wait for processing to finish and close the app.
2. Download the new version's installer from **Releases**.
3. Run the installer.

Updates replace the previous version in place (one installation, one shortcut) and keep your videos, settings and models. Check the Release notes for any version-specific instructions.

## Issues and suggestions

The project is under development. To report a problem, open an **Issue** in this repository and include:

- Serial ClipPRO version.
- Windows version, processor, RAM and GPU.
- Video source and analysis mode used.
- The step where the problem happened.
- The error message and, if possible, a screenshot.

For installation problems, check:

`%LOCALAPPDATA%\Serial ClipPRO\instalacao.log`

For problems updating from inside the app, also check `%LOCALAPPDATA%\Serial ClipPRO\logs\atualizacao.log`.

Review logs before posting them and remove personal information, tokens or private URLs.

## Support the project

If Serial ClipPRO helps your routine, you can support its development:

- [Support via PayPal](https://www.paypal.com/donate/?business=6KXEQHVYHLLQ8&no_recurring=0&item_name=Host%2FVPS&currency_code=BRL)
- [Support via Pix — LivePix](https://livepix.gg/serialhealer) (Brazil)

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

Open http://127.0.0.1:8765. For development with hot reload, keep the backend running and run `npm run dev` in `frontend`; open the URL Vite shows. Under **File**, click **Choose video** to open the Windows file picker (also in local browser mode); the video is used in place, with no upload or copy. Under **Link**, paste the URL into the text field.

Closing the browser tab does not stop the server. To stop it, press **Ctrl+C in the terminal running `main.py`** and wait for the prompt to return before starting again. Shutdown asks the pipeline to cancel and waits for tasks to finish; model calls may take a while to respond. If the port is busy, startup reports the conflict without opening another tab. On desktop, close the window after processing finishes or is cancelled; reviews and previews also block closing while they are running. Force-quitting from Task Manager does not guarantee that subprocesses and temporary files are cleaned up.

### Tests

The `tests/` folder holds the automated tests (unittest). They use synthetic media generated by FFmpeg and simulate the network, yt-dlp and the AI models, so they download nothing and load no model. From the project root, with the environment active:

```powershell
$env:CLIPPRO_DATA_DIR = "$env:TEMP\clippro-testdata"
$env:CLIPPRO_IDIOMA = "pt-BR"
python -m unittest discover -s tests
```

`CLIPPRO_DATA_DIR` keeps the test data out of the project folder. The assertions check the Portuguese messages, so `CLIPPRO_IDIOMA` sets that language whatever the Windows language is. The same suite runs on GitHub Actions on every push and pull request. Tests that need FFmpeg are skipped when it is not on the PATH.

## Installer - Windows x64

Distribution uses a single `Serial-ClipPRO-X.Y.Z-Setup-x64.exe` (Inno Setup). The components page shows the essential components (fixed) and the options: AI models and NVIDIA acceleration. After copying the files, the wizard runs `bootstrap.ps1` without a console, with `-Modelos` and `-Gpu`; the script emits `@@PROGRESSO|pct|message` lines, which the wizard uses for its progress bar.

- Models are downloaded through the Ollama API; if Ollama is too old for a model, it is updated and the download is retried. The strongest of the chosen models becomes the curation model (`config_ia.json`).
- NVIDIA acceleration downloads the official `nvidia-cublas-cu12` package from PyPI (pinned SHA256) and extracts only `cublas64_12.dll` and `cublasLt64_12.dll` into `tools/cuda`; CTranslate2 already ships cuDNN.
- The **Prepare or repair** shortcut runs the same setup; with no choice made, it keeps the model already configured.

The program lives in `%LOCALAPPDATA%/Programs/Serial ClipPRO/`, separate from the data in `%LOCALAPPDATA%/Serial ClipPRO/`. Updates and uninstalling keep videos, settings and models. Close the app after operations finish or are cancelled before updating.

To build, prepare a stable x64 Python environment named `build-env`, install `requirements-build.lock.txt`, install Inno Setup and run `scripts/build_installer.ps1`. The output, its SHA256 and its signature (`.sig`) go to `dist/installer/`. Each public release needs to be validated on a clean Windows install first.

### In-app updates

The **Check for updates** button queries the latest GitHub Release (`/api/atualizacao/*`, `core/atualizacao.py`). The header calls `/api/atualizacao/verificar` quietly 5 seconds after opening and every 6 hours, and only lights the button up when there is a new version; downloading and installing depend on the click in the modal. Release notes are shown as Markdown (`NotasMarkdown.jsx`), only in the interface language (the part after `<a id="english"></a>` is the English one). The installer is downloaded to `atualizacao/` in the data folder and accepted only with a valid Ed25519 signature over its version, file name and SHA-256; the public key is embedded in the app. After the download, a hidden PowerShell waits for the app process to exit and runs the installer with `/SILENT /ATUALIZACAO=1`. In that mode the installer reopens the app at the end and runs `bootstrap.ps1` as a repair (without `-Modelos`), so the model chosen in the app is kept. Every installation deletes `_internal` before copying, so no libraries from the previous version are left behind. The new version deletes the downloaded installer when it opens.

Each Release (tag `vX.Y.Z`) must attach the installer **and** its `.sig`; without the signature, the app sends the user to the Release page. `build_installer.ps1` signs with the private key from `CLIPPRO_CHAVE_ATUALIZACAO` or `%USERPROFILE%\.serialclippro\chave-atualizacao.pem`, which never goes into the repository (`scripts/chave_atualizacao.py gerar` creates the key pair; `-SemAssinatura` skips signing for local tests only).

The installer verifies the signatures of the Microsoft/Ollama installers and the SHA256 of FFmpeg and the NVIDIA package. It does not change Defender exclusions or turn Defender off. It writes diagnostics to `instalacao.log`, `self-test.json` and `models-setup.json` in the data folder.

The desktop app blocks closing while the pipeline is running: cancel and wait before closing. A second desktop instance using the same data folder is refused. `CLIPPRO_DATA_DIR` lets you choose a different data directory; in development, data lives in the project root.

## Modes and cost

- **Hybrid:** scans the audio and combines peaks with time coverage. Up to 40 samples of 90 seconds by default (60 minutes of audio to transcribe). It can miss events outside the samples. If the source (without the skipped opening) fits that limit, it is transcribed whole, continuously, with no samples. In longer ones, a clip that touches the edge of a sample gets 30 more seconds of transcript past it, to finish the sentence. The sample limit is separate from the limit on generated clips.
- **Peaks:** one sample per audio peak; all of them are evaluated and clips are picked by score.
- **Full context:** prepares and transcribes the whole source in chunks; costs more CPU and media reading.

The scan covers the whole source, even without saving the full VOD; ffmpeg writes its position with `-progress`, and the bar moves from 15% to 25% while the scan runs. On Twitch, analysis uses the audio-only variant; on Kick, the lowest video quality (same audio). The audio map, transcribed samples and evaluated chunks are cached: running the same VOD again only redoes what changed (the map is rebuilt if the VOD grew).

Each clip is then extracted from the source. If the download makes no progress for 60 seconds (for example, a dropped connection to the CDN), FFmpeg is stopped and the whole stretch is downloaded again, up to 3 attempts, so a network hiccup does not hang or break the run. Extraction starts a few seconds before the clip and cuts exactly after decoding: video and audio from separate sources (as on Twitch) come out in sync.

Curation sends each chunk to the configured model along with the stream language and the priorities from the **What to look for** field. The response follows a JSON schema; each moment's key line is checked against the transcript, short moments are expanded with the neighboring speech, adjacent candidates are merged and boundaries are snapped to complete sentences and pauses. A clip aims at up to 90 seconds and only goes past that, up to 120, to finish the sentence in progress. If the AI approves nothing, the app suggests segments for review based on neutral signals (provided terms and focus, exclamations, questions, repetition, fast speech).

Final rendering and subtitle review try NVIDIA NVENC, then AMD AMF (`h264_amf`), then Intel QuickSync (`h264_qsv`) and, if all of them fail, the CPU with libx264; an encoder that fails is not retried during the session. Audio is normalized in two passes to -14 LUFS. The Ollama/Whisper steps check for cancellation at the available points; not every call is interrupted instantly.

Before preparing the media, the pipeline checks that Ollama responds and that the configured model is installed. Technical failures are not presented as editorial rejection; only chunks that were never evaluated make the curation partial.

## Studio and branding

The studio preview joins **6 stretches of 10 seconds** spread across the VOD (at 10%, 26%, 42%, 58%, 74% and 90%), so the framing can be checked in different moments of the stream, such as different cameras in a podcast. Short or unknown-length sources fall back to a single stretch (30:00 on Twitch, minute 1 for other sources).

Framing uses percentages of the original image. The preview follows the source's aspect ratio and older presets are not rewritten automatically. The webcam frame can have any shape: draw it around the webcam as it is (16:9, square, vertical, panoramic). The magnifier shows the webcam space of the clip as it will come out.

In the **Channel Branding** tab, upload a PNG (up to 5 MB, 4096 pixels per side), adjust size/position (with the controls or by dragging the watermark in the simulation) and save. It can be a logo or transparent text with the channel address. Automatic positioning follows the webcam/content split; without a webcam, the configured vertical position applies. The simulation shows a 16:9 webcam, not the actual rendered video. Each new run gets a stable copy of the logo; videos already generated are not changed.

Uploading a PNG turns branding on automatically. For an image that is already saved but turned off, check **Apply branding to clips** and save. Unchecking and saving turns it off. The terminal reports the branding state at the start of each run.

With studio mode on, the webcam takes a 16:9 area (1080 × 608) above the content without covering it. A 16:9 frame fills that area; with other shapes, the webcam goes in whole and the leftover space gets the same webcam, blurred, with no black bars and without taking space from the content. If, in a scene, the webcam is outside the drawn frame (shifted or on the other side of the screen), the face detector finds it again and the frame follows, keeping its size; only a face of a size compatible with the webcam that stays still in the scene counts, so game characters do not confuse it. With no reliable face, the drawn frame applies. The magnifier shows the frame found in each scene. The layout also switches on its own per scene: with the camera full screen (a large face in the image), the clip becomes a vertical close-up centered on the face; without the webcam in the scene (camera off, break screen or the streamer out of frame), only the content stays, filling the vertical frame. Scenes shorter than 1.5 s keep the previous layout. The content fills the whole area below, keeping the aspect ratio and cutting the sides when needed, with no padding bars. Without a webcam, the content fills the whole vertical clip. In both cases, **Content position** (or dragging the **Vertical clip** frame over the preview) chooses which part of the image is kept, from left (0%) to right (100%); the default is the center (50%).

In **React** (Studio Mode → React), all of this applies, and the content also follows the people in the video: in each scene, a still face in the content, outside the webcam frame, at least 3.5% of the image width and in the same place in two of the three samples, becomes the center of the content crop (and of the whole vertical clip in content-only scenes). With no such face, **Content position** applies. In Webcam + Content, the content always stays at the chosen position.

In both layouts, two phones next to the zoom show the clip layouts (webcam + content; close-up or content only), with the current scene's one lit and marked **This shot**, and a notice below says what happens in the scene. **Pause Preview**, below the video, freezes the video and every crop on the same frame (also in the Review framing editor).

**Podcast** (Studio Mode → Podcast) is meant for podcasts and interviews with several cameras. Each clip switches on its own, shot by shot, between two framings, chosen by the faces, with nothing to mark:

- At each camera change (FFmpeg `scdet`), the YuNet face detector looks at three frames of the shot, on the CPU. The decision holds for the whole shot, never frame by frame, so the image does not shake.
- **Close-up**, when one large face is shown: a single vertical crop centered on it, with subtitles at the bottom.
- **Split screen**, when two or more faces are shown (or one small face, on the wide shot): the two largest become the top and bottom halves of the clip, each centered on the person, with subtitles on the seam. **Swap who is on top** changes the order.
- In the editor, the preview shows each shot the way the clip will come out, with the same analysis and math: the current shot's frames appear over the video with a name and a color (**Left** in cyan, **Right** in yellow, **Close-up** in lilac), and the split-screen and close-up montages sit side by side, each part bordered in its frame's color and the current shot's montage marked **This shot**. Analyzing the preview takes a few seconds the first time.
- By default, each half zooms in on the face (an area about 6 times the face width, between 30% and 50% of the image, with room above the head). If you adjust the two 9:8 areas in the editor (**Adjust split-screen areas**), the app keeps their size and height and only slides them to the face, always within their half of the video.
- Shots with no visible face (someone turned away, only the table) and shots shorter than 1.5 s keep the previous framing. With no face anywhere in the clip, the whole clip uses split screen.

The watermark always goes at the top. If you also choose Top for subtitles, check their placement against the logo. **How it Works**, in the Podcast editor, opens the Podcast section of **How to Use**.

Subtitles appear in groups of up to 5 words, breaking on pauses and sentence endings. Choose their font, style, color, size and position in [Subtitle customization](#subtitle-customization). The Podcast subtitle positions described above apply to **Automatic** and **Between**; **Top** and **Bottom** override them. Timings come from the transcript; changing the appearance does not fix recognition or sync errors.

## Optional subtitle review (beta)

![Subtitle editor with timing and text for each group](assets/readme/06_legendas_en.webp)

The gallery and the review use the same ordering: most recent runs first, and the clip's original number in ascending order within each run. Edits do not change this order and deletions do not renumber the rest. The review opens on the list of saved clips; files that exist only in Exports are in a separate filter (**Only in Exports**). The cards show the run identifier to tell apart equal numbers from different sessions.

The **Subtitle Review** tab and the card below **Hardware & Folders** let you open clips that have a review source available. The modal shows the horizontal original so you can hear the speech and edit the groups by start/end in seconds. You can fix text and add or delete groups; timings must be in order with no overlap. The overlay on the player is only an editing preview.

**Framing for this clip**, below the player, opens the same framing editor as Studio Mode over that clip's original: turn the webcam on or off, move or resize it, and change the content position. The change applies only to that clip and is saved in its review source after a successful render; the Studio Mode default does not change.

The player overlay is a simplified text/timing preview: it does not represent the final subtitle appearance or position. **Subtitle appearance when reapplying** summarizes the current choices from Channel Branding, which are checked again before confirmation.

**Apply and generate corrected clip** redoes only the vertical composition, branding and subtitles. It keeps the watermark and framing saved with the clip (or your new framing), and applies the **current subtitle settings from Channel Branding**, including when editing older clips. Once the video is validated, it replaces the saved clip. Exported copies are left untouched: export again to update them. If rendering fails, the previous video stays available.

Review sources live in `cache_revisao/<unique id>/`: the horizontal original, the run's logo and a JSON file with the session, final video, framing and subtitles. New pipelines only use their own temporary files and do not remove these sources. Clips created before this change show up without a review source.

**First Steps**, **How to Use** and **Clear cache** sit on the right side of the tabs. **How to Use** explains each feature in more detail, with common questions and an example image in the interface language. Sections sit in a sidebar by category: **Start Here** (Curation, Channel Branding), **Studio Mode** (Webcam + Content, React, Podcast) and **After the Clip** (Clip Ratings, Subtitle Review, Publish). The **How it Works** button in the Pipeline, the gallery, Channel Branding, Subtitle Review, the Social tab and each layout's editor opens its section. **First Steps** keeps the setup (dependencies, AI model, checklist) and ends with a shortcut to Curation. **Clear cache** shows on the button how much space can be freed (from 100 MB) and, before you confirm, what goes and what stays. It removes only what no clip uses: review sources of clips no longer in Prontos or Exportados, old studio previews and leftovers from interrupted runs. The sources of the clips in the gallery and in Exportados, the open video's preview, final clips and exports stay. Cleanup also removes transcript/report JSON files unused for more than 30 days, old activity logs and Social website cache, keeping website logins and errors.log. The pipeline, applying a review and clearing the cache cannot run at the same time.

When a review is applied, unedited phrases keep each word's real timing; in edited phrases and older sources, timing is estimated from each word's length.

Whisper **Small** is used in all three modes, on the NVIDIA GPU when available and on the CPU otherwise. The first run may download the model.

## Gallery and desktop

To select several clips without aiming at each checkbox, **Ctrl + click** anywhere on a clip selects or clears it, and **Shift + click** selects every clip between the last one clicked and this one. A plain click still plays the video. **Open folder**, next to **Export Selected**, opens `Cortes_Exportados` in File Explorer, so exported clips are easy to find when uploading them somewhere else.

In the gallery, deleting releases the players before removing the files. The result separates clips that were deleted, missing and locked; copies in `Cortes_Exportados` are kept.

On desktop, **Download** opens the native "Save as" dialog and copies the clip to the chosen location. Bulk export still uses `Cortes_Exportados` and shows that folder in the result dialog. The Pix and PayPal support buttons are in the header and open their pages in the default browser.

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

Main routes: `POST /api/iniciar-pipeline`, `POST /api/stop-pipeline`, `GET /api/status`, `GET /api/clips`, `POST /api/gerar-preview`, `GET/POST /api/studio-config`, `POST /api/exportar-selecionados`, `POST /api/deletar-selecionados`, `GET /api/relatorios-curadoria/{nome}`, `GET/PUT/DELETE /api/marca`, `GET/PUT /api/marca/imagem`, `GET /api/ambiente`, `GET/PUT /api/social`, `GET/PUT /api/ia`, `GET/PUT /api/interface`, `GET /api/atualizacao/verificar`, `GET /api/atualizacao/status`, `POST /api/atualizacao/{baixar,cancelar,instalar}`.

Pipeline parameters: `entrada`, `max_cortes`, `ignorar_inicio_segundos`, `modo_curadoria`, `termos_jogo`, `limite_amostras`, `idioma`, `foco`.

## Diagnostics

The executable accepts `--self-test`: it checks imports, the frontend, the WebView2 runtime, access to Kick (curl_cffi), the presence and loading of the packaged YuNet face model, and the updater's signature check without opening a window or downloading models, and writes `self-test.json` to the data folder. It does not validate window rendering or the full pipeline.

---

## License

Code under the [MIT](LICENSE) license: free to use, modify and redistribute, including commercially, as long as the copyright notice is kept. Third-party components remain under their own licenses; see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). Bangers, Anton, Oswald, Space Grotesk, Orbitron, Audiowide and Freckle Face use SIL Open Font License 1.1; Permanent Marker and Schoolbell use Apache License 2.0. Their credits and full licenses are included in [assets/fonts](assets/fonts).

Developed by **SerialHealer**.
