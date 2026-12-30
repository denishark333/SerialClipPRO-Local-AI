# Serial ClipPRO privacy policy

**English** | [Português](#política-de-privacidade-do-serial-clippro)

This policy describes the desktop application and its installer as of version 3.8.0. The project's public website and third-party websites opened by the application have separate network behavior and policies.

## Local processing and storage

By default, everything runs on the computer: speech transcription with Whisper, and curation with the Ollama service. Speech audio or text only leaves it if the user sets up one of the options described below. Serial ClipPRO does not upload source videos, transcripts or curation prompts to the maintainer's server. A selected online VOD is retrieved from its source platform for processing. Local files are read from the selected path.

If the user configures Ollama to use a remote service or a cloud-backed model, requests to that service follow its configuration and provider's policy; the local-processing description assumes local models and a local Ollama endpoint.

### Optional AI outside the computer

In **First Steps**, the user can choose another AI for curation and for **Text to post**: Gemini (Google) or Nemotron (NVIDIA) with their own API key, their ChatGPT account (OpenAI), or an OpenAI-compatible address they enter. None of these is used unless the user sets it up.

- **What is sent:** text only. For curation, the transcribed speech with its timings, the stream language, the **What to look for** field and the game terms. For **Text to post**, the clip's speech, its title and the game terms. Setting up an option also sends a short test request. Video, audio and the channel logo are not sent to the AI.
- **Where it goes:** directly from the computer to the chosen service, under that service's terms, limits and retention. It does not pass through the maintainer. With an entered address, the destination is whoever runs that address.
- **API keys** are stored in Windows Credential Manager and are not written to app files, logs or diagnostics. They can be removed in the app.
- **ChatGPT sign-in** happens on OpenAI's page in the browser; the app does not receive the password. The data that renews access is stored on the computer, encrypted by Windows, and is removed when the user signs out in the app.
- **Returning to local AI** stops these requests. Text already sent follows the service's retention policy.

### Optional cloud transcription

The default is Whisper on the computer, which sends nothing. For those who prefer it or need it, **First Steps** also lets Groq transcribe, with the user's own API key. It is not used unless the user sets it up.

- **What is sent:** the speech audio of the analyzed parts, without the pauses, the stream language and the game terms. Setting it up also sends a short silent audio as a test. The picture is not sent, and the clip is assembled on the computer.
- **Where it goes:** directly from the computer to Groq, under its terms and limits. It does not pass through the maintainer. Groq states that it does not keep the audio by default, but may keep data for up to 30 days to investigate failures and abuse ([how Groq handles data](https://console.groq.com/docs/your-data)).
- **The API key** is stored in Windows Credential Manager, like the AI keys.
- **Choosing On This PC again** stops these requests.

### Optional phone access

The **Phone** page opens the app in a phone's browser over the local network. It comes turned off; while it is off, the app only answers on the computer itself.

- **The connection is direct** between the phone and the computer, inside the local network. Videos, clips and settings shown on the phone do not pass through the maintainer or any other server. The connection is not encrypted (HTTP): use it only on networks you trust.
- **Who can connect:** only those who scan the QR Code on the computer's screen. Each code is valid for 2 minutes and for one phone. Changing API keys, signing in to accounts, deleting clips and updating the app are refused from the phone.
- **Videos sent from the phone** in **Free Mode** go straight to the computer, over the same local connection, and are kept there until the user removes them in the app. The originals stay on the phone.
- **What is stored:** on the computer, the phone's type and browser (for example, "iPhone · Safari"), the dates of connection and last use, and a hash of its access key. In the phone's browser, the access key, in a cookie, and an identifier, so it does not appear twice in the list. **Disconnect** ends a phone's access and removes it from the computer.

Clips, review sources, Free Mode takes, the channel profile (names, platforms and photo), transcripts, configuration, diagnostic logs and website profiles are stored on the computer. Installed builds normally use `%LOCALAPPDATA%/Serial ClipPRO`; development uses the project folder unless `CLIPPRO_DATA_DIR` is set. Social website sessions are saved in the local WebView2 profile. The app checks cookie names to indicate saved sessions; it does not send cookie values to the maintainer. Publishing through a social website is a manual user action.

## Network requests

- **At startup and while open:** the interface loads its logo from a Twitch CDN. It checks GitHub for a newer Release about five seconds after opening and every six hours. These requests expose ordinary connection information, such as IP address and request headers, to the provider. They do not include the user's videos or transcripts. Version 3.8.0 has no in-app switch to disable these automatic requests; failed requests do not prevent local processing.
- **Installation and repair:** setup downloads missing components, chosen Ollama models and the Whisper model. Providers include Microsoft, Ollama and its model registry, Hugging Face, the FFmpeg distribution provider, nodejs.org, and Python package infrastructure. Optional NVIDIA acceleration downloads the NVIDIA cuBLAS package from Python package hosting. Downloads can occur again if a component is absent or incomplete.
- **Optional AI and transcription:** when the user has chosen a service outside the computer, requests go to it as described above.
- **Phone access:** when turned on, the app also answers on the computer's local network address, on a port from 8770 to 8779. The phone's browser loads the interface logo from the same Twitch CDN.
- **Online video processing:** requests go to the VOD's platform and associated CDNs. Platforms may receive the selected video URL, connection information and other request data necessary to retrieve it.
- **Updates:** viewing release information contacts GitHub; downloading and installing an update require user action. Installers are downloaded from GitHub's release infrastructure and checked with the app's Ed25519 verification.
- **Social, support and donation links:** opening these services connects directly to the selected third party, which controls its own login, cookies, uploads and payment handling. The maintainer does not receive those passwords or payment details through the app.

No application analytics or automatic diagnostic-upload mechanism is implemented in the current application source. Logs can contain local paths, filenames and processing details; inspect them before sharing them in a public issue. The automatic logo and update requests above still occur even though the app does not implement analytics.

## Third-party services

Relevant policies include [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement), [Microsoft](https://privacy.microsoft.com/privacystatement), [Twitch](https://www.twitch.tv/p/en/legal/privacy-notice/), [Google and YouTube](https://policies.google.com/privacy), [Hugging Face](https://huggingface.co/privacy), [Ollama](https://ollama.com/privacy), [OpenAI](https://openai.com/policies/privacy-policy/), [Groq](https://groq.com/privacy-policy) and [NVIDIA](https://www.nvidia.com/en-us/about-nvidia/privacy-policy/). Other video platforms, social sites and donation services provide their own policies on their respective websites. Downloads and embedded services are subject to their providers' terms, licenses and privacy policies.

## Retention and contact

Use Clear cache to remove eligible temporary files and old caches. It preserves clips, exports and website logins. Uninstalling the application preserves its data and AI models; remove those separately if you want to erase them, and consider whether Ollama or other applications share a model. Third-party services retain account data under their own policies.

Privacy questions: contato.serialhealer@gmail.com. For a vulnerability or suspected tampering, use the [security policy](.github/SECURITY.md).

## Política de privacidade do Serial ClipPRO

Esta política descreve o aplicativo desktop e o instalador na versão 3.8.0. O site do projeto e os serviços de terceiros abertos pelo app têm comportamento de rede e políticas próprios.

### Processamento e armazenamento locais

Por padrão, tudo roda no computador: a transcrição, com o Whisper, e a curadoria, com o serviço do Ollama. O áudio ou o texto das falas só sai dele se o usuário configurar uma das opções descritas abaixo. O Serial ClipPRO não envia vídeos, transcrições ou prompts da curadoria para um servidor do mantenedor. VODs online são obtidas na plataforma de origem; arquivos locais são lidos no caminho escolhido.

Se o usuário configurar o Ollama para um serviço remoto ou modelo em nuvem, os pedidos seguem essa configuração e a política do provedor; a descrição de processamento local pressupõe modelos e endpoint locais.

### IA opcional fora do computador

Em **Primeiros Passos**, o usuário pode escolher outra IA para a curadoria e para o **Texto para publicar**: Gemini (Google) ou Nemotron (NVIDIA) com a própria chave, a sua conta do ChatGPT (OpenAI) ou um endereço no formato da OpenAI que ele informar. Nenhuma é usada sem que o usuário a configure.

- **O que é enviado:** só texto. Na curadoria, as falas transcritas com os tempos, o idioma da live, o campo **O que procurar** e os termos do jogo. No **Texto para publicar**, a fala do corte, o título dele e os termos do jogo. Configurar uma opção também envia um pedido curto de teste. Vídeo, áudio e a logo do canal não são enviados para a IA.
- **Para onde vai:** direto do computador para o serviço escolhido, sob os termos, limites e retenção dele. Não passa pelo mantenedor. Com um endereço informado, o destino é quem administra aquele endereço.
- **As chaves** ficam no Gerenciador de Credenciais do Windows e não são gravadas em arquivos do app, logs ou diagnósticos. Podem ser removidas no app.
- **O login do ChatGPT** acontece na página da OpenAI, no navegador; o app não recebe a senha. Os dados que renovam o acesso ficam no computador, cifrados pelo Windows, e são apagados ao sair da conta no app.
- **Voltar para a IA local** encerra esses envios. O texto já enviado segue a retenção do serviço.

### Transcrição na nuvem opcional

O padrão é o Whisper no computador, que não envia nada. Para quem preferir ou precisar, **Primeiros Passos** também permite que a Groq transcreva, com a chave do próprio usuário. Ela não é usada sem que o usuário a configure.

- **O que é enviado:** o áudio das falas dos trechos analisados, sem as pausas, o idioma da live e os termos do jogo. Configurar também envia um áudio curto, em silêncio, como teste. A imagem não é enviada, e o corte é montado no computador.
- **Para onde vai:** direto do computador para a Groq, sob os termos e limites dela. Não passa pelo mantenedor. A Groq declara que não guarda o áudio por padrão, mas pode manter dados por até 30 dias para investigar falhas e abusos ([como a Groq trata os dados](https://console.groq.com/docs/your-data), em inglês).
- **A chave** fica no Gerenciador de Credenciais do Windows, como as da IA.
- **Voltar para Neste PC** encerra esses envios.

### Acesso pelo celular opcional

A página **Celular** abre o app no navegador do telefone, pela rede local. Ela vem desligada; enquanto está assim, o app só responde no próprio computador.

- **A conexão é direta** entre o celular e o computador, dentro da rede local. Vídeos, cortes e configurações mostrados no celular não passam pelo mantenedor nem por outro servidor. A conexão não é criptografada (HTTP): use só em redes de confiança.
- **Quem pode conectar:** só quem ler o QR Code na tela do computador. Cada código vale por 2 minutos e para um celular. Mexer nas chaves de API, entrar em contas, excluir cortes e atualizar o app são recusados pelo celular.
- **Vídeos enviados pelo celular** no **Modo Livre** vão direto para o computador, pela mesma conexão local, e ficam nele até o usuário tirá-los no app. Os originais continuam no celular.
- **O que fica guardado:** no computador, o tipo do aparelho e o navegador (por exemplo, "iPhone · Safari"), as datas da conexão e do último uso e um hash da chave de acesso. No navegador do celular, a chave de acesso, num cookie, e um identificador, para ele não aparecer duas vezes na lista. **Desconectar** encerra o acesso do aparelho e o remove do computador.

Cortes, bases de revisão, takes do Modo Livre, o perfil do canal (nomes, redes e foto), transcrições, configurações, logs e perfis dos sites ficam no computador. A instalação normalmente usa `%LOCALAPPDATA%/Serial ClipPRO`; o desenvolvimento usa a pasta do projeto, salvo configuração de `CLIPPRO_DATA_DIR`. As sessões dos sites ficam no perfil local do WebView2. O indicador de sessão consulta nomes de cookies, sem enviar seus valores ao mantenedor. Publicar nos sites exige ação manual do usuário.

### Conexões de rede

- **Ao abrir e durante o uso:** a interface carrega sua logo de uma CDN da Twitch. Consulta novas versões no GitHub cerca de cinco segundos após abrir e a cada seis horas. Os provedores recebem dados comuns da conexão, como IP e cabeçalhos, sem os vídeos e transcrições. A versão 3.8.0 não oferece um controle no app para desligar essas consultas automáticas; falhas nessas conexões não impedem o processamento local.
- **Instalação e reparo:** são baixados componentes ausentes, modelos escolhidos do Ollama e o Whisper. Participam Microsoft, Ollama e seu registro de modelos, Hugging Face, o distribuidor do FFmpeg, o nodejs.org e a infraestrutura de pacotes Python. A aceleração NVIDIA opcional baixa o pacote cuBLAS. Componentes ausentes ou incompletos podem exigir novos downloads.
- **IA e transcrição opcionais:** quando o usuário escolhe um serviço fora do computador, os pedidos vão para ele, como descrito acima.
- **Acesso pelo celular:** quando ligado, o app também responde no endereço do computador na rede local, numa porta de 8770 a 8779. O navegador do celular carrega a logo da interface da mesma CDN da Twitch.
- **VODs online:** a plataforma e suas CDNs recebem os pedidos necessários para obter o vídeo, incluindo a URL escolhida e dados da conexão.
- **Atualizações:** a consulta usa o GitHub; baixar e instalar exigem ação do usuário. Os instaladores vêm da infraestrutura de Releases e passam pela verificação Ed25519 do app.
- **Redes sociais, apoio e doações:** abrir um serviço conecta o usuário diretamente ao terceiro, que controla login, cookies, uploads e pagamentos. O app não fornece essas senhas ou dados de pagamento ao mantenedor.

O código atual do aplicativo não implementa analytics nem envio automático de diagnóstico. Logs podem conter caminhos, nomes de arquivos e detalhes do processamento: revise-os antes de publicar em uma Issue. A ausência de analytics não elimina as conexões automáticas de logo e atualização descritas acima.

### Serviços de terceiros e retenção

As políticas dos principais serviços estão vinculadas na seção em inglês acima. Plataformas de vídeo, redes sociais e serviços de doação também informam suas políticas nos respectivos sites. Downloads e serviços incorporados seguem os termos, licenças e políticas dos provedores.

Limpar cache remove temporários e caches elegíveis, preservando cortes, exportações e logins. Desinstalar preserva dados e modelos; para apagá-los, remova-os separadamente, considerando modelos compartilhados com o Ollama ou outros aplicativos. Dados em serviços externos seguem a retenção de cada serviço.

Contato: contato.serialhealer@gmail.com. Para vulnerabilidades ou suspeita de adulteração, consulte a [política de segurança](.github/SECURITY.md).
