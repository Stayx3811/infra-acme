# Fonctions partagées par les scripts Test-*.ps1. Se charge avec : . .\Commun.ps1
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$Mesures = New-Object System.Collections.ArrayList

function Read-Infra([string]$Chemin) {
    if (-not (Test-Path -LiteralPath $Chemin)) {
        throw "Fichier absent : $Chemin. Copiez infra.example.json en infra.json, puis mettez-y vos adresses."
    }
    Get-Content -LiteralPath $Chemin -Raw -Encoding UTF8 | ConvertFrom-Json
}

# Lance une mesure, la compare au résultat attendu et l'affiche. Une erreur compte
# comme un écart et n'arrête pas les mesures suivantes.
function Add-Mesure {
    param(
        [Parameter(Mandatory)][string]$Nom,
        [Parameter(Mandatory)][string]$Attendu,
        [Parameter(Mandatory)][scriptblock]$Mesure
    )
    try { $obtenu = [string](& $Mesure) } catch { $obtenu = "Erreur : $($_.Exception.Message)" }
    $ok = $obtenu -eq $Attendu
    [void]$Mesures.Add([pscustomobject]@{ nom = $Nom; attendu = $Attendu; obtenu = $obtenu; ok = $ok })
    if ($ok) { Write-Host 'OK     ' -ForegroundColor Green -NoNewline } else { Write-Host 'ÉCART  ' -ForegroundColor Red -NoNewline }
    Write-Host "$Nom : attendu $Attendu, obtenu $obtenu"
}

# Port TCP ouvert ? Plus rapide que Test-NetConnection, et sans ping.
function Test-Port([string]$Adresse, [int]$Port, [int]$Delai = 2000) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { return ($client.ConnectAsync($Adresse, $Port).Wait($Delai) -and $client.Connected) }
    catch { return $false }
    finally { $client.Close() }
}

# Écrit resultats\<nom>-<machine>.json, que le tableau de bord sait lire, et
# renvoie le nombre d'écarts.
function Save-Rapport([string]$Titre, [string]$Nom, [string]$Dossier) {
    $dossierComplet = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dossier)
    [void][System.IO.Directory]::CreateDirectory($dossierComplet)
    $machine = [Environment]::MachineName
    $date = [Math]::Round(((Get-Date).ToUniversalTime() - [datetime]'1970-01-01').TotalSeconds)
    $rapport = [ordered]@{ titre = $Titre; machine = $machine; date = $date; resultats = @($Mesures) }
    $fichier = Join-Path $dossierComplet "$Nom-$machine.json"
    [System.IO.File]::WriteAllText($fichier, (ConvertTo-Json -InputObject $rapport -Depth 4))
    $ecarts = @($Mesures | Where-Object { -not $_.ok }).Count
    Write-Host "`n$($Mesures.Count - $ecarts) vérifications conformes sur $($Mesures.Count). Rapport : $fichier"
    return $ecarts
}
