<#
.SYNOPSIS
Teste les flux de infra.json depuis cette machine, sans Python.
.DESCRIPTION
Fait le même travail que le bouton « Vérifier » du tableau de bord : utile sur un
bastion sans accès Internet. Chaque port est ouvert puis refermé, sans rien envoyer.
.EXAMPLE
.\Test-Flux.ps1
#>
#requires -Version 5.1
param(
    [string]$Infra = (Join-Path $PSScriptRoot '../infra.json'),
    [string]$Sortie = (Join-Path $PSScriptRoot '../resultats')
)
. (Join-Path $PSScriptRoot 'Commun.ps1')
$plan = Read-Infra $Infra

foreach ($flux in $plan.flux) {
    $machine = $plan.machines | Where-Object { $_.id -eq $flux.cible }
    Add-Mesure -Nom "$($machine.nom) $($flux.port) ($($flux.service))" -Attendu $flux.attendu -Mesure {
        if (Test-Port $machine.adresse $flux.port) { 'ouvert' } else { 'ferme' }
    }
}

exit [int]((Save-Rapport 'Flux' 'Test-Flux' $Sortie) -gt 0)
