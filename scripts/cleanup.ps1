# Nettoyage du lab : libère l'espace disque pris par les modèles, la base et l'environnement Python.
# Ne touche jamais au code, aux résultats (results/) ni à l'historique git.
# Usage : powershell -ExecutionPolicy Bypass -File scripts\cleanup.ps1 [-Force]

param(
    [switch]$Force  # sans -Force, demande confirmation
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$models = @("qwen3.5:9b", "qwen3.5:4b", "nomic-embed-text")
$dirs = @("chroma_db", ".venv", "logs") | ForEach-Object { Join-Path $root $_ }

Write-Host "Avant de continuer : les résultats sont-ils commités ? (git status results/)" -ForegroundColor Yellow
git -C $root status --short results/
Write-Host ""
Write-Host "Sera supprimé :"
$models | ForEach-Object { Write-Host "  modèle Ollama $_" }
$dirs | ForEach-Object { Write-Host "  dossier $_" }
Write-Host "  cache pip"

if (-not $Force) {
    $answer = Read-Host "Confirmer ? (o/N)"
    if ($answer -ne "o") { Write-Host "Annulé."; exit 0 }
}

$installed = (ollama list) -join "`n"
foreach ($m in $models) {
    if ($installed -match [regex]::Escape($m)) {
        ollama rm $m
    } else {
        Write-Host "modèle absent, ignoré : $m"
    }
}

foreach ($d in $dirs) {
    if (Test-Path $d) {
        Remove-Item -Recurse -Force $d
        Write-Host "supprimé : $d"
    }
}

# pip du système : le .venv vient d'être supprimé.
py -m pip cache purge

Write-Host "Nettoyage terminé. Code, results/ et historique git intacts." -ForegroundColor Green
