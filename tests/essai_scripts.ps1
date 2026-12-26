# Lance les scripts PowerShell avec de fausses commandes Active Directory et DFS,
# et de vrais dossiers temporaires. Utilisé par GitHub Actions, avec PowerShell 5.1 et 7.
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$racine = Split-Path $PSScriptRoot
$travail = Join-Path ([System.IO.Path]::GetTempPath()) "acme-$([guid]::NewGuid())"
$sortie = Join-Path $travail 'resultats'
$partages = Join-Path $travail 'Partages'
[void](New-Item -ItemType Directory -Path $sortie, $partages)

function Confirm-Vrai([bool]$Condition, [string]$Texte) {
    if (-not $Condition) { throw "ÉCHEC : $Texte" }
    Write-Host "  ok  $Texte" -ForegroundColor DarkGray
}

# 1. Les scripts sont lisibles par cette version de PowerShell.
foreach ($f in Get-ChildItem (Join-Path $racine 'scripts') -Filter *.ps1) {
    $erreurs = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$null, [ref]$erreurs)
    Confirm-Vrai (@($erreurs).Count -eq 0) "$($f.Name) : syntaxe"
}

# 2. Fausses commandes. $AcmePanne provoque les écarts.
$global:AcmePanne = $false
function Get-Service($Name) { [pscustomobject]@{ Name = $Name; Status = $(if ($global:AcmePanne -and $Name -eq 'DFSR') { 'Stopped' } else { 'Running' }) } }
function Get-ADDomainController($Filter) { [pscustomobject]@{ Name = 'AD1'; Site = 'Siege' }; [pscustomobject]@{ Name = 'AD2'; Site = 'Filiale' } }
function Get-ADReplicationPartnerMetadata($Target, $Scope) { [pscustomobject]@{ LastReplicationResult = 0 }; [pscustomobject]@{ LastReplicationResult = $(if ($global:AcmePanne) { 1722 } else { 0 }) } }
function dcdiag { if ($global:AcmePanne) { '   ......................... AD1 failed test Replications' } }
function w32tm { $global:LASTEXITCODE = 0; 'ok' }
function Get-DhcpServerv4Scope { 1..5 | ForEach-Object { [pscustomobject]@{ ScopeId = "10.1.$_.0" } } }
function Get-GPO($Name) { if ($global:AcmePanne) { throw "GPO introuvable" }; [pscustomobject]@{ DisplayName = $Name } }
function Get-SmbServerConfiguration { [pscustomobject]@{ RequireSecuritySignature = $true } }
function Get-DfsnRoot($Path) { [pscustomobject]@{ State = 'Online' } }
function Get-DfsnRootTarget($Path) { $n = if ($global:AcmePanne) { 1 } else { 2 }; 1..$n | ForEach-Object { [pscustomobject]@{ TargetPath = "\\DFS-R$_\Partages" } } }
function Get-DfsrBacklog($GroupName, $FolderName, $SourceComputerName, $DestinationComputerName) { if ($global:AcmePanne) { 1..14 } }

# 3. Un plan de test : 127.0.0.1, un port ouvert, un port fermé.
$ecoute = New-Object System.Net.Sockets.TcpListener ([System.Net.IPAddress]::Loopback, 0)
$ecoute.Start()
$ouvert = $ecoute.LocalEndpoint.Port
$libre = New-Object System.Net.Sockets.TcpListener ([System.Net.IPAddress]::Loopback, 0)
$libre.Start(); $ferme = $libre.LocalEndpoint.Port; $libre.Stop()

$plan = Get-Content (Join-Path $racine 'infra.example.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$plan.partages = $partages
$plan.fichiers.serveurs = @('A', 'B')   # aucune machine de ce nom : pas de test SMB réel ici
$plan.machines = @([pscustomobject]@{ id = 'x'; nom = 'X'; site = 'siege'; adresse = '127.0.0.1' })
$plan.flux = @([pscustomobject]@{ cible = 'x'; port = $ouvert; service = 'Service'; attendu = 'ouvert' }, [pscustomobject]@{ cible = 'x'; port = $ferme; service = 'Service'; attendu = 'ferme' })
$infra = Join-Path $travail 'infra.json'
[System.IO.File]::WriteAllText($infra, (ConvertTo-Json -InputObject $plan -Depth 6))

function Invoke-Script([string]$Nom, [hashtable]$Options = @{}) {
    & (Join-Path $racine "scripts/$Nom.ps1") -Infra $infra -Sortie $sortie @Options | Out-Null
    $script:code = $LASTEXITCODE
    $fichier = Get-ChildItem $sortie -Filter "$Nom*.json" | Sort-Object LastWriteTime | Select-Object -Last 1
    Get-Content $fichier.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
}

try {
    $r = Invoke-Script 'Test-Annuaire'
    Confirm-Vrai ($script:code -eq 0 -and @($r.resultats).Count -eq 14) 'annuaire sain : 14 mesures, code 0'
    $r = Invoke-Script 'Test-Fichiers'
    Confirm-Vrai ($script:code -eq 0 -and @($r.resultats).Count -eq 6) 'partages sains : 6 mesures, code 0'
    $r = Invoke-Script 'Test-Flux'
    Confirm-Vrai ($script:code -eq 0 -and @($r.resultats).Count -eq 2) 'flux : port ouvert et port fermé reconnus'

    $global:AcmePanne = $true
    $r = Invoke-Script 'Test-Annuaire'
    $ko = @($r.resultats | Where-Object { -not $_.ok } | ForEach-Object { $_.nom })
    Confirm-Vrai ($script:code -eq 1 -and $ko.Count -eq 5) "annuaire en panne : 5 écarts ($($ko -join ', '))"
    $r = Invoke-Script 'Test-Fichiers'
    Confirm-Vrai ($script:code -eq 1 -and @($r.resultats | Where-Object { -not $_.ok }).Count -eq 4) 'partages en panne : 4 écarts'
    Confirm-Vrai (@($r.resultats | Where-Object { $_.obtenu -eq '14 fichier(s) en attente' }).Count -eq 2) 'retard de copie chiffré'

    # 4. Droits réels, sur de vrais dossiers : Production écrit dans Commun et Production.
    foreach ($d in 'Commun', 'Direction', 'Production', 'Ventes') { [void](New-Item -ItemType Directory -Path (Join-Path $partages $d)) }
    $proteges = 'Direction', 'Ventes' | ForEach-Object { Join-Path $partages $_ }
    $windows = $env:OS -eq 'Windows_NT'
    foreach ($d in $proteges) { if ($windows) { [void](icacls $d /deny "$([Environment]::UserName):(WD,AD)") } else { chmod 555 $d } }
    $r = Invoke-Script 'Test-Acces' @{ Profil = 'Production' }
    Confirm-Vrai ($script:code -eq 0) "profil Production : $(($r.resultats | ForEach-Object { "$($_.nom) $($_.obtenu)" }) -join ', ')"
    $r = Invoke-Script 'Test-Acces' @{ Profil = 'Direction' }
    Confirm-Vrai ($script:code -eq 1 -and @($r.resultats | Where-Object { -not $_.ok }).Count -eq 2) 'profil Direction : les deux refus sont signalés'
    Confirm-Vrai (@(Get-ChildItem $partages -Recurse -File).Count -eq 0) "aucun fichier d'essai laissé"
    $refus = $false
    try { [void](Invoke-Script 'Test-Acces' @{ Profil = 'Inconnu' }) } catch { $refus = $_.Exception.Message -like 'Profil inconnu*' }
    Confirm-Vrai $refus 'profil inconnu refusé'
    foreach ($d in $proteges) { if ($windows) { [void](icacls $d /reset) } else { chmod 755 $d } }

    # Rapports gardés pour le test Python, qui vérifie que le tableau de bord les lit.
    if ($env:ACME_RAPPORTS) { [void][System.IO.Directory]::CreateDirectory($env:ACME_RAPPORTS); Copy-Item (Join-Path $sortie '*.json') $env:ACME_RAPPORTS }
}
finally {
    $ecoute.Stop()
    Remove-Item $travail -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "Scripts PowerShell OK ($($PSVersionTable.PSVersion))"
exit 0
