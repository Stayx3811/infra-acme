<#
.SYNOPSIS
Vérifie les dossiers partagés et leur copie entre les deux sites, à lancer sur un serveur DFS.
.DESCRIPTION
Ne modifie rien. Contrôle les services, la racine de l'espace de noms, le nombre
de serveurs qui la publient, et les fichiers en attente de copie dans les deux sens.
.EXAMPLE
.\Test-Fichiers.ps1
#>
#requires -Version 5.1
param(
    [string]$Infra = (Join-Path $PSScriptRoot '../infra.json'),
    [string]$Sortie = (Join-Path $PSScriptRoot '../resultats')
)
. (Join-Path $PSScriptRoot 'Commun.ps1')
$plan = Read-Infra $Infra
$dfs = $plan.fichiers

foreach ($service in 'LanmanServer', 'DFSR') {
    Add-Mesure -Nom "Service $service" -Attendu 'Running' -Mesure { (Get-Service -Name $service).Status }
}
Add-Mesure -Nom "Racine de l'espace de noms" -Attendu 'Online' -Mesure { (Get-DfsnRoot -Path $plan.partages).State }
Add-Mesure -Nom 'Serveurs de la racine' -Attendu $dfs.racines -Mesure { @(Get-DfsnRootTarget -Path $plan.partages).Count }

$source, $copie = $dfs.serveurs
foreach ($sens in @(@($source, $copie), @($copie, $source))) {
    Add-Mesure -Nom "Retard de copie $($sens[0]) vers $($sens[1])" -Attendu 'normal' -Mesure {
        $attente = @(Get-DfsrBacklog -GroupName $dfs.groupe -FolderName $dfs.dossier -SourceComputerName $sens[0] -DestinationComputerName $sens[1]).Count
        # La commande liste 100 fichiers au plus.
        if ($attente -le $dfs.retard_max) { 'normal' } elseif ($attente -ge 100) { '100 fichiers ou plus' } else { "$attente fichier(s) en attente" }
    }
}
foreach ($machine in @($plan.machines | Where-Object { $dfs.serveurs -contains $_.nom })) {
    Add-Mesure -Nom "Partages SMB de $($machine.nom)" -Attendu 'ouvert' -Mesure { if (Test-Port $machine.adresse 445) { 'ouvert' } else { 'fermé' } }
}

exit [int]((Save-Rapport 'Dossiers partagés' 'Test-Fichiers' $Sortie) -gt 0)
