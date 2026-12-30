# Serial ClipPRO: guia completo

[English](GUIDE.md) | [Português](GUIDE.pt-BR.md)

O [README](README.pt-BR.md) apresenta o app. Aqui ficam os detalhes: cada opção, as pastas, a atualização, os problemas comuns e como o app funciona por dentro.

# Uso

## Sua marca d'água

Cada corte pode levar a identidade do seu canal. Quando um corte é compartilhado ou repostado, seu nome vai junto, e quem encontrar o vídeo em outro lugar sabe onde assistir à live completa.

- **A sua imagem, não a do app:** use sua logo, uma assinatura ou o endereço do canal em PNG. Com fundo transparente, ela fica sobre o vídeo sem um retângulo em volta. O Serial ClipPRO não coloca nenhuma marca própria.
- **Configure uma vez:** na **Marca do Canal**, aba **Canal**, envie o PNG (até 5 MB e 4096 × 4096 pixels). O envio já ativa a marca d'água.
- **Tamanho e posição:** ajuste a largura na simulação. Na posição **Divisão**, a marca acompanha a divisão entre webcam e conteúdo; em **Manual**, você escolhe a posição horizontal e vertical; **Topo** a deixa fixa em cima. No enquadramento **Podcast**, ela usa sempre o **Topo**.
- **Clique em Salvar marca:** vale para todas as novas execuções. A **Revisão de Cortes** mantém a marca salva com aquele corte. Cortes já gerados não mudam.

Para desligar, desmarque **Aplicar marca aos cortes** e salve; a imagem continua guardada para depois.

## Perfil do canal

Ainda na aba **Canal**, o app guarda quem você é:

- **Seu nome ou apelido** e **Nome do canal**: quando você fala do seu canal e a transcrição erra, o app escreve o nome do seu jeito nas legendas e nas cenas, em todos os modos. O canal de outra pessoa fica como foi ouvido. Vale para os próximos vídeos.
- **Suas redes:** clique nos logos das que você usa: Twitch, YouTube, Kick, Instagram, TikTok e Facebook. O campo de cada uma é só para um nome diferente naquela rede; vazio, vale o nome do canal.
- **Foto de perfil:** uma imagem de até 15 MB, que você arrasta e aproxima para ajustar o recorte redondo.

As redes e a foto aparecem nas cenas do [Modo Livre](#modo-livre). Sem a foto, essas cenas mostram o seu rosto, tirado do próprio vídeo.

## Personalização das legendas

Na **Marca do Canal**, aba **Legendas**, escolha a aparência das legendas independentemente da marca d'água:

- **Onze fontes:** Bangers, Anton, Oswald, Space Grotesk, Orbitron, Audiowide, Freckle Face, Permanent Marker, Schoolbell, Sora e Edu QLD Hand. Os exemplos aparecem no estilo de legenda escolhido.
- **Quatro estilos:** Clássico mostra a frase inteira de uma vez; Destaque deixa a palavra falada 22% maior; Palavra forte mostra a frase pequena e branca, palavra por palavra junto com a fala, e uma palavra grande na cor escolhida; Fala na cena põe a fala dentro da imagem, com frases atrás da pessoa e frases na frente. Todos mantêm contorno e sombra para facilitar a leitura.
- **Palavra forte:** o app escolhe a palavra mais longa da frase, sem contar as muito comuns, e um nome próprio de duas ou três palavras conta como uma só. A palavra pode ser trocada na Revisão de Cortes. A chave **Brilho**, ao lado das cores, aparece só neste estilo e ilumina a palavra grande.
- **Fala na cena:** cada frase tem uma palavra grande, na fonte e na cor escolhidas, e as outras menores, em letra de pincel. Uma frase passa atrás da cabeça e a seguinte cai na frente. O app decide pelo enquadramento e por onde a cabeça está: sem espaço em cima dela, ou sem ninguém no vídeo, a frase fica na frente. Para passar por trás, ele recorta a pessoa no seu PC, com os mesmos modelos do Texto animado, e por isso o corte demora mais para ficar pronto.
- **Zoom na Fala na cena:** em poucas palavras fortes, cerca de uma a cada 6 segundos, a imagem se aproxima da pessoa. No Webcam + Conteúdo só a webcam cresce; com a pessoa na tela cheia, cresce a imagem toda. Se ela já está perto da câmera, o zoom diminui ou não acontece. A chave **Zoom** fica ao lado das cores, só neste estilo, e vem ligada.
- **Dez cores** e **tamanho de 50% a 130%**. Abaixo de 100%, a legenda inteira encolhe, letra e largura, e continua centralizada; acima de 100%, só a letra cresce. Os cards de escolha mantêm um tamanho fixo de exemplo; a simulação acompanha os ajustes.
- **Embaixo, Divisão, Topo e Automática:** Embaixo e Topo mantêm a legenda na extremidade escolhida. Divisão usa a emenda entre webcam e conteúdo, voltando para baixo sem webcam ou no close. Automática mantém a legenda embaixo na Webcam + Conteúdo e no React. No Podcast, Divisão e Automática acompanham o plano: na emenda da tela dividida e embaixo no close. Na Fala na cena, a posição vale para as frases da frente: Automática escolhe pelo enquadramento (na divisão, com a webcam em cima; no peito, com a pessoa na tela cheia) e, com Topo, o app deixa todas na frente.
- **Personalizada:** arraste a legenda para cima ou para baixo na simulação (ou use as setas do teclado) para colocá-la em qualquer altura, entre 5% e 95%, em todas as montagens, inclusive no Podcast. Ela é salva ao soltar.
- **Interface das plataformas:** os botões **Shorts**, **Reels** e **TikTok** acima da simulação desenham onde cada app mostra controles, textos e a coluna de botões, e uma mensagem diz se a legenda está livre. É só um guia: não muda o corte. Reels vale para Instagram e Facebook.
- **Legenda nos cortes:** a chave ao lado do título desliga a legenda queimada nos cortes novos e na Revisão de Cortes. A transcrição continua, porque a curadoria depende dela, e as escolhas de legenda ficam guardadas.
- **Salvamento automático:** as escolhas valem para novas execuções e ao aplicar a **Revisão de Cortes**, inclusive em cortes antigos. Funcionam com a marca desativada. Alterações durante uma execução valem para a próxima. A marca d'água continua sendo confirmada em **Salvar marca**.

Bangers, amarelo, 100% e Automática continuam sendo os padrões. Escolher outra aparência só altera um vídeo existente quando ele é gerado novamente.

**Título no vídeo:** no cartão de mesmo nome, na aba **Canal**, a chave **Título nos cortes** liga uma frase fixa durante o corte inteiro. Ela vem desligada. A IA da curadoria sugere o título de cada corte, e a sugestão fica guardada mesmo com a chave desligada. Escolha a cor e o tamanho no cartão e arraste o título na simulação para mudar a altura. O título de cada corte se muda ou apaga na **Revisão de Cortes**.

- **Fonte do título:** por padrão é igual à da legenda; escolha outra se quiser.
- **Estilo do título:** **Simples**, **Adesivo**, **Caixa**, **Faixa rasgada** ou **Tarja preta**. A cor do título vira a cor do texto (Simples e Adesivo), da caixa, da faixa ou da palavra em destaque na tarja. Sobre a caixa e a faixa, o texto sai preto ou branco, o que der mais leitura.
- **Palavra em destaque na tarja:** o app usa a mais longa. Na Revisão, clique em outra palavra para trocar naquele corte.
- **Tudo em MAIÚSCULAS:** vale para todos os estilos.

## Instalação e primeiro uso

1. Baixe o instalador em **Releases**, execute-o e escolha o idioma (português ou inglês). O app abre no mesmo idioma, e você pode trocar depois em **PT | EN**.
2. Na página **Componentes**, escolha:
   - **Modelos de IA:** marque um ou mais. O **Gemma 4 12B** é o recomendado (precisa de ~10 GB de memória de vídeo); o **Llama 3.1 8B** é o mais leve. Se nenhum for marcado, o Llama 3.1 é instalado.
   - **Aceleração NVIDIA (CUDA):** transcrição ~4x mais rápida em placas NVIDIA (download de 528 MB). Vem marcada quando há placa NVIDIA.
   - Os componentes essenciais (aplicativo, FFmpeg, Node.js, Ollama, Whisper, WebView2 e curl_cffi) são sempre instalados.
3. Aguarde a preparação: a barra mostra cada download e verificação.
4. Se aparecer a janela inicial do **Ollama**, prossiga com o **uso local**. Não é necessário usar modelos cloud.
5. Ao final, abra o Serial ClipPRO pelo instalador ou pelo atalho criado.

Nos próximos usos, basta abrir o atalho **Serial ClipPRO**. Outros modelos podem ser instalados depois com `ollama pull nome-do-modelo` e escolhidos em **Primeiros Passos**.

### Escolher a IA da curadoria

O card de IA em **Primeiros Passos** tem quatro abas. Abrir uma aba já configurada passa a usar aquela IA. Durante uma geração, a troca é recusada.

- **IA local** (padrão): os modelos do Ollama instalados no PC.
- **API Key:** escolha o modelo do Gemini ou o Nemotron 3 Ultra, crie a chave no site do serviço e cole no app. Ela só é guardada se responder a um teste. O Nemotron é experimental: o acesso grátis da NVIDIA é só para testar e avaliar, sem dados pessoais, e convém conferir os títulos que ele sugere.
- **ChatGPT:** clique em **Continuar com ChatGPT** e entre na página da OpenAI, no navegador. A curadoria usa o limite do seu plano; se ele acabar, a geração para com um aviso.
- **Avançado:** para quem já usa um programa com endereço no formato da OpenAI, como o 9Router ou o LM Studio. Informe o endereço, o modelo (**Buscar modelos** lista os disponíveis) e a chave, se houver. Endereços `http` valem só neste PC e na rede da casa; fora dela, só `https`.

Os modelos da nuvem do Ollama aparecem com o selo **nuvem**. Sempre que a IA em uso estiver fora do PC, um aviso aparece perto do **Iniciar Geração**. O que é enviado está na [política de privacidade](PRIVACY.md#política-de-privacidade-do-serial-clippro).

### Transcrição das Falas

O card **Transcrição das Falas**, em **Primeiros Passos**, já vem em **Neste PC**: o Whisper roda no computador, grátis e sem limite, e nada precisa ser mudado.

Para quem preferir ou precisar, como num PC em que a transcrição demora demais, a aba **Na Nuvem (API Key)** usa um Whisper maior, da Groq, com a sua chave. Crie a chave no site dela e cole no app, que a testa antes de guardar. O áudio das falas vai para a Groq, sem as pausas; a imagem, não. O mesmo áudio não é enviado de novo e, se o limite por hora da sua conta acabar, o app mostra a contagem e continua sozinho. Para voltar, é só abrir **Neste PC**.

### Durante a preparação

- É necessária conexão com a internet.
- Os modelos exigem downloads de vários GB e espaço disponível em disco.
- O Windows pode solicitar permissão para instalar componentes.
- Em falhas de rede, tente novamente no instalador ou use **Preparar ou reparar Serial ClipPRO** no menu Iniciar.
- Se houver solicitação de reinício, reinicie o computador e use esse mesmo atalho para concluir.
- A preparação do Whisper pode levar alguns minutos.

Python e Node.js não precisam estar instalados no computador de destino: a instalação baixa uma cópia do Node.js só para o app, sem mexer na que você já tiver.

## Primeiro teste

Comece com um vídeo curto antes de processar uma VOD longa:

1. Escolha o modo de análise, no topo do painel do Pipeline.
2. Informe o link de uma VOD (Twitch, Kick ou YouTube) ou selecione um arquivo local. Lives em andamento não são aceitas. Em **Configurações avançadas**, escolha o idioma da live.
3. Ajuste o enquadramento e a marca, se desejar.
4. Inicie o processamento.
5. Revise os vídeos na galeria e exporte seus favoritos.

Prefere ir passo a passo? **Ver em etapas**, no topo do Pipeline, abre um caminho guiado (Origem, Formato, Análise e Momentos); **Painel completo** volta à tela de sempre. O Monitoramento mostra uma previsão de tempo para a sua máquina, a partir das últimas gerações.

Mantenha o computador ligado durante o processamento. O app impede que o Windows suspenda no meio de uma execução; a tela ainda pode desligar.

## Fila de Vídeos

Para processar vários vídeos sem ficar por perto, abra **Fila de Vídeos** na barra lateral.

1. Cole um link em cada campo ou escolha arquivos. São três campos para começar, e **Mais um campo** abre outros, até 10. A lista guarda até 100 vídeos.
2. Clique num campo para escolher o modo, a quantidade de cortes, as configurações avançadas e o Modo Estúdio só daquele vídeo. **Usar nos outros campos** copia as escolhas.
3. Clique em **Iniciar fila**.

Os vídeos rodam um por vez. Enquanto isso, você pode adicionar outros e mudar a ordem, ajustar ou remover os que esperam. **Pausar depois deste vídeo** termina o atual e para; **Parar agora** interrompe na hora, e esse vídeo recomeça do início depois. A **Marca do Canal** salva ao iniciar vale para a fila inteira.

Um vídeo com problema vai para **Já processados** com o motivo, e a fila segue. Se a internet cair, ele ganha mais uma tentativa depois de uns 10 minutos. A fila só para quando o problema vale para todos, como a IA fora do ar, o disco cheio ou o YouTube recusando os downloads. A lista fica salva: se o app fechar, abra e clique em **Iniciar fila**.

## Modo Livre

Para quem grava falando para a câmera. Você sobe os takes, e o app devolve um vídeo em pé, pronto para o Shorts, o Reels e o TikTok. Não usa a IA da curadoria.

1. Na barra lateral, abra **Modo Livre**, no PC ou [no celular](#usar-pelo-celular), e escolha os vídeos. Dá para marcar vários de uma vez.
2. Segure e arraste para mudar a ordem, e confira o **Idioma da fala**.
3. Clique em **Montar meu vídeo**. O app tira os silêncios, junta os takes, faz a legenda, procura as cenas na fala e salva o vídeo na Galeria.

**Takes:** até 30, com até 10 minutos e 8 GB cada um. O vídeo pronto vai até 3 minutos, já sem os silêncios. Um take gravado deitado também serve: o app acompanha a pessoa no quadro em pé ou, se ela não couber, mostra a imagem inteira com o fundo desfocado. Vídeos em HDR, como os do iPhone, têm as cores convertidas para não saírem lavadas.

**As cenas e o que as chama:**

| Cena | Exemplos de fala |
|---|---|
| **Like e inscrição** | “deixa o like”, “se inscreve no canal” |
| **Suas redes** | “me segue na Twitch” mostra só ela; “me segue nas redes” mostra todas |
| **Links na descrição** | “o link está na descrição” |
| **Número** e **Medida** | “custa 50 reais”, “tem 1 metro e 80” |
| **Apresentação** | “eu sou o…”, “bem-vindos ao canal…” |
| **Tempo e data** | “em 5 minutos”, “no dia 15 de março” |
| **Lista** | “primeiro… segundo… terceiro…” |
| **Certo e errado** | “isso é mito”, “isso é verdade” |
| **Comparação** | “antes e depois” |
| **Subiu ou caiu** | “caiu 30%” |
| **Objetos do assunto** | jogo, viagem, filme, música, campeonato |

São só exemplos: há outros jeitos de dizer cada coisa. O app reconhece as palavras, não o sentido da frase, e na dúvida não coloca nada. Por enquanto, as cenas funcionam em português e inglês; em outros idiomas, o vídeo sai com os cortes e a legenda. Cada informação aparece só quando a palavra é dita.

**Depois de pronto,** a lista **Cenas que o app colocou** mostra cada uma. **Trocar** oferece outros modelos e deixa corrigir o que está escrito, **Tirar** deixa o vídeo sem ela e **Pôr de volta** desfaz. O app refaz o vídeo sozinho. O resultado é um corte como os outros: abre na **Revisão de Cortes** e na **Edição de Cortes**, com a legenda, a logo e a cor da sua **Marca do Canal**.

**No iPhone,** o próprio aparelho prepara cada vídeo antes de entregar ao navegador, e nos longos isso leva um tempo. Só depois o envio para o PC começa, com a porcentagem de cada take. Deixe a tela acesa até os envios terminarem; durante a montagem, pode bloquear.

O app trabalha com cópias dos takes, que ficam no seu PC até você clicar em **Tirar todos**. O **Limpar cache** não mexe nelas, e os vídeos originais continuam onde estão.

## Usar pelo celular

O mesmo app abre no navegador do telefone, sem instalar nada. O PC faz o trabalho e precisa ficar ligado, com o app aberto (pode ser minimizado). É opcional e vem desligado.

1. Na barra lateral, abra **Celular** e ligue o **Acesso pelo celular**. Se o Windows perguntar sobre o firewall, clique em **Permitir**.
2. Deixe o celular no Wi-Fi do mesmo roteador do PC. O PC pode estar no cabo.
3. Aponte a câmera para o QR Code e toque no link.

O que você muda no celular aparece no PC, e o contrário também. Cada QR Code vale 2 minutos e um celular; em **Seus celulares** você vê até 10 aparelhos e desconecta qualquer um. Não funciona pela internet, e a conexão não é criptografada: use só em redes de confiança.

Continuam só no PC: escolher arquivos do computador, excluir cortes, enviar para o CapCut, chaves e contas de IA, **Limpar cache** e atualizações. Um arquivo já escolhido no PC pode ser usado pelo celular. Testado no iPhone, com o Safari; no Android, ainda falta testar num aparelho de verdade.

## Onde ficam os arquivos?

O programa fica em `%LOCALAPPDATA%\Programs\Serial ClipPRO\`. Os dados ficam separados, em:

`%LOCALAPPDATA%\Serial ClipPRO\`

Cole esse caminho na barra de endereços do Explorador de Arquivos.

| Pasta | Conteúdo |
|---|---|
| `Cortes_Prontos` | Vídeos disponíveis na galeria. |
| `Cortes_Exportados` | Cópias dos cortes exportados em lote. |
| `transcricoes` | Cache de transcrições, amostras, mapas de áudio e curadoria. |
| `relatorios_curadoria` | Relatórios da análise. |
| `cache_revisao` | Bases para revisar e editar os cortes, com o recorte da pessoa usado no Texto animado. |
| `marca` | Logo, foto de perfil e configuração da marca do canal. |
| `livre` | Cópias dos takes do Modo Livre e o vídeo que está na tela dele. |
| `fila` | A lista da Fila de Vídeos e a marca usada nela. |
| `logs` | Registros de diagnóstico. |
| `fontes` | Fontes usadas na legenda e no título. |
| `audios_efeitos` | Áudios que você escolheu para o efeito To Be Continued. |
| `tools` | FFmpeg, Node.js e, se instalada, a aceleração NVIDIA. |
| `atualizacao` | Instalador baixado pelo atualizador do app; apagado sozinho depois da atualização. |

Cada corte avaliado pela IA mostra uma nota de 0 a 10 num círculo (vermelho de 0 a 3, amarelo de 4 a 7, verde de 8 a 10), calculada a partir das notas de interesse, clareza e desfecho; pare o mouse sobre o vídeo, ou clique na nota, para abrir a prévia com essas notas, o que acontece e a fala marcante, e **Ordenar por nota** põe os melhores primeiro (a Revisão de Cortes segue a mesma ordem). Sugestões automáticas e cortes antigos ficam sem nota.

Excluir um corte da galeria não apaga as cópias já exportadas. O botão **Baixar** permite escolher onde salvar um vídeo individual.

## Redes sociais

A aba **Social • Publicar** abre os sites oficiais do YouTube, TikTok, Instagram, Kick e Twitch numa janela do app. Você entra na conta uma vez e o login fica salvo; o selo **Logado** mostra as plataformas com sessão salva. No envio, o seletor de arquivos do site já abre na pasta **Cortes_Exportados**, e a publicação termina no próprio site. BiliBili aparece como **Em breve**.

Para o título, a descrição e as hashtags, use **Texto para publicar**, em cada corte da galeria: a IA sugere no idioma da live, você edita e copia. O texto fica salvo com o corte.

Login e publicação são feitos manualmente nos sites das plataformas. O aplicativo não publica automaticamente.

Se uma plataforma recusar o login na janela integrada, utilize **Abrir no navegador**.

## Atualização

**Pelo próprio aplicativo (a partir da 3.0.1):**

1. Ao lado da versão, no topo do app, fica o botão **Verificar Atualizações**. O app confere sozinho, em silêncio, ao abrir e a cada 6 horas: quando há versão nova, o botão acende em verde e mostra **Atualização X disponível**. Clique nele (ou clique em **Verificar Atualizações** a qualquer momento).
2. Veja o que mudou, nas notas da versão no idioma da interface, e clique em **Baixar atualização**.
3. Com o download verificado, clique em **Instalar agora**. O app fecha, o instalador mostra o progresso e o Serial ClipPRO reabre sozinho.

A verificação automática só consulta o GitHub para saber se há versão nova; nada é baixado nem instalado sem o seu clique. A instalação fica bloqueada enquanto um corte está sendo processado, revisado ou pré-visualizado.

**Manualmente (necessário uma vez para passar da 3.0.0 para a 3.0.1):**

1. Aguarde o processamento terminar e feche o aplicativo.
2. Baixe o instalador da nova versão em **Releases**.
3. Execute o instalador.

As atualizações substituem a versão anterior no mesmo lugar (uma instalação, um atalho) e preservam vídeos, configurações e modelos. Consulte as notas da Release para eventuais instruções específicas.

## Problemas comuns

**O Windows mostra "O Windows protegeu o computador" (SmartScreen).**
O instalador ainda não tem um certificado pago de assinatura de código, então o Windows não reconhece o autor. Clique em **Mais informações** e depois em **Executar assim mesmo**. Baixe só pelas Releases deste repositório ou por [serialclip.pro](https://www.serialclip.pro/). Para ter certeza de que o arquivo é o original, compare o SHA256 dele com o das notas da versão (`Get-FileHash` no PowerShell).

**O antivírus bloqueou ou removeu o app.**
Apps empacotados com PyInstaller (Python) costumam ser acusados pela detecção heurística, um falso positivo. Se você baixou pelas fontes oficiais acima, restaure o arquivo da quarentena e adicione uma exceção para a pasta do Serial ClipPRO. Você também pode informar o falso positivo ao fabricante do antivírus.

**O topo do app mostra "Local AI Engine Indisponível", ou o Ollama aparece como "Fechado".**
O Ollama não está aberto. O app abre o Ollama junto com ele e leva alguns segundos; se o aviso continuar, abra o **Ollama** pelo menu Iniciar. Para o app não abrir nem fechar o Ollama, desligue a opção no card de IA dos **Primeiros Passos**. Se o Ollama aparecer como **Modelo ausente** (amarelo), o modelo escolhido em **Primeiros Passos** não está instalado: escolha outro lá ou instale com `ollama pull nome-do-modelo`.

**Ao aplicar a revisão, o app diz que o vídeo está aberto em outro programa.**
Enquanto um player ou editor usa o arquivo, o Windows não deixa trocá-lo. Feche o programa e aplique de novo: a janela reabre com as suas alterações.

**A IA fora do PC parou por limite, saldo ou chave.**
O app mostra o motivo. Os blocos já analisados ficam guardados: depois de resolver no serviço, gere o mesmo vídeo de novo e a análise continua deles. Se preferir, volte para a **IA local** em **Primeiros Passos**.

**O celular não abre a página do QR Code.**
Quase sempre é uma destas quatro coisas:

- **Firewall:** no menu Iniciar do Windows, procure "Permitir um aplicativo pelo Firewall do Windows" e marque as caixas Privada e Pública do Serial ClipPRO.
- **Rede de convidados:** ela não deixa um aparelho ver o outro. Use a rede principal do roteador.
- **Repetidor ou segundo roteador:** ele pode criar outra rede. Conecte o PC e o celular ao mesmo aparelho.
- **Dados móveis:** se o celular insistir em usar o 4G ou 5G, desligue os dados na hora de ler o código.

**O YouTube pede para confirmar que você não é um robô.**
O YouTube bloqueou sua rede por um tempo, geralmente depois de muitos acessos seguidos ou com VPN. Não é um problema do vídeo: tente mais tarde ou em outra rede, ou baixe o vídeo e use a aba **Arquivo**.

**"Pouco espaço livre" ou "o disco encheu".**
O app confere o espaço livre antes de começar. Use **Limpar cache**, na barra lateral, (as bases da Revisão costumam ser a maior parte) ou libere espaço no disco onde ficam os dados do app. Os cortes já prontos são mantidos.

**Um link de live não é aceito.**
O app trabalha com vídeos completos. Quando a live terminar, use o link do VOD, por exemplo `twitch.tv/videos/…` ou `kick.com/canal/videos/…`.

Não achou seu problema aqui? Veja abaixo como relatar.

## Problemas e sugestões

O projeto está em desenvolvimento. Para relatar um problema, abra uma **Issue** neste repositório; o botão **Relatar um problema**, na barra lateral do app, abre o formulário direto.

O jeito mais rápido: no app, clique em **Copiar diagnóstico** (ao lado do Monitoramento, ou no painel **Hardware & Pastas**, em Primeiros Passos) e cole o texto na Issue. Ele já traz a versão, o Windows, o processador, a memória RAM, as placas de vídeo, o modelo de IA, o espaço livre e as últimas linhas do `errors.log`, sem a sua pasta de usuário nem links assinados. Depois, informe:

- Origem do vídeo e modo de análise utilizado.
- Etapa em que ocorreu o problema.
- Mensagem de erro e, se possível, uma captura de tela.

Para problemas de instalação, consulte:

`%LOCALAPPDATA%\Serial ClipPRO\instalacao.log`

Para problemas ao atualizar pelo app, consulte também `%LOCALAPPDATA%\Serial ClipPRO\logs\atualizacao.log`.

Revise os logs antes de publicá-los e remova informações pessoais, tokens ou URLs privadas.

# Detalhes técnicos

## Rodar pelo código: detalhes

Os comandos para rodar e testar estão no [README](README.pt-BR.md#uso-pelo-código).

Abra http://127.0.0.1:8765. Para desenvolvimento com atualização automática, mantenha o backend ligado e execute `npm run dev` em `frontend`; acesse a URL indicada pelo Vite. Em **Arquivo**, clique em **Selecionar vídeo** para abrir o seletor do Windows (também no modo navegador local); o vídeo é usado diretamente, sem upload ou cópia. Em **Link**, cole a URL no campo digitável.

Fechar a aba do navegador não encerra o servidor. Para encerrar, pressione **Ctrl+C no terminal que executou `main.py`** e aguarde o retorno do prompt antes de iniciar novamente. O encerramento solicita cancelamento do pipeline e aguarda as tarefas terminarem; chamadas de modelos podem demorar a responder. Se a porta estiver ocupada, a inicialização informa o conflito sem abrir outra aba. No desktop, feche a janela após terminar/cancelar o processamento; revisões e previews também bloqueiam o fechamento enquanto estão ativos. Encerramento forçado pelo Gerenciador de Tarefas não garante a limpeza de subprocessos ou temporários.

`CLIPPRO_DATA_DIR` mantém os dados dos testes fora da pasta do projeto. As verificações conferem as mensagens em português, então `CLIPPRO_IDIOMA` fixa esse idioma qualquer que seja o do Windows. A mesma suíte roda no GitHub Actions a cada push e pull request. Os testes que precisam do FFmpeg são pulados quando ele não está no PATH.

## Instalador - Windows x64

A distribuição usa um único `Serial-ClipPRO-X.Y.Z-Setup-x64.exe` (Inno Setup). A página de componentes mostra os essenciais (fixos) e as opções: modelos de IA e aceleração NVIDIA. Depois da cópia dos arquivos, o assistente executa `bootstrap.ps1` sem console, com `-Modelos` e `-Gpu`; o script emite linhas `@@PROGRESSO|pct|mensagem`, que o assistente usa na barra de progresso.

- Modelos são baixados pela API do Ollama; se o Ollama for antigo demais para um modelo, ele é atualizado e o download refeito. O mais forte entre os escolhidos vira o modelo da curadoria (`config_ia.json`).
- O yt-dlp precisa de um programa que rode JavaScript para abrir os vídeos do YouTube: a instalação baixa o pacote oficial do Node.js (versão e SHA256 fixos) e extrai só o `node.exe` e a licença para `tools/node`, fora do PATH. Ele trabalha por cerca de um segundo por vídeo. Se o download falhar, a instalação continua; pelo código-fonte, vale um Node.js 22+ ou o Deno que estiver no PATH.
- A aceleração NVIDIA baixa o pacote oficial `nvidia-cublas-cu12` do PyPI (SHA256 fixo) e extrai só `cublas64_12.dll` e `cublasLt64_12.dll` para `tools/cuda`; o CTranslate2 já traz o cuDNN.
- O atalho **Preparar ou reparar** roda a mesma preparação; sem escolha, mantém o modelo já configurado.

O programa fica em `%LOCALAPPDATA%/Programs/Serial ClipPRO/`, separado dos dados em `%LOCALAPPDATA%/Serial ClipPRO/`. Atualizações e desinstalação preservam vídeos, configurações e modelos. Feche o aplicativo após terminar/cancelar as operações antes de atualizar.

Para compilar, prepare um ambiente Python estável x64 chamado `build-env`, instale `requirements-build.lock.txt` (`pip install --require-hashes -r requirements-build.lock.txt`: cada pacote é conferido pelo SHA-256; ao mudar uma versão, rode `scripts/travar_hashes.py`), instale Inno Setup e execute `scripts/build_installer.ps1`. O resultado, seu SHA256 e sua assinatura (`.sig`) ficam em `dist/installer/`. O fluxo requer validação em Windows limpo antes de cada distribuição pública.

### Atualização pelo app

O botão **Verificar Atualizações** consulta a última Release do GitHub (`/api/atualizacao/*`, `core/atualizacao.py`). O cabeçalho chama `/api/atualizacao/verificar` em silêncio 5 segundos depois de abrir e a cada 6 horas, e só acende o botão quando há versão nova; o download e a instalação dependem do clique no modal. As notas da Release são mostradas como Markdown (`NotasMarkdown.jsx`), só no idioma da interface (o trecho depois de `<a id="english"></a>` é o inglês). O instalador é baixado para `atualizacao/` na pasta de dados e só é aceito com uma assinatura Ed25519 válida sobre a versão, o nome do arquivo e o SHA-256; a chave pública vem embutida no app. Depois do download, o app abre o instalador com `/SILENT /ATUALIZACAO=1` e fecha. Nesse modo, o instalador espera o app sair (`InitializeSetup` em `ClipPro.iss`), roda o `bootstrap.ps1` como reparo (sem `-Modelos`, mantendo o modelo escolhido no app) e só então reabre o app: a preparação abre e fecha o Ollama, e fecharia o do app. Toda instalação apaga a `_internal` antes de copiar, para não sobrarem bibliotecas da versão anterior. A versão nova apaga o instalador baixado ao abrir.

Cada Release (tag `vX.Y.Z`) precisa anexar o instalador **e** o `.sig`; sem a assinatura, o app leva o usuário à página da Release. O `build_installer.ps1` assina com a chave privada de `CLIPPRO_CHAVE_ATUALIZACAO` ou `%USERPROFILE%\.serialclippro\chave-atualizacao.pem`, que nunca entra no repositório (`scripts/chave_atualizacao.py gerar` cria o par de chaves; o app também confia numa chave reserva guardada fora do PC, criada com `gerar reserva`, para as atualizações continuarem se a principal se perder; `-SemAssinatura` pula a assinatura, só para testes locais).

O instalador verifica assinaturas dos instaladores Microsoft/Ollama e o SHA256 do FFmpeg, do Node.js e do pacote NVIDIA. Não altera exclusões nem desativa o Defender. Registra diagnóstico em `instalacao.log`, `self-test.json` e `models-setup.json` na pasta de dados.

O desktop bloqueia fechamento enquanto o pipeline estiver ativo: cancele e aguarde antes de fechar. Uma segunda instância desktop usando a mesma pasta de dados é recusada. `CLIPPRO_DATA_DIR` permite escolher outro diretório de dados; no desenvolvimento, os dados ficam na raiz do projeto.

## Processamento local e hardware

Por padrão, a transcrição e a análise por IA utilizam **Whisper e Ollama no computador**. A análise pode usar [outra IA](#escolher-a-ia-da-curadoria); a transcrição só sai do PC se você ligar a [transcrição na nuvem](#transcrição-das-falas); a renderização é sempre local.

- Com a **Aceleração NVIDIA** instalada, o Whisper transcreve na GPU; sem ela, ou sem placa NVIDIA, usa a CPU.
- O modelo de IA da curadoria roda no Ollama; o Gemma 4 12B precisa de ~10 GB de memória de vídeo para rodar inteiro na placa.
- A renderização tenta NVIDIA NVENC, depois AMD AMF, depois Intel QuickSync e, se nenhum estiver disponível, a CPU.
- Sem placa de vídeo, estimativa por hora de fala analisada, a partir de medições num Ryzen 9 9900X (processador recente): transcrição em cerca de 15 minutos; Gemma 4 12B em cerca de 24 minutos com 12 núcleos e 45 com 4; Llama 3.1 8B em cerca de 27 e 39. Processadores mais antigos demoram mais.
- O seletor de modelos, em **Primeiros Passos**, confere a memória de vídeo de placas NVIDIA e AMD para recomendar um modelo.

O processamento local não elimina a necessidade de internet para baixar modelos, acessar VODs e abrir as plataformas sociais.

## Modos e custo

- **Híbrido:** varre o áudio e combina picos com cobertura temporal. Até 40 amostras de 90 segundos por padrão (60 minutos de áudio para transcrição). Pode perder acontecimentos fora das amostras. Se a fonte (sem a abertura ignorada) couber nesse limite, ela é transcrita inteira, de forma contínua, sem amostras. Nas maiores, um corte que encosta na borda de uma amostra ganha mais 30 segundos de transcrição além dela, para terminar a frase. O limite de amostras é diferente do limite de cortes gerados.
- **Picos:** uma amostra por pico de áudio; todas são avaliadas e os cortes saem pela nota.
- **Aprofundado** (`contexto` na API): prepara e transcreve toda a fonte em blocos; custa mais CPU e leitura de mídia.
- **Meus trechos** (`manual`): não há varredura nem curadoria; cada trecho marcado vira um corte e só ele é transcrito, para a legenda. Um arquivo sem áudio é aceito. Com `juntar`, os trechos (de um ou mais vídeos locais, até 5 vídeos e 3 minutos no total) são cortados, normalizados para o tamanho, a taxa de quadros e o áudio do primeiro vídeo e emendados num vídeo só (`core/montagem.py`), que segue como um único trecho; os pontos de emenda ficam na base de revisão e aparecem tracejados na linha do tempo da Edição de Cortes.

A varredura percorre toda a fonte, mesmo sem salvar a VOD integral; o ffmpeg grava a posição com `-progress`, e a barra avança de 15% a 25% durante a varredura. Na Twitch, a análise usa a variante só de áudio; na Kick, a menor qualidade de vídeo (mesmo áudio). Mapa de áudio, amostras transcritas e blocos avaliados ficam em cache: uma nova execução da mesma VOD só refaz o que mudou (o mapa é refeito se a VOD cresceu).

Depois, cada corte é extraído da fonte. Se o download ficar 60 segundos sem avançar (por exemplo, uma queda de conexão com a CDN), o FFmpeg é encerrado e o trecho inteiro é baixado de novo, em até 3 tentativas, para uma instabilidade de rede não travar nem derrubar a execução. A extração entra alguns segundos antes do corte e corta exato depois de decodificar: vídeo e áudio de fontes separadas (como na Twitch) saem sincronizados.

A curadoria envia cada bloco ao modelo configurado com o idioma da live e as prioridades do campo **O que procurar**. A resposta segue um esquema JSON; a fala-chave de cada momento é conferida na transcrição, se ela estiver logo ao lado do corte, ele se estende até ela; momentos curtos são ampliados com a fala vizinha, candidatos adjacentes são fundidos e os limites são ajustados a frases completas e pausas. O corte mira até 90 segundos e só passa disso, até 120, para terminar a frase em andamento. Se a IA não aprovar nada, o app sugere trechos para revisão por sinais neutros (termos e foco informados, exclamações, perguntas, repetições, fala acelerada). No Ollama do PC, cada bloco tem até 9 minutos para ser avaliado; nos serviços pela internet, 3. Um bloco que esgota o limite não é repetido, e a análise segue para o próximo.

A renderização final e a revisão de legendas tentam NVIDIA NVENC, depois AMD AMF (`h264_amf`), depois Intel QuickSync (`h264_qsv`) e, se todos falharem, CPU com libx264; um encoder que falhar não é tentado de novo na sessão. Se um encoder travar (2 minutos sem nenhum quadro novo), ele é encerrado e o próximo assume; um render só lento não é interrompido. O áudio é normalizado em duas passagens a -14 LUFS. As etapas com Ollama/Whisper verificam cancelamento nos pontos disponíveis; nem toda chamada é interrompida instantaneamente.

Antes de preparar a mídia, o pipeline verifica se a IA em uso responde: no Ollama, se o modelo está instalado; nos serviços, a chave ou a conta e o modelo. Falhas técnicas não são apresentadas como rejeição editorial; só blocos sem avaliação tornam a curadoria parcial.

## Estúdio e marca

Com o **Modo Estúdio desligado**, há três opções de corte vertical: **Preencher a tela** (laterais cortadas), **Vídeo inteiro** (com fundo desfocado ou preto) e **Template**. O celular de prévia mostra como o corte fica.

- **Templates:** **Moldura branca**, **Moldura preta** e **Fundo desfocado** trazem o vídeo inteiro, centralizado, com o título no espaço de cima e a legenda automática no de baixo. Uma posição de legenda escolhida na Marca do Canal é respeitada. Nas molduras, o título no estilo Simples sai preto ou branco, sem contorno, para aparecer sobre o fundo.
- **Recorte da tela:** ligue a chave para mostrar uma parte da tela (FPS, minimapa, chat, placar) acima do vídeo, do começo ao fim do corte. Posicione o quadro rosa no vídeo e ajuste o tamanho pelo canto. Funciona só nos templates.

Os parágrafos abaixo tratam da prévia, da marca e do **Modo Estúdio ligado**.

O preview do estúdio junta **6 trechos de 10 segundos** espalhados pela VOD (em 10%, 26%, 42%, 58%, 74% e 90%), para conferir o enquadramento em momentos diferentes da live, como as câmeras diferentes de um podcast. Fontes curtas ou sem duração conhecida usam um trecho só (30:00 na Twitch, minuto 1 nas demais origens).

O enquadramento usa percentuais da imagem original. O preview acompanha a proporção da fonte e presets anteriores não são regravados automaticamente. O quadro da webcam pode ter qualquer formato: desenhe-o em volta da webcam como ela é (16:9, quadrada, vertical, panorâmica). A lupa mostra o espaço da webcam no corte como vai sair.

Na aba **Marca do Canal**, envie um PNG (até 5 MB, 4096 pixels por dimensão), ajuste tamanho/posição (pelos controles ou arrastando a marca na simulação) e salve. Pode ser logo ou texto transparente com o endereço do canal. A posição automática acompanha a divisão webcam/conteúdo; sem webcam, vale a posição vertical configurada. A simulação ilustra uma webcam 16:9, não o vídeo renderizado real. Cada nova execução recebe uma cópia estável da marca; não altera vídeos já gerados.

O envio de um PNG ativa a marca automaticamente. Para uma imagem já salva e desativada, marque **Aplicar marca aos cortes** e salve. Desmarcar e salvar desativa a aplicação. O terminal informa o estado da marca no início de cada execução.

Com o modo estúdio ativo, a webcam ocupa uma área 16:9 (1080 × 608) acima do conteúdo, sem cobri-lo. Um quadro 16:9 preenche essa área; em outros formatos, a webcam entra inteira e as sobras recebem a própria webcam desfocada, sem barras pretas e sem tirar espaço do conteúdo. Se, numa cena, a webcam estiver fora do quadro desenhado (deslocada ou do outro lado da tela), o detector de rostos a reencontra e o quadro vai junto, com o mesmo tamanho; só conta um rosto de tamanho compatível com a webcam e parado na cena, para personagens de jogo não confundirem. Sem um rosto confiável, vale o quadro desenhado. A lupa mostra o quadro reencontrado em cada cena. A montagem também troca sozinha por cena: com a câmera em tela cheia (um rosto grande na imagem), o corte vira um close vertical centrado no rosto; sem a webcam na cena (câmera desligada, tela de intervalo ou o streamer fora de quadro), fica só o conteúdo, no vertical inteiro. Cenas com menos de 1,5 s seguem a anterior. O conteúdo preenche toda a área abaixo, mantendo a proporção e cortando as laterais quando necessário, sem faixas de preenchimento. Sem webcam, o conteúdo ocupa o corte vertical inteiro. Nos dois casos, **Posição do conteúdo** (ou arrastar a moldura **Corte vertical** sobre o preview) escolhe qual parte da imagem fica no corte, da esquerda (0%) à direita (100%); o padrão é o centro (50%).

No **React** (Modo Estúdio → React), tudo isso vale, e o conteúdo também acompanha as pessoas do vídeo: em cada cena, um rosto parado no conteúdo, fora do quadro da webcam, com pelo menos 3,5% da largura da imagem e no mesmo lugar em duas das três amostras, vira o centro do recorte do conteúdo (e do corte vertical inteiro nas cenas só com conteúdo). Sem esse rosto, vale a **Posição do conteúdo**. Na Webcam + Conteúdo, o conteúdo fica sempre na posição escolhida.

Nos dois layouts, dois celulares ao lado da lupa mostram as montagens do corte (webcam + conteúdo; close ou só conteúdo), com a da cena atual acesa e marcada **Este plano**, e um aviso abaixo diz o que acontece na cena. **Pausar Preview**, abaixo do vídeo, congela o vídeo e todos os recortes no mesmo quadro (também no ajuste de enquadramento da Revisão).

O **Podcast** (Modo Estúdio → Podcast) é para podcasts e entrevistas com várias câmeras. Cada corte alterna sozinho, plano a plano, entre dois enquadramentos, escolhidos pelos rostos, sem marcar nada:

- Em cada troca de câmera (`scdet` do FFmpeg), o detector de rostos YuNet olha três quadros do plano, na CPU. A escolha entre close e tela dividida vale para o plano inteiro. Dentro dele, a caixa acompanha o rosto com movimento suavizado: gestos pequenos não a movem, e quando a pessoa sai do centro ela a alcança sem pular.
- **Close**, quando aparece um rosto grande: um corte vertical único centrado nele, com a legenda embaixo.
- **Tela dividida**, quando aparecem dois rostos ou mais (ou um pequeno, no plano aberto): os dois maiores viram as metades de cima e de baixo do corte, cada uma centrada na pessoa, com a legenda na emenda. **Inverter quem fica em cima** troca a ordem.
- No editor, a prévia mostra cada plano como o corte vai sair, com a mesma análise e as mesmas contas: os quadros do plano atual aparecem sobre o vídeo com nome e cor (**Esquerda** em ciano, **Direita** em amarelo, **Close** em lilás), e as montagens da tela dividida e do close ficam lado a lado, com a borda de cada parte na cor do seu quadro e a do plano atual marcada com **Este plano**. A análise do preview leva alguns segundos na primeira vez.
- No padrão, cada metade dá zoom no rosto (área de cerca de 6 vezes a largura do rosto, entre 30% e 50% da imagem, com espaço acima da cabeça). Se você ajustar as duas áreas 9:8 no editor (**Ajustar áreas da tela dividida**), o app mantém o tamanho e a altura delas e só as desliza até o rosto, sempre dentro da sua metade do vídeo.
- Planos sem rosto visível (pessoa de costas, só a mesa) e planos com menos de 1,5 s em que a análise fica em dúvida seguem o enquadramento anterior. Sem nenhum rosto no corte, ele sai inteiro em tela dividida.

A marca d'água fica sempre no topo. Se escolher Topo também para a legenda, confira sua posição em relação à logo. **Como Funciona**, no editor do Podcast, abre a seção do Podcast em **Como Usar**.

As legendas aparecem em grupos de até 5 palavras, quebrando em pausas e finais de frase. Nos estilos Palavra forte e Fala na cena, o app divide as frases de outro jeito, de preferência com a palavra forte no fim. A divisão é feita quando o corte é gerado: um corte antigo aceita esses estilos na Revisão, mas mantém as frases que já tinha. Escolha fonte, estilo, cor, tamanho e posição em [Personalização das legendas](#personalização-das-legendas). As posições descritas acima para o Podcast valem para **Automática** e **Divisão**; **Topo** e **Embaixo** substituem esse comportamento. Os tempos vêm da transcrição; mudar a aparência não corrige erros de reconhecimento ou sincronização.

## Modo Livre: como funciona

A montagem usa a mesma execução do Pipeline (`core/livre.py`), com outra preparação: `core/silencio.py` acha as pausas pelo som, e `core/takes.py` corta e emenda os takes num vídeo de 1080 x 1920, sempre em quadros inteiros, para a boca e a voz continuarem juntas. O fps é o do take mais rápido, até 60.

Depois da transcrição, `core/cenas_fala.py` e `core/cenas_frases.py` procuram na fala as frases que chamam uma cena, com regras escritas para português e inglês, sem modelo de linguagem. `core/cenas.py` desenha as cenas sobre a imagem e, quando o modelo pede, atrás da pessoa, com o mesmo recorte do Texto animado. As cenas ficam guardadas na base de revisão do vídeo: por isso dá para trocar uma sem montar tudo de novo.

O nome do canal é corrigido por `core/nomes.py`, em todos os modos, e só quando a frase fala do próprio canal.

## Revisão de cortes (teste)

![Editor da Revisão de Cortes com a barra de início e fim do corte e a legenda da fala atual](assets/readme/06_legendas_pt.webp)

Galeria e revisão usam a mesma ordenação: execuções mais recentes primeiro e número original do corte em ordem crescente dentro de cada execução. Edições não alteram essa ordem e exclusões não renumeram os demais. A revisão abre na lista de salvos; arquivos que existem apenas em Exportados ficam em um filtro separado. Os cards mostram a identificação da execução para distinguir números iguais de sessões diferentes.

A **Revisão de Cortes** corrige o que o app gerou e a **Edição de Cortes** dá o acabamento com os efeitos. As duas ficam na barra lateral, abrem os cortes com base disponível e também abrem direto pelos botões **Revisar** e **Editar** de cada card da galeria do Pipeline. **Revisar corte** abre o editor da Revisão, em duas abas:

- **① Texto e título:** a lista de legendas, com início e fim em segundos, **Início/Fim na posição atual** e **Ouvir trecho**; é possível corrigir texto, adicionar ou excluir legendas, e os tempos devem estar em ordem e sem sobreposição. Nos estilos Palavra forte e Fala na cena, cada legenda mostra a palavra grande: clique nela para escolher outra, ou em **Deixar o app escolher** para voltar. Na Fala na cena, cada legenda tem também o **Lugar** (Atrás ou Na frente) e o **Zoom**, já marcados com a escolha do app; a troca vale só para aquela frase. O que não dá para fazer fica apagado, e a legenda do momento mostra o motivo. O campo **Título no vídeo** traz a sugestão da IA (até 70 caracteres; vazio, o corte sai sem título). A prévia vertical monta o corte com o enquadramento e mostra o título e a legenda no estilo da Marca do Canal; arraste a legenda nela para mudar a altura só neste corte (**Voltar ao padrão da Marca** desfaz). A barra embaixo da prévia muda o início e o fim do corte: arraste as alças, digite os tempos ou use as setas de 0,1 s. Cortes novos guardam até 15 segundos antes e depois do intervalo escolhido; cortes antigos ficam limitados ao material já guardado. **Restaurar limites iniciais** volta à escolha original.
- **② Enquadramento:** o mesmo editor do Modo Estúdio sobre o original daquele corte: ligue ou desligue a webcam, escolha o layout, mova ou redimensione as áreas e mude a posição do conteúdo. A mudança vale só para aquele corte e fica salva na base de revisão dele depois de uma renderização válida; o padrão do Modo Estúdio não muda.

Na **Edição de Cortes**, **Editar corte** abre os efeitos sobre o intervalo que a Revisão deixou (o topo mostra o intervalo e quantos efeitos ficaram de fora dele). Pare o vídeo no ponto e escolha na biblioteca: **Velocidade** (0,5x a 4x, de uma vez), **Rampa de velocidade** (acelera e volta aos poucos), **Remover pedaço**, **Replay** e **Replay lento** (o lance se repete logo depois; a legenda some na repetição), **Congelar** (a imagem e o som param de 0,5 a 3 s), **Zoom de impacto** (no centro ou num canto), **Tremor**, as transições **Flash**, **Escurecer**, **Desfoque** e **Glitch**, e ainda **Raiva** (imagem avermelhada, tremor e rabiscos), **Seta** e **Círculo** (clique na tela vertical do corte para marcar o ponto), **Título temporário** (no estilo do título da Marca do Canal, só no trecho), **Texto animado** (um texto em movimento, que pode passar por trás da pessoa) e **To Be Continued** (a imagem congela e o corte termina na seta). O app não traz música: no To Be Continued, use um áudio seu. O app encontra a virada da música e a encaixa no congelamento, com ajuste fino se precisar; músicas de terceiros podem ser detectadas pelo Content ID das plataformas. Cada efeito vira um bloco na linha do tempo (faixas Áudio e tempo, Imagem, Clima, Imagens e texto e Transição, com a onda do áudio); arraste o bloco inteiro para movê-lo sem mudar a duração, arraste as bordas do bloco para mudar o começo e o fim (cada efeito tem pelo menos 0,3 s, e um efeito de tempo para na borda do vizinho), ou clique nele para as opções e para excluir. São até 40 efeitos por corte. Em cortes feitos com **Juntar os trechos**, linhas tracejadas marcam as emendas. A prévia é rápida, no original horizontal; o resultado exato sai ao aplicar.

**Texto animado:** escreva o texto, escolha um dos oito movimentos e ajuste a fonte, o tamanho e a cor. Em **Dá a volta**, **Anel**, **Espia**, **Paredão** e **Leque**, o texto passa por trás da pessoa; **Quique**, **Subindo** e **Montada** ficam na frente. Para passar por trás, o app recorta a pessoa com o MODNet e o PP-HumanSeg, modelos que já vêm no pacote e rodam no seu PC, só no trecho do efeito. O segundo olha a cabeça de perto e deixa a cadeira de fora. O painel mostra o andamento, e você pode continuar editando. Se ninguém aparecer no trecho, ou se o recorte falhar, o texto passa só na frente. Para mudar o lugar, clique na tela vertical do corte.

**Aplicar Correções** (Revisão) e **Aplicar Edição** (Edição), no topo do editor, mandam o corte inteiro: uma página não desfaz o que a outra fez. Cada um mostra o intervalo, os efeitos e a aparência da legenda para confirmar e refaz somente o intervalo escolhido, a composição vertical, os efeitos, o título, a marca e a legenda. Mantém a marca e o enquadramento salvos com o corte (ou o novo enquadramento escolhido) e aplica as **configurações atuais de legenda e título da Marca do Canal**, inclusive em cortes antigos. Após validação do vídeo, substitui o corte salvo. Cópias exportadas permanecem intactas: exporte novamente para atualizá-las. Em caso de erro, o vídeo anterior permanece disponível e a janela reabre com as suas alterações.

As bases ficam em `cache_revisao/<id único>/`: original horizontal (nos cortes novos, com a margem de 15 s), marca da execução e JSON com sessão, vídeo final, enquadramento e legendas. Novos pipelines usam apenas seus próprios temporários e não removem essas bases. Cortes gerados antes de existir a base de revisão aparecem como **Base indisponível** e não podem ser revisados.

A barra lateral reúne as páginas: em **Trabalho**, Pipeline & Cortes, Modo Livre, Fila de Vídeos, Revisão de Cortes, Edição de Cortes, Marca do Canal, Social • Publicar, Copyrights & Canais e Celular; em **Ajuda**, Primeiros Passos, Como Usar e Novidades; embaixo, **Relatar um problema**, **Apoiar o projeto**, **Limpar cache** e o espaço livre no disco. **Recolher** deixa só os ícones. **Como Usar** explica cada recurso com mais detalhes e dúvidas comuns, com uma imagem de exemplo no idioma da interface. As seções ficam numa barra lateral por categoria: **Começar** (A interface, Escolher a IA, Transcrição das Falas, Curadoria, Meus trechos, Marca do Canal, Templates, Fila de Vídeos, Celular, Modo Livre), **Modo Estúdio** (Webcam + Conteúdo, React, Podcast) e **Depois do Corte** (Avaliação dos Cortes, Revisão de Cortes, Edição de Cortes, Enviar para o CapCut, Publicar). O botão **Como Funciona**, nas páginas e no editor de cada layout, abre a seção daquele recurso. **Primeiros Passos** fica com a preparação (dependências, modelo da IA, checklist) e termina com um atalho para a Curadoria. **Limpar cache** mostra no botão quanto espaço pode ser liberado (a partir de 100 MB) e, antes de confirmar, o que sai e o que fica. Remove só o que nenhum corte usa: bases de revisão de cortes que não estão mais em Prontos nem em Exportados, previews antigos do estúdio e sobras de execuções interrompidas. Ficam as bases dos cortes da galeria e de Exportados, o preview do vídeo aberto, os finais e as exportações. A limpeza também remove JSONs de transcrições/relatórios sem uso há mais de 30 dias, logs de atividade antigos e cache dos sites da aba Social, preservando os logins e o errors.log. Pipeline, aplicação de revisão e limpeza são mutuamente exclusivos.

Ao aplicar uma revisão, frases não editadas mantêm o tempo real de cada palavra; nas editadas e nas bases antigas, o tempo é estimado pelo tamanho de cada palavra.

Por padrão, o Whisper **Small** transcreve as falas em todos os modos (no Meus trechos, só os trechos marcados), na GPU NVIDIA quando disponível e na CPU nos demais casos. O primeiro uso pode baixar o modelo.

## Galeria e desktop

Para selecionar vários cortes sem mirar em cada caixinha, **Ctrl + clique** em qualquer parte de um corte o marca ou desmarca, e **Shift + clique** marca todos os cortes entre o último clicado e este. O clique simples continua tocando o vídeo. **Abrir pasta**, ao lado de **Exportar Selecionados**, abre `Cortes_Exportados` no Explorador de Arquivos, para achar os cortes exportados na hora de enviá-los a outro lugar.

Na galeria, a exclusão libera os players antes de remover os arquivos. O resultado separa cortes excluídos, ausentes e bloqueados; as cópias em `Cortes_Exportados` são preservadas.

No desktop, **Baixar** abre o seletor nativo “Salvar como” e copia o corte para o destino escolhido. A exportação em lote continua usando `Cortes_Exportados` e informa essa pasta no modal de resultado. **Apoiar o projeto**, na barra lateral, abre os links de apoio (Pix, PayPal e Ko-fi) no navegador padrão.

**Texto para publicar**, em cada corte, pede à mesma IA da curadoria um título, uma descrição e hashtags a partir da fala do corte, no idioma da live e com os termos do jogo das configurações avançadas. Só roda no clique em **Sugerir com a IA**, com a geração parada. O texto é editável e fica salvo com o corte; **Sugerir de novo** troca e **Voltar ao texto anterior** desfaz.

No desktop, “Abrir site” da aba Social abre uma janela WebView2 separada do mesmo aplicativo; no navegador, abre outra aba. As sessões ficam no perfil local do WebView2 e essas janelas não recebem a ponte Python da interface principal. O pedido de arquivo dos sites é interceptado pelo protocolo de depuração do WebView2 (`Page.setInterceptFileChooserDialog`): o app abre o próprio seletor em `Cortes_Exportados` e entrega o arquivo com `DOM.setFileInputFiles`; se falhar, vale o seletor do Windows. O selo **Logado** confere só o nome do cookie de sessão de cada site, nunca o valor.

## Pastas e API

- `core/`: análise, transcrição, seleção, composição, marca e execução.
- `api/`: rotas, validação, marca e diagnóstico de dependências.
- `frontend/src/`: interface React.
- `desktop.py`: janela WebView2; `main.py`: servidor para navegador.
- `Cortes_Prontos/`, `Cortes_Exportados/`: vídeos; a exportação copia os MP4.
- `temp_clip_cache/`: previews e temporários; `transcricoes/`: cache completo.
- `relatorios_curadoria/`: decisões e tempos; `marca/`: PNG/configuração.
- `logs/`: diagnósticos do desktop. Cortes antigos não são apagados ao iniciar um processamento.
- `atualizacao/`: instalador baixado pelo atualizador, removido depois da atualização.

Os textos da interface ficam em `frontend/src/i18n/` (`pt.js`, `en.js`); as mensagens do backend exibidas na tela ficam em `core/textos.py` e seguem o idioma da interface.

Rotas principais: `POST /api/iniciar-pipeline`, `POST /api/stop-pipeline`, `GET /api/status`, `GET /api/clips`, `POST /api/gerar-preview`, `GET/POST /api/studio-config`, `POST /api/exportar-selecionados`, `POST /api/deletar-selecionados`, `GET /api/relatorios-curadoria/{nome}`, `GET/PUT/DELETE /api/marca`, `GET/PUT /api/marca/imagem`, `GET /api/ambiente`, `GET/PUT /api/social`, `GET/PUT /api/ia` (modelo local; as rotas da API Key, da conta do ChatGPT e do endereço próprio ficam em `api/ia.py`), `/api/transcricao` (quem transcreve e a chave do serviço), `/api/fila` (lista, ordem, iniciar, pausar e parar), `/api/livre` (takes, montagem e cenas do Modo Livre), `/api/celular` (ligar, QR Code e aparelhos), `GET/POST /api/painel` (os controles iguais no PC e no celular), `GET/PUT /api/interface`, `GET /api/atualizacao/verificar`, `GET /api/atualizacao/status`, `POST /api/atualizacao/{baixar,cancelar,instalar}`.

O servidor principal responde só em `127.0.0.1`. O acesso pelo celular é um segundo servidor (`core/servidor_celular.py`), no endereço da rede local, numa porta livre de 8770 a 8779, e existe só enquanto está ligado. Ele nega tudo o que não estiver na lista de `api/porta_celular.py`: uma rota nova não chega ao celular até entrar nela.

Parâmetros do pipeline: `entrada`, `max_cortes`, `ignorar_inicio_segundos`, `modo_curadoria` (`hibrido`, `contexto`, `picos` ou `manual`), `trechos` (no modo manual: início, fim e, ao juntar, a `fonte` de cada trecho), `juntar`, `termos_jogo`, `limite_amostras`, `idioma`, `foco`.

## Diagnóstico

O executável aceita `--self-test`: verifica imports, frontend, runtime WebView2, o acesso à Kick (curl_cffi), a presença e o carregamento dos modelos incluídos no pacote (YuNet, MODNet e PP-HumanSeg) e a verificação de assinatura do atualizador sem abrir janela nem baixar modelos; grava `self-test.json` na pasta de dados. Não valida a renderização da janela nem o pipeline completo.
