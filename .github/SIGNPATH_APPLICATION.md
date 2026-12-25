# SignPath Foundation application draft

Status: not approved. SignPath received a first application on 3 December 2026 and declined it because the project did not yet show enough public visibility. This text supports a second application, submitted by the maintainer. Updated on 24 December 2026 for release 3.7.0.

## Project

- Name: Serial ClipPRO.
- Maintainer: Denis Carvalho / SerialHealer, [denishark333](https://github.com/denishark333).
- Public contact: contato.serialhealer@gmail.com.
- Repository: https://github.com/denishark333/SerialClipPRO-Local-AI
- Website: https://www.serialclip.pro/
- Downloads: https://github.com/denishark333/SerialClipPRO-Local-AI/releases
- Source license: MIT. Third-party components retain their respective terms.

## Description and maintenance

Serial ClipPRO is a Windows desktop application that prepares vertical clips from Twitch, YouTube and Kick VODs and local videos. It uses Whisper for transcription and Ollama models for curation, with Webcam + Content, React and Podcast layouts, customizable subtitles and per-clip review. Transcription and curation run on the user's PC by default. Cloud AI providers are optional and only used when the user configures them with their own account or key. Publication to social platforms is manual.

Release 3.7.0 adds a processing queue, project export for the CapCut editor and optional access from the user's phone on the local network, which is off by default. It also uses yt-dlp-ejs with Node.js to open YouTube videos.

The project has public source, build scripts, bilingual documentation and changelogs, contribution and security policies, and a listing on AlternativeTo. Its maintainer receives user feedback and publishes fixes and new versions. Download totals are cumulative downloads, not a claim of unique or active users.

## Why code signing matters now: Microsoft Defender and release 3.7.0

Release 3.7.0 was published on 24 December 2026. About one minute later, on the maintainer's own PC, Microsoft Defender blocked the main executable as `Trojan:Win32/Bearfoos.A!ml`, a machine-learning detection, right after an in-app update from 3.6.0. The same file had run normally on that PC earlier the same day. Defender removed the executable, which left the PC without a working installation.

What was done the same day:

- 3.7.0 was changed to a pre-release, with a warning on its page, so the in-app updater would not offer it.
- The installer was submitted to Microsoft as an incorrect detection. Submission ID: `1f1b463f-14c6-4115-9eed-318f42ea9718`. Microsoft closed it the same day, with no further action pending: its scanners showed no detection and it had no telemetry indicators for the file. The submission page lists "no malware detected" for both cloud and client. The final determination field still reads "Pending", so we do not describe the case as a confirmed false positive.
- The in-app updater was changed to start the installer directly, instead of through a hidden PowerShell script. We do not know which characteristic caused the detection.
- 3.7.0 was built again from the updated source, this time by GitHub Actions. The maintainer installed that build, signed it with the project's Ed25519 key, generated 11 clips from a YouTube video with it and published it as the current 3.7.0. In-app updates from 3.5.1 to 3.6.0 and then to this build completed on the same PC, with Defender on and no alert.

The original file is no longer offered. The result on one PC does not show how Defender will treat the new file elsewhere.

The project's Ed25519 signature protects the update channel, but Windows does not use it. Without Authenticode, every release is an unknown file from an unidentified publisher. We do not expect signing to prevent every detection. We expect it to give users a verifiable publisher and to let reputation carry over between releases.

## Build and validation evidence

The manually dispatched GitHub-hosted Windows build workflow installs hash-locked dependencies, runs the tests, builds the unsigned installer, runs the packaged self-test, and records the commit, dependency versions and package file hashes. It also checks the hash of every collected third-party notice.

The published 3.7.0 installer comes from this workflow:

- https://github.com/denishark333/SerialClipPRO-Local-AI/actions/runs/51676488201 for commit `6f9359b1337055b91ecaa4bfe02c853197b58522`, tagged `v3.7.0`. The installer in the Release is the file produced by this run, with SHA-256 `E0CE669D287360E14B7357DFE760BA7E1BCD9D30BCFD62769BCBA25AD50F6EFE`. The Ed25519 signature is a separate file, so signing did not change it. Its package contains 223 third-party notice files.

Two earlier runs, whose artifacts have expired, also completed successfully:

- https://github.com/denishark333/SerialClipPRO-Local-AI/actions/runs/47082778669 for commit `133a857576243220f5c23e462df404be84ff9a44`. The maintainer installed that build and completed a local-file Hybrid pipeline with Webcam + Content, Gemma 4 12B and NVIDIA NVENC, generating 16 clips.
- https://github.com/denishark333/SerialClipPRO-Local-AI/actions/runs/47141140407 for commit `b27489b7120a39eaccd20d7dffa3483ae646aaae`, which includes the third-party notices in the package.

The artifacts of run 51676488201 expire on 7 January 2027. The installer itself stays available in the Release.

For the published commit, `6f9359b`, the regular test workflow passed, with 954 backend tests plus the frontend checks: https://github.com/denishark333/SerialClipPRO-Local-AI/actions/runs/51676465680.

## Signing and responsibilities

The maintainer is the author, reviewer and release/signing approver. External contributions are reviewed before merging. GitHub MFA is enabled; SignPath MFA will be configured with the account. Signing requests will require manual approval.

Current official updates use a detached Ed25519 signature with a private key outside the repository. Authenticode is not enabled yet. The build validation workflow has no signing credentials and publishes no Releases. After integration, the final installer will receive Authenticode signing before its SHA-256 and Ed25519 signature are generated.

- [Code signing policy](CODE_SIGNING.md)
- [Privacy policy](../PRIVACY.md)
- [Component and redistribution documentation](../THIRD_PARTY_COMPONENTS.md)
- [Third-party credits](../THIRD_PARTY_LICENSES.md)

## Component disclosures and clarification requested

The CTranslate2 4.9.2 wheel includes NVIDIA cuDNN (`cudnn64_9.dll`, 9.10.2.21) in the package. Optional setup downloads cuBLAS 12.9.2.10 separately. NVIDIA terms are documented separately from CTranslate2's MIT license. Please confirm their treatment under the Foundation's component policy; we do not assume they qualify for the System Libraries exception.

Ollama model weights are downloaded on the user's PC, not embedded in the installer. Queried license layers for Gemma 4 12B, Qwen 3.5 9B and Qwen 3 14B carry Apache 2.0. Llama 3.1, an offered model and the fallback when none is selected, uses its Community License. Please confirm whether this separately downloaded model preparation affects eligibility.

Setup downloads Node.js 24.24.0 from nodejs.org with a pinned SHA-256 and keeps only `node.exe` and its license in the app's data folder. It is not part of the installer. yt-dlp runs it for about one second per YouTube video, with JavaScript from the bundled yt-dlp-ejs 0.9.0 and from YouTube's own player.

The package also includes third-party open-source libraries. We intend to sign our own application/installer artifacts, not to sign upstream DLLs as our own code. PyAV native components and their versioned source/build references are documented separately from PyAV's BSD source license; unresolved codec/native redistribution terms are not represented as fully certified.

The application checks for release availability automatically. Downloading and installing require user action and confirmation. Setup discloses internet and model/prerequisite downloads. The application starts the user's local Ollama in the system tray when it opens and closes it on exit, only if it started it; the user can turn this off. The privacy policy describes those downloads, automatic availability checks, the remote logo and third-party services.

## Submission

Open https://signpath.org/apply and use the information above, with current build evidence. Submit this disclosure for eligibility review rather than claiming prior acceptance. The original license texts and notice packaging do not, by themselves, settle vendor licensing or Foundation eligibility.

## Orientação ao mantenedor

Este texto está pronto para adaptar aos campos da segunda candidatura. A primeira, recebida pela SignPath em 3 de dezembro de 2026, foi recusada por pouca visibilidade pública, sem apontar problema na estrutura do projeto. O envio é sempre feito pelo mantenedor. A inclusão de avisos não modifica o runtime e não deve ser descrita como aprovação das dependências pela Foundation.

Antes de enviar: conferir se o link do build ainda abre (os artefatos expiram em 7 de janeiro de 2027; depois disso, rodar de novo o **Installer validation**). A Microsoft encerrou o envio sem encontrar detecção, mas a determinação final aparece como pendente: não chamar o caso de falso positivo confirmado.
