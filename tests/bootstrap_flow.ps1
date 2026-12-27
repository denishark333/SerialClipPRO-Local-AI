param([string]$DataDir, [ValidateSet('success','failed-runtime','restart','installer','models','repair','reinstall','outdated-ollama','cuda','node','node-falha','ollama')][string]$Scenario = 'success')
# Simula instaladores/rede; nunca instala programas nem abre janelas.
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'scripts\bootstrap.ps1') -LibraryOnly
$env:CLIPPRO_DATA_DIR = $DataDir
$script:SkipLaunch = $Scenario -eq 'installer'
$script:Calls = [Collections.Generic.List[string]]::new()
$script:NetReady = $false
$script:VCReady = $false
$script:WVReady = $false
function Unblock-Package($PackageRoot) { $script:Calls.Add('unblock') }
function Refresh-Path {}
function Start-Transcript { param($LiteralPath, [switch]$Append) }
function Stop-Transcript {}
function Test-NetFramework { return $script:NetReady }
function Test-VCRuntime { return $script:VCReady }
function Test-WebView { return $script:WVReady }
function Test-Command($Name) { return $true }
function Get-Download($Url, $Destination) { $script:Calls.Add('download:' + [IO.Path]::GetFileName($Destination)) }
function Assert-SignedInstaller($File, $Publisher) { $script:Calls.Add('signature') }
function Invoke-Installer($File, $Arguments, [switch]$Elevate) {
    $script:Calls.Add('install:' + [IO.Path]::GetFileName($File))
    $script:NetReady = $script:VCReady = $script:WVReady = $true
    if ($Scenario -eq 'restart') { $script:RestartRequired = $true }
}
function Install-FFmpeg($Cache, $DataDir) { $script:Calls.Add('ffmpeg') }
function ffmpeg { $global:LASTEXITCODE = 0 }
function ffprobe { $global:LASTEXITCODE = 0 }
function ollama { $global:LASTEXITCODE = 0 }
function Invoke-RestMethod { param($Uri, $TimeoutSec); return @{ models = @(@{name='llama3.1:latest'}) } }
function Start-Process {
    param($FilePath, $ArgumentList, $WindowStyle, [switch]$PassThru, [switch]$Wait)
    $script:Calls.Add("process:$ArgumentList")
    if ($PassThru) { return @{ ExitCode = $(if($Scenario -eq 'failed-runtime' -and $ArgumentList -eq '--self-test'){1}else{0}) } }
}
function Wait-AppSetup($AppPath, $Argument, $Label) {
    return Start-Process -FilePath $AppPath -ArgumentList $Argument -PassThru
}
$script:PullFalhas = 0
function Invoke-OllamaPull($Nome, $Inicio, $Fim) {
    if ($Scenario -eq 'outdated-ollama' -and $script:PullFalhas -eq 0) {
        $script:PullFalhas++
        throw 'Download de Gemma 4 12B: pull model manifest: 412: requires a newer version of Ollama'
    }
    $script:Calls.Add("pull:$Nome")
}
function Install-Ollama($Cache) { $script:Calls.Add('install-ollama') }
if ($Scenario -ne 'ollama') {
    function Wait-Ollama($DataDir) { return @{ models = @(@{name='llama3.1:latest'}) } }
    function Stop-Ollama { $script:Calls.Add('fecha-ollama') }
    function Get-Process { param($Name, $ErrorAction) }
}
if ($Scenario -ne 'node') {
    function Install-Node($Cache, $DataDir, $Inicio, $Fim) {
        $script:Calls.Add('node')
        if ($Scenario -eq 'node-falha') { throw 'Sem conexao com nodejs.org.' }
    }
}
if ($Scenario -ne 'cuda') { function Install-Cuda($Cache, $DataDir, $Inicio, $Fim) { $script:Calls.Add('cuda') } }

function Test-ConfigIa($Esperado) {
    $config = Join-Path $DataDir 'config_ia.json'
    $bytes = [IO.File]::ReadAllBytes($config)
    if ($bytes[0] -eq 0xEF) { throw 'config_ia.json gravado com BOM.' }
    $modelo = ([Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json).modelo
    if ($modelo -ne $Esperado) { throw "Modelo configurado: $modelo (esperado $Esperado)" }
}

if ($Scenario -eq 'cuda') {
    # Extracao real a partir de um pacote falso; so o download e simulado.
    New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
    $fonte = Join-Path $DataDir 'fonte'
    New-Item -ItemType Directory -Path (Join-Path $fonte 'nvidia\cublas\bin') -Force | Out-Null
    foreach ($dll in @('cublas64_12.dll', 'cublasLt64_12.dll', 'nvblas64_12.dll')) {
        Set-Content -LiteralPath (Join-Path $fonte "nvidia\cublas\bin\$dll") -Value $dll
    }
    $pacote = Join-Path $DataDir 'pacote.zip'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($fonte, $pacote)
    function Get-DownloadProgresso($Url, $Destination, $Inicio, $Fim, $Rotulo) { Copy-Item -LiteralPath $pacote -Destination $Destination }
    $script:CublasSha256 = (Get-FileHash -LiteralPath $pacote -Algorithm SHA256).Hash
    $cache = Join-Path $DataDir 'cache'; New-Item -ItemType Directory -Path $cache -Force | Out-Null
    Install-Cuda $cache $DataDir 22 34
    $cuda = Join-Path $DataDir 'tools\cuda'
    $extraidos = @(Get-ChildItem -LiteralPath $cuda | ForEach-Object Name | Sort-Object)
    if (($extraidos -join ',') -ne 'cublas64_12.dll,cublasLt64_12.dll') { throw "Extraidos: $($extraidos -join ',')" }
    if (Test-Path -LiteralPath (Join-Path $cache 'nvidia-cublas.whl')) { throw 'Pacote baixado nao foi removido.' }
    # Pacote adulterado: hash diferente interrompe a instalacao.
    Remove-Item -LiteralPath $cuda -Recurse -Force
    $script:CublasSha256 = '0' * 64
    try { Install-Cuda $cache $DataDir 22 34; throw 'Hash invalido foi aceito.' }
    catch { if ($_.Exception.Message -notlike '*SHA256*') { throw } }
    Write-Host "FLOW_OK:$Scenario"
    exit 0
}

if ($Scenario -eq 'node') {
    # Extracao real a partir de um pacote falso; so o download e simulado.
    $fonte = Join-Path $DataDir "fonte\node-$script:NodeVersao-win-x64"
    New-Item -ItemType Directory -Path (Join-Path $fonte 'node_modules') -Force | Out-Null
    foreach ($arquivo in @('node.exe', 'LICENSE', 'npm.cmd', 'node_modules\node.exe')) { Set-Content -LiteralPath (Join-Path $fonte $arquivo) -Value $arquivo }
    $pacote = Join-Path $DataDir 'pacote.zip'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory((Join-Path $DataDir 'fonte'), $pacote)
    $script:Baixados = 0
    function Get-DownloadProgresso($Url, $Destination, $Inicio, $Fim, $Rotulo) { $script:Baixados++; Copy-Item -LiteralPath $pacote -Destination $Destination }
    $script:NodeSha256 = (Get-FileHash -LiteralPath $pacote -Algorithm SHA256).Hash
    $cache = Join-Path $DataDir 'cache'; New-Item -ItemType Directory -Path $cache -Force | Out-Null
    Install-Node $cache $DataDir 10 13
    $node = Join-Path $DataDir 'tools\node'
    $extraidos = @(Get-ChildItem -LiteralPath $node | ForEach-Object Name | Sort-Object)
    if (($extraidos -join ',') -ne 'LICENSE,node.exe') { throw "Extraidos: $($extraidos -join ',')" }
    if ((Get-Content -LiteralPath (Join-Path $node 'node.exe')) -ne 'node.exe') { throw 'Extraiu o node.exe errado.' }
    if (Test-Path -LiteralPath (Join-Path $cache 'node.zip')) { throw 'Pacote baixado nao foi removido.' }
    # Na versao certa, nao baixa de novo; em outra versao, troca.
    function Get-NodeInstalado($Exe) { return $script:NodeVersao }
    Install-Node $cache $DataDir 10 13
    if ($script:Baixados -ne 1) { throw 'Baixou de novo a mesma versao.' }
    function Get-NodeInstalado($Exe) { return 'v22.0.0' }
    Install-Node $cache $DataDir 10 13
    if ($script:Baixados -ne 2) { throw 'Nao trocou a versao antiga.' }
    # Pacote adulterado: nada e extraido.
    Remove-Item -LiteralPath $node -Recurse -Force
    $script:NodeSha256 = '0' * 64
    try { Install-Node $cache $DataDir 10 13; throw 'Hash invalido foi aceito.' }
    catch { if ($_.Exception.Message -notlike '*SHA256*') { throw } }
    if (Test-Path -LiteralPath (Join-Path $node 'node.exe')) { throw 'Extraiu um pacote adulterado.' }
    Write-Host "FLOW_OK:$Scenario"
    exit 0
}

if ($Scenario -eq 'ollama') {
    # Abre com o icone na bandeja, fecha so o que abriu e desliga o motor escondido das versoes antigas. Nada aqui e real.
    New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
    $pasta = Join-Path $DataDir 'Ollama'; New-Item -ItemType Directory -Path $pasta -Force | Out-Null
    $motor = Join-Path $pasta 'ollama.exe'; $bandeja = Join-Path $pasta 'ollama app.exe'
    Set-Content -LiteralPath $motor -Value 'x'; Set-Content -LiteralPath $bandeja -Value 'x'
    $script:Abertos = @(); $script:Pedidos = [Collections.Generic.List[string]]::new(); $script:FechaPedindo = $true
    function Get-Command { param($Name, $ErrorAction) return @{ Source = $motor } }
    function Get-Process { param($Name, $ErrorAction) return $script:Abertos }
    function Start-Sleep { param($Seconds, $Milliseconds) }
    function Invoke-RestMethod { param($Uri, $TimeoutSec); if (-not $script:Abertos) { throw 'fechado' }; return @{ models = @() } }
    function Start-Process { param($FilePath, $ArgumentList, $WindowStyle, $RedirectStandardOutput, $RedirectStandardError)
        $script:Pedidos.Add("abre:$(Split-Path $FilePath -Leaf) $ArgumentList"); $script:Abertos = @([pscustomobject]@{ Id = 11 }) }
    function taskkill.exe { $script:Pedidos.Add("fecha:$args"); if ($script:FechaPedindo -or "$args" -like '*/F*') { $script:Abertos = @() } }
    function Stop-Process { param([Parameter(ValueFromPipeline)]$InputObject, [switch]$Force) process { $script:Pedidos.Add('motor-desligado'); $script:Abertos = @() } }
    function Confere($Esperado) {
        if (($script:Pedidos -join '|') -ne $Esperado) { throw "Pedidos: $($script:Pedidos -join '|') (esperado $Esperado)" }
        $script:Pedidos.Clear()
    }
    $script:OllamaJaAberto = $false
    Wait-Ollama $DataDir | Out-Null; Stop-Ollama
    Confere 'abre:ollama app.exe --hide --fast-startup|fecha:/IM ollama app.exe'
    Stop-Ollama; Confere ''
    # O pedido normal nao bastou: encerra o que restou.
    $script:FechaPedindo = $false; $script:Abertos = @([pscustomobject]@{ Id = 11 })
    Stop-Ollama; Confere 'fecha:/IM ollama app.exe|fecha:/PID 11 /T /F'
    # Ja estava aberto antes da preparacao: nao abre outro nem fecha.
    $script:Abertos = @([pscustomobject]@{ Id = 22 }); $script:OllamaJaAberto = $true
    Wait-Ollama $DataDir | Out-Null; Stop-Ollama; Confere ''
    # Motor escondido: so o que prende o log da preparacao antiga.
    Stop-MotorEscondido $DataDir; Confere ''
    $log = Join-Path $DataDir 'ollama-setup.log'; Set-Content -LiteralPath $log -Value 'x'
    Stop-MotorEscondido $DataDir; Confere ''
    $preso = [IO.File]::Open($log, 'Open', 'Write', 'ReadWrite')
    try { Stop-MotorEscondido $DataDir } finally { $preso.Dispose() }
    Confere 'motor-desligado'
    # Sem o programa da bandeja (Ollama avulso): so o motor.
    Remove-Item -LiteralPath $bandeja -Force
    Wait-Ollama $DataDir | Out-Null; Confere 'abre:ollama.exe serve'
    Write-Host "FLOW_OK:$Scenario"
    exit 0
}

if ($Scenario -in @('models', 'repair', 'reinstall', 'outdated-ollama')) {
    New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
    if ($Scenario -eq 'repair') { Save-ConfigIa $DataDir 'qwen3.5:9b' }
    # Como o app grava (core/ia.py): Gemini em uso, modelos por servico, endereco proprio e Ollama sem abrir junto.
    $configDoApp = '{"modelo": "qwen3.5:9b", "provedor": "gemini", "modelos": {"gemini": "gemini-x", "personalizado": "meu/modelo:1"}, "servico_chave": "gemini", "endereco": "http://127.0.0.1:1234/v1?a=1&b=2", "abrir_ollama": false}'
    if ($Scenario -eq 'reinstall') { [IO.File]::WriteAllText((Join-Path $DataDir 'config_ia.json'), $configDoApp) }
    $script:WVReady = $script:NetReady = $script:VCReady = $true
    switch ($Scenario) {
        'models' { $result = Install-ClipPro -Modelos 'llama3.1,gemma4:12b' -Gpu }
        'repair' { $result = Install-ClipPro }
        'reinstall' { $result = Install-ClipPro -Modelos 'llama3.1' }
        'outdated-ollama' { $result = Install-ClipPro -Modelos 'gemma4:12b' }
    }
    if ($result -ne 0) { throw "Retorno invalido: $result" }
    switch ($Scenario) {
        'models' {
            # Llama ja instalado: so o Gemma e baixado, e ele vira o modelo da curadoria.
            if (-not $script:Calls.Contains('cuda')) { throw 'Aceleracao NVIDIA nao foi preparada.' }
            if (-not $script:Calls.Contains('pull:gemma4:12b') -or $script:Calls.Contains('pull:llama3.1')) { throw "Downloads: $($script:Calls -join ',')" }
            Test-ConfigIa 'gemma4:12b'
        }
        'repair' {
            if ($script:Calls.Contains('cuda')) { throw 'Reparo sem escolha nao deveria baixar CUDA.' }
            if (-not $script:Calls.Contains('pull:qwen3.5:9b')) { throw 'Reparo nao verificou o modelo configurado.' }
            Test-ConfigIa 'qwen3.5:9b'
        }
        'reinstall' {
            # Instalar por cima troca o modelo local, que foi a escolha feita no instalador, e so ele.
            Test-ConfigIa 'llama3.1'
            $config = Join-Path $DataDir 'config_ia.json'
            $antes = $configDoApp | ConvertFrom-Json; $antes.modelo = 'llama3.1'
            $depois = [IO.File]::ReadAllText($config) | ConvertFrom-Json
            foreach ($campo in $antes.PSObject.Properties.Name) {
                $a = $antes.$campo | ConvertTo-Json -Compress; $d = $depois.$campo | ConvertTo-Json -Compress
                if ($a -ne $d) { throw "A reinstalacao mudou ${campo}: $d (era $a)" }
            }
            # Arquivo danificado: grava so o modelo, como numa instalacao nova.
            foreach ($dano in @('{"modelo": "qw', '[]', '', "`0`0`0")) {
                [IO.File]::WriteAllText($config, $dano)
                Save-ConfigIa $DataDir 'gemma4:12b'
                Test-ConfigIa 'gemma4:12b'
            }
        }
        'outdated-ollama' {
            if (-not $script:Calls.Contains('install-ollama') -or -not $script:Calls.Contains('pull:gemma4:12b')) { throw "Atualizacao do Ollama nao ocorreu: $($script:Calls -join ',')" }
            Test-ConfigIa 'gemma4:12b'
        }
    }
    Write-Host "FLOW_OK:$Scenario"
    exit 0
}
try {
    $result = Install-ClipPro
    if ($Scenario -eq 'failed-runtime') { throw 'Falha de runtime foi ignorada.' }
    if ($Scenario -eq 'restart') {
        if ($result -ne 3010 -or $script:Calls.Contains('process:')) { throw 'Reinicio tratado incorretamente.' }
    } else {
        if ($result -ne 0) { throw "Retorno invalido: $result" }
        # O Node que nao baixou (node-falha) nao interrompe: as etapas seguintes acontecem do mesmo jeito.
        $expected = @('unblock','ffmpeg','node','process:--self-test','process:--prepare-models','fecha-ollama')
        # Fechar depois de abrir o app derrubaria o Ollama que o app abriu.
        if ($Scenario -ne 'installer' -and $script:Calls.LastIndexOf('fecha-ollama') -gt $script:Calls.IndexOf('process:')) { throw 'Fechou o Ollama depois de abrir o app.' }
        if ($Scenario -ne 'installer') { $expected += 'process:' }
        elseif ($script:Calls.Contains('process:')) { throw 'Preparacao do instalador abriu app antes da conclusao.' }
        foreach ($step in $expected) {
            if (-not $script:Calls.Contains($step)) { throw "Etapa ausente: $step" }
        }
    }
} catch {
    if ($Scenario -ne 'failed-runtime' -or $_.Exception.Message -notlike 'Teste do aplicativo falhou*') { throw }
    if (-not $script:Calls.Contains('fecha-ollama')) { throw 'A falha deixou o Ollama aberto.' }
    if ($script:Calls.Contains('process:--prepare-models') -or $script:Calls.Contains('process:')) { throw 'Falha nao interrompeu o fluxo.' }
}
Write-Host "FLOW_OK:$Scenario"
