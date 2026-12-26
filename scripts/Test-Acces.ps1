<#
.SYNOPSIS
Vérifie les droits réels d'un compte sur les dossiers partagés.
.DESCRIPTION
À lancer dans la session du compte à tester, sur un poste du domaine. Pour chaque
dossier, le script essaie de le lire, puis d'y créer un petit fichier qu'il
supprime aussitôt. Le résultat est comparé à la grille « droits » de infra.json.
.PARAMETER Profil
Ligne de la grille à comparer : Direction, Production ou Ventes.
.EXAMPLE
.\Test-Acces.ps1 -Profil Production
#>
#requires -Version 5.1
param(
    [Parameter(Mandatory)][string]$Profil,
    [string]$Infra = (Join-Path $PSScriptRoot '../infra.json'),
    [string]$Sortie = (Join-Path $PSScriptRoot '../resultats')
)
. (Join-Path $PSScriptRoot 'Commun.ps1')
$plan = Read-Infra $Infra

$profils = @($plan.droits.PSObject.Properties | ForEach-Object { $_.Name })
if ($profils -notcontains $Profil) { throw "Profil inconnu : $Profil. Profils possibles : $($profils -join ', ')." }

foreach ($droit in $plan.droits.$Profil.PSObject.Properties) {
    $dossier = Join-Path $plan.partages $droit.Name
    Add-Mesure -Nom $droit.Name -Attendu $droit.Value -Mesure {
        try { [void](Get-ChildItem -LiteralPath $dossier -ErrorAction Stop | Select-Object -First 1) } catch { return 'aucun accès' }
        $essai = Join-Path $dossier "essai-$([guid]::NewGuid()).tmp"
        try { [void](New-Item -Path $essai -ItemType File -ErrorAction Stop) } catch { return 'lecture' }
        Remove-Item -LiteralPath $essai -Force
        'écriture'
    }
}

exit [int]((Save-Rapport "Accès du profil $Profil" "Test-Acces-$Profil" $Sortie) -gt 0)
