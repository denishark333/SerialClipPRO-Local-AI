# Security Policy

**English** | [Português](#política-de-segurança)

## Supported versions

Only the **latest release** of Serial ClipPRO receives security fixes. Please update before reporting.

## Reporting a vulnerability

**Please do not report security problems in public Issues, Pull Requests or discussions.**

Report them privately in one of these ways:

1. **Preferred:** on GitHub, open the **Security** tab of this repository and click **Report a vulnerability**.
2. By email: contato.serialhealer@gmail.com, with the subject `[Security] Serial ClipPRO`.

Please include:

- The affected version.
- A description of the problem and its possible impact.
- Steps to reproduce it, or a proof of concept.

You will receive an answer as soon as possible. The fix is prepared and released first, and the problem is made public only after users have had the chance to update. If you wish, you will be credited in the release notes.

Areas of special interest include the in-app updater (download, signature check and installation), the installer, and the local API, which should only be reachable from the user's own machine. The exception is the optional **Phone** access, off by default: a separate port on the local network that should only answer phones connected by QR Code, and only what they are allowed to do.

---

# Política de Segurança

[English](#security-policy) | **Português**

## Versões com suporte

Só a **versão mais recente** do Serial ClipPRO recebe correções de segurança. Atualize antes de relatar.

## Relatando uma vulnerabilidade

**Não relate problemas de segurança em Issues, Pull Requests ou discussões públicas.**

Relate em privado, de uma destas formas:

1. **Preferencial:** no GitHub, abra a aba **Security** deste repositório e clique em **Report a vulnerability**.
2. Por e-mail: contato.serialhealer@gmail.com, com o assunto `[Security] Serial ClipPRO`.

Inclua:

- A versão afetada.
- Uma descrição do problema e do impacto possível.
- Os passos para reproduzir, ou uma prova de conceito.

Você receberá uma resposta o quanto antes. A correção é preparada e publicada primeiro, e o problema só se torna público depois que os usuários tiveram a chance de atualizar. Se quiser, você recebe o crédito nas notas da versão.

Áreas de interesse especial: o atualizador do app (download, verificação da assinatura e instalação), o instalador e a API local, que só deve ser acessível pela própria máquina do usuário. A exceção é o acesso opcional pelo **Celular**, desligado por padrão: uma porta separada, na rede local, que só deve responder aos aparelhos conectados pelo QR Code, e só ao que eles podem fazer.
