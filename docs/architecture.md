# Architecture

Les adresses sont des exemples. Les numéros de VLAN et les rôles sont ceux du projet.

## Réseaux

| Site | VLAN | Usage | Réseau |
|---|---|---|---|
| Siège | 10 | Administration | 10.1.10.0/24 |
| Siège | 20 | Serveurs | 10.1.20.0/24 |
| Siège | 30 | Sauvegarde | 10.1.30.0/24 |
| Siège | 100 | Postes de la direction | 10.1.100.0/24 |
| Siège | 110 | Postes de la production | 10.1.110.0/24 |
| Siège | 120 | Postes des ventes | 10.1.120.0/24 |
| Filiale | 11 | Administration | 10.2.11.0/24 |
| Filiale | 12 | Serveurs | 10.2.12.0/24 |
| Filiale | 200, 220 | Postes | 10.2.200.0/24, 10.2.220.0/24 |

Sur chaque site, le pare-feu est la passerelle de tous les VLAN. Deux réseaux ne se parlent donc que si une règle l'autorise.

## Machines

| Machine | Site | Rôle |
|---|---|---|
| PFS-SIEGE, PFS-FILIALE | un par site | pfSense : filtrage, routage, tunnel, relais DHCP |
| AD1, AD2 | un par site | contrôleur de domaine, DNS, DHCP ; Windows Server Core |
| DFS-R1, DFS-R2 | un par site | dossiers partagés |
| VEEAM | siège | sauvegarde |
| BASTION | siège | poste d'administration, Windows 11 |
| CLIENT1, CLIENT2 | un par site | postes de test |

Les contrôleurs de domaine ont une carte dans le VLAN d'administration et une dans celui des serveurs. Leur base et SYSVOL sont sur un second disque.

## Liaison entre les sites

IPsec IKEv2 avec AES-256-GCM, SHA-256 et le groupe Diffie-Hellman 19. Le tunnel est monté sur une interface virtuelle (VTI) : pour pfSense, c'est une interface comme une autre, avec des routes et des règles de filtrage. Avec un tunnel par politiques, il aurait fallu déclarer chaque couple de réseaux.

## Annuaire et droits

Les droits suivent la méthode AGDLP : le compte est dans un groupe global (le service), ce groupe est dans un groupe local (un droit sur un dossier), et seul le groupe local apparaît dans les permissions NTFS. Un changement de service se fait en changeant un groupe, sans toucher aux dossiers.

| Profil | Commun | Direction | Production | Ventes |
|---|---|---|---|---|
| Direction | écriture | écriture | écriture | écriture |
| Production | écriture | lecture | écriture | lecture |
| Ventes | écriture | lecture | lecture | écriture |

Cette grille a été vérifiée avec quatre comptes fictifs, depuis un poste du siège et un poste de la filiale. `Test-Acces.ps1` refait ce contrôle.

## Administration

Le bastion est le seul point d'entrée vers les serveurs. Il utilise PowerShell à distance (WinRM, port 5985) avec un compte d'administration séparé du compte de travail. Le mot de passe de l'administrateur local est différent sur chaque machine et renouvelé par LAPS.

## Difficultés rencontrées

- Windows Server s'était installé sur le petit disque de 10 Go. Il a fallu l'agrandir dans Proxmox, puis supprimer la partition de récupération qui bloquait l'extension de `C:`, avec `diskpart`.
- La frappe automatisée dans la console de Proxmox perdait les majuscules avec un clavier AZERTY. Les commandes ont été tapées à la main.
- Le bastion ne démarrait plus à cause du type de processeur choisi pour la machine virtuelle.

## Ce qui reste ouvert

- La seconde racine de l'espace de noms DFS : les ports RPC dynamiques étaient bloqués entre les sites. `Test-Fichiers.ps1` signale cet écart, puisque `infra.json` en attend deux.
- Les outils d'administration graphiques sur le bastion, qui demandent un accès Internet. L'administration passe par PowerShell.
- Les instantanés des machines virtuelles.
- Le lecteur réseau distribué par stratégie de groupe, configuré mais non vérifié.
