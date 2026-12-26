# Plan de test

Chaque étape indique la machine, la commande et le résultat attendu. Remplacez `acme.example` et les adresses par les vôtres. Les étapes 1, 4 et 5 sont automatisées par les scripts.

## 1. Annuaire, sur AD1

```powershell
.\scripts\Test-Annuaire.ps1
```

Attendu : aucun écart. À la main :

```powershell
repadmin /replsummary
dcdiag /q
Get-Service NTDS, DNS, Netlogon, Kdc
w32tm /query /status
```

Attendu : 0 échec de réplication, aucune sortie pour `dcdiag /q`, services `Running`, heure synchronisée.

## 2. Bastion vers AD1

```powershell
Test-NetConnection AD1.acme.example -Port 5985
Enter-PSSession AD1.acme.example
hostname; whoami
Exit-PSSession
```

Attendu : `TcpTestSucceeded : True`, puis `AD1` et le compte d'administration du domaine.

## 3. Tunnel entre les sites

Dans l'interface de PFS-SIEGE, depuis le bastion :

- Status > IPsec : le tunnel est `ESTABLISHED`
- Firewall > Rules > IPsec : les règles entre sites sont présentes

Si l'interface ne répond pas, ouvrir la console de la machine dans Proxmox, choisir le menu 8, puis lancer `ipsec statusall`.

Depuis AD1, vers l'annuaire de la filiale :

```powershell
Test-NetConnection 10.2.12.11 -Port 389
```

Attendu : `True`. La réponse vient d'AD2, à travers le tunnel.

## 4. Dossiers partagés, sur DFS-R1

```powershell
.\scripts\Test-Fichiers.ps1
```

Attendu : racine `Online` et retard de copie `normal` dans les deux sens.

## 5. Droits, sur CLIENT1 puis CLIENT2

Ouvrir la session d'un compte de chaque profil, puis :

```powershell
.\scripts\Test-Acces.ps1 -Profil Production
```

Attendu : aucun écart avec la [grille des droits](architecture.md#annuaire-et-droits).

## 6. Flux, depuis le bastion

```powershell
.\scripts\Test-Flux.ps1
```

Attendu : les ports d'administration sont ouverts sur les serveurs. Le bureau à distance et le partage de fichiers sont fermés sur les postes.

## 7. Journaux et sauvegarde

- sur AD1, `wecutil gr <abonnement>` : chaque machine envoie ses journaux, avec un signal récent
- sur VEEAM, console > Home > Jobs : la dernière sauvegarde est en `Success`

## En cas d'échec

Noter la commande et la sortie exacte. Couper ensuite le problème en deux : si le test réussit depuis le même site et échoue depuis l'autre, chercher du côté du tunnel ou des règles de filtrage.
