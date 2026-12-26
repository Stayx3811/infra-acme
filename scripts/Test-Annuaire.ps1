<#
.SYNOPSIS
Vérifie l'annuaire Active Directory, à lancer sur un contrôleur de domaine.
.DESCRIPTION
Ne modifie rien. Contrôle les services, les deux contrôleurs de domaine, la
réplication, dcdiag, l'heure, les étendues DHCP, les stratégies de groupe et la
signature SMB. Les valeurs attendues viennent de infra.json.
.EXAMPLE
.\Test-Annuaire.ps1
#>
#requires -Version 5.1
param(
    [string]$Infra = (Join-Path $PSScriptRoot '../infra.json'),
    [string]$Sortie = (Join-Path $PSScriptRoot '../resultats')
)
. (Join-Path $PSScriptRoot 'Commun.ps1')
$plan = Read-Infra $Infra

foreach ($service in 'NTDS', 'DNS', 'Netlogon', 'Kdc', 'DFSR') {
    Add-Mesure -Nom "Service $service" -Attendu 'Running' -Mesure { (Get-Service -Name $service).Status }
}
Add-Mesure -Nom 'Contrôleurs de domaine' -Attendu $plan.annuaire.controleurs -Mesure { @(Get-ADDomainController -Filter *).Count }
Add-Mesure -Nom 'Sites avec un contrôleur' -Attendu (@($plan.sites).Count) -Mesure {
    @(Get-ADDomainController -Filter * | Select-Object -ExpandProperty Site -Unique).Count
}
Add-Mesure -Nom 'Échecs de réplication' -Attendu '0' -Mesure {
    @(Get-ADReplicationPartnerMetadata -Target $plan.domaine -Scope Domain | Where-Object { $_.LastReplicationResult -ne 0 }).Count
}
Add-Mesure -Nom 'dcdiag' -Attendu 'aucune erreur' -Mesure {
    $texte = (& dcdiag /q | Out-String).Trim()   # /q n'affiche que les erreurs
    if ($texte) { ($texte -split '\r?\n')[0].Trim() } else { 'aucune erreur' }
}
Add-Mesure -Nom 'Service de temps' -Attendu 'répond' -Mesure {
    [void](& w32tm /query /status)
    if ($LASTEXITCODE -eq 0) { 'répond' } else { "code $LASTEXITCODE" }
}
Add-Mesure -Nom 'Étendues DHCP' -Attendu $plan.annuaire.etendues_dhcp -Mesure { @(Get-DhcpServerv4Scope).Count }
foreach ($strategie in $plan.annuaire.strategies) {
    Add-Mesure -Nom "Stratégie « $strategie »" -Attendu 'présente' -Mesure { [void](Get-GPO -Name $strategie); 'présente' }
}
Add-Mesure -Nom 'Signature SMB obligatoire' -Attendu 'True' -Mesure { (Get-SmbServerConfiguration).RequireSecuritySignature }

exit [int]((Save-Rapport 'Annuaire' 'Test-Annuaire' $Sortie) -gt 0)
