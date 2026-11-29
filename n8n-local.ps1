param(
    [ValidateSet('importar', 'testar', 'publicar', 'iniciar')]
    [string]$Acao = 'iniciar',
    [string]$Binario
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:N8N_USER_FOLDER = Join-Path $PSScriptRoot '.n8n-local'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
$env:N8N_HOST = 'localhost'
$env:GENERIC_TIMEZONE = 'America/Sao_Paulo'
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
$env:N8N_VERSION_NOTIFICATIONS_ENABLED = 'false'
$env:NODES_EXCLUDE = '["n8n-nodes-base.localFileTrigger"]'

# Reusa a instalação particular do projeto quando um caminho local foi salvo.
if (-not $Binario) {
    $registro = Join-Path $env:N8N_USER_FOLDER 'binario.txt'
    if (Test-Path -LiteralPath $registro -PathType Leaf) {
        $candidato = (Get-Content -LiteralPath $registro -Raw).Trim()
        if ($candidato -and (Test-Path -LiteralPath $candidato -PathType Leaf)) {
            $Binario = $candidato
        }
    }
}

function Invoke-BussolaN8n([string[]]$Argumentos) {
    if ($Binario) {
        & $Binario @Argumentos
    } else {
        & npx.cmd --yes n8n@2.49.8 @Argumentos
    }
    if ($LASTEXITCODE -ne 0) {
        throw "n8n encerrou com código $LASTEXITCODE"
    }
}

switch ($Acao) {
    'importar' {
        Invoke-BussolaN8n @('import:workflow', '--input=workflows/02-ingestao-incremental.json')
        Invoke-BussolaN8n @('import:workflow', '--input=workflows/03-resumo-semanal-email.json')
    }
    'testar'   { Invoke-BussolaN8n @('execute', '--id=bussolaIncremental06') }
    'publicar' { Invoke-BussolaN8n @('publish:workflow', '--id=bussolaIncremental06') }
    'iniciar'  { Invoke-BussolaN8n @('start') }
}
