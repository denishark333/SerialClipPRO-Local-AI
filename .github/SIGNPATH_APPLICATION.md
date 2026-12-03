# SignPath Foundation application draft

Status: prepared for maintainer submission; not sent and not approved.

## Project

- Name: Serial ClipPRO.
- Maintainer: Denis Carvalho / SerialHealer, [denishark333](https://github.com/denishark333).
- Public contact: contato.serialhealer@gmail.com.
- Repository: https://github.com/denishark333/SerialClipPRO-Local-AI
- Website: https://www.serialclip.pro/
- Downloads: https://github.com/denishark333/SerialClipPRO-Local-AI/releases
- Source license: MIT. Third-party components retain their respective terms.

## Description and maintenance

Serial ClipPRO is a Windows desktop application that prepares vertical clips from Twitch, YouTube and Kick VODs and local videos. It uses Whisper for transcription and Ollama models for curation, with Webcam + Content, React and Podcast layouts, customizable subtitles and per-clip review. Processing uses local models when local Ollama is configured; publication to social platforms is manual.

The project has public source, build scripts, bilingual documentation and changelogs, contribution and security policies, and a listing on AlternativeTo. Its maintainer receives user feedback and publishes fixes and new versions. Download totals are cumulative downloads, not a claim of unique or active users.

## Build and validation evidence

The manually dispatched GitHub-hosted Windows build workflow completed successfully at:
https://github.com/denishark333/SerialClipPRO-Local-AI/actions/runs/47082778669

It built commit `133a857576243220f5c23e462df404be84ff9a44`, ran tests and the packaged self-test, and uploaded an unsigned installer and evidence with dependency versions and package file hashes. The maintainer downloaded the installer and completed a local-file Hybrid pipeline with Webcam + Content, Gemma 4 12B and NVIDIA NVENC, generating 16 clips.

The notice-collection addition prepared after that run still requires a new workflow run. Do not describe the old run as testing that later addition. GitHub artifacts expire after 14 days; provide a current run if evidence expires.

Locally, this addition passed 385 backend tests, a desktop package build, packaged self-test with YuNet loading, and compilation of a separate validation installer. The collected directory contained 175 original notice files with verified hashes. Those local results do not replace the pending new GitHub workflow run.

## Signing and responsibilities

The maintainer is the author, reviewer and release/signing approver. External contributions are reviewed before merging. GitHub MFA is enabled; SignPath MFA will be configured with the account. Signing requests will require manual approval.

Current official updates use a detached Ed25519 signature with a private key outside the repository. Authenticode is not enabled yet. The build validation workflow has no signing credentials and publishes no Releases. After integration, the final installer will receive Authenticode signing before its SHA-256 and Ed25519 signature are generated.

- [Code signing policy](CODE_SIGNING.md)
- [Privacy policy](../PRIVACY.md)
- [Component and redistribution documentation](../THIRD_PARTY_COMPONENTS.md)
- [Third-party credits](../THIRD_PARTY_LICENSES.md)

## Component disclosures and clarification requested

The CTranslate2 4.8.2 wheel includes NVIDIA cuDNN (`cudnn64_9.dll`, 9.10.2.21) in the package. Optional setup downloads cuBLAS 12.9.2.10 separately. NVIDIA terms are documented separately from CTranslate2's MIT license. Please confirm their treatment under the Foundation's component policy; we do not assume they qualify for the System Libraries exception.

Ollama model weights are downloaded on the user's PC, not embedded in the installer. Queried license layers for Gemma 4 12B, Qwen 3.5 9B and Qwen 3 14B carry Apache 2.0. Llama 3.1, an offered model and the fallback when none is selected, uses its Community License. Please confirm whether this separately downloaded model preparation affects eligibility.

The package also includes third-party open-source libraries. We intend to sign our own application/installer artifacts, not to sign upstream DLLs as our own code. PyAV native components and their versioned source/build references are documented separately from PyAV's BSD source license; unresolved codec/native redistribution terms are not represented as fully certified.

The application checks for release availability automatically. Downloading and installing require user action and confirmation. Setup discloses internet and model/prerequisite downloads. The privacy policy describes those downloads, automatic availability checks, the remote logo and third-party services.

## Submission

Open https://signpath.org/apply and use the information above, with current build evidence. Submit this disclosure for eligibility review rather than claiming prior acceptance. The original license texts and notice packaging do not, by themselves, settle vendor licensing or Foundation eligibility.

## Orientação ao mantenedor

Este texto está pronto para adaptar aos campos da candidatura. Não foi enviado pelo assistente. A inclusão de avisos não modifica o runtime, não substitui a Release publicada e não deve ser descrita como aprovação das dependências pela Foundation. Após o próximo workflow, acrescente a execução que validar a inclusão dos avisos.
