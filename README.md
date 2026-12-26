# Infrastructure ACME.inc

[![Tests](https://github.com/Stayx3811/infra-acme/actions/workflows/tests.yml/badge.svg)](https://github.com/Stayx3811/infra-acme/actions/workflows/tests.yml)

Le système d'information d'une entreprise fictive : un siège et une filiale sous Windows Server, reliés par un tunnel IPsec, le tout sur un seul hôte Proxmox. Projet de BUT Réseaux et Télécommunications (semestre 5), réalisé en binôme.

Ce dépôt contient la conception, le plan de test et les outils qui vérifient l'installation : quatre scripts PowerShell et un tableau de bord.

![Schéma : le siège et la filiale, leurs machines et les liaisons IPsec, AD et DFS-R](docs/schema.webp)

## Ce qui a été construit

- 10 machines virtuelles, 10 VLAN, et un pare-feu pfSense par site
- un tunnel IPsec IKEv2 (AES-256-GCM) : les réplications passent dedans
- un domaine Active Directory avec un contrôleur sur chaque site, sous Windows Server Core, donc sans bureau
- des dossiers partagés recopiés entre les sites (DFS), avec des droits par groupes (AGDLP)
- un bastion : la seule machine depuis laquelle on administre les serveurs, en PowerShell à distance
- le durcissement : stratégies de groupe, LAPS, signature SMB obligatoire, journaux centralisés
- une sauvegarde Veeam

Les choix, les réseaux et les difficultés rencontrées sont dans [docs/architecture.md](docs/architecture.md). Les vérifications machine par machine sont dans [docs/plan-de-test.md](docs/plan-de-test.md).

## Tableau de bord

![Tableau de bord pendant une coupure du VPN : la filiale ne répond plus](docs/tableau.webp)

Il ouvre une connexion vers chaque port décrit dans `infra.json` et compare le résultat au comportement prévu. Un port fermé qui répond est signalé au même titre qu'un service arrêté, ce qui vérifie aussi le cloisonnement.

Il faut [Python 3.11](https://www.python.org/downloads/) ou plus récent, sans autre dépendance.

```sh
git clone https://github.com/Stayx3811/infra-acme.git
cd infra-acme
```

| Système | Démonstration | Votre infrastructure |
|---|---|---|
| Linux | `./lancer.sh --demo` | `./lancer.sh` |
| macOS | `./lancer.sh --demo` | `./lancer.sh`, ou double-clic sur `lancer.command` |
| Windows | `lancer.bat --demo` | `lancer.bat`, ou double-clic dessus |

La page s'ouvre sur `http://127.0.0.1:8780/`. Ctrl+C dans le terminal arrête tout.

La démonstration n'a besoin d'aucun serveur : chaque service est remplacé par un petit port ouvert sur votre ordinateur. Trois boutons provoquent une panne (VPN coupé, serveur arrêté, port ouvert par erreur).

Pour une vraie infrastructure, mettez vos machines, vos adresses et vos ports dans `infra.json`, créé au premier lancement, puis cliquez sur « Vérifier ». Lancez l'outil depuis le poste d'administration, car le résultat dépend de l'endroit d'où l'on teste. `--une-fois` affiche les résultats dans le terminal et renvoie le code 1 s'il y a un écart.

N'interrogez que des machines que vous administrez.

## Scripts PowerShell

Ils tournent avec Windows PowerShell 5.1 ou PowerShell 7 et lisent le même `infra.json`. Copiez le dossier sur la machine concernée :

| Script | Où le lancer | Ce qu'il vérifie |
|---|---|---|
| `Test-Annuaire.ps1` | un contrôleur de domaine | services, réplication, `dcdiag`, heure, DHCP, stratégies de groupe, signature SMB |
| `Test-Fichiers.ps1` | un serveur DFS | racine de l'espace de noms, retard de copie dans les deux sens |
| `Test-Acces.ps1 -Profil Ventes` | un poste, dans la session du compte à tester | droits réels sur chaque dossier, comparés à la grille prévue |
| `Test-Flux.ps1` | le bastion | les mêmes flux que le tableau de bord, sans Python |

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\Test-Annuaire.ps1
```

Ils ne changent aucun réglage. `Test-Acces.ps1` crée dans chaque dossier un petit fichier qu'il supprime aussitôt. Chaque script écrit un rapport dans `resultats/` ; copiez ces fichiers à côté du tableau de bord, et il les affiche.

## Télécharger sans Git

Le `.zip` de la [dernière version](https://github.com/Stayx3811/infra-acme/releases/latest) contient tout le projet. Il a été analysé par VirusTotal, sans aucune détection : [voir le rapport](https://www.virustotal.com/gui/file/17673ed368d7063be239360ab73a4577d5b93cf5508f56a41e92aaf338e97a8a).

Le système peut quand même demander une confirmation, car les lanceurs ne sont pas signés :

- Windows : « Informations complémentaires », puis « Exécuter quand même »
- macOS : ouvrir le Terminal dans le dossier et taper `./lancer.sh`

## Ce qui est testé, et ce qui ne l'est pas

À chaque modification, GitHub lance le tableau de bord et les scripts sous Linux, macOS et Windows. Les commandes Active Directory et DFS y sont remplacées par des imitations, les droits sont essayés sur de vrais dossiers.

Les scripts reprennent les commandes utilisées pendant le projet, mais n'ont pas été relancés sous cette forme sur l'infrastructure d'origine. Les adresses et le nom de domaine de ce dépôt sont des exemples ; aucun mot de passe ni fichier de configuration n'est publié.

## Licence

[MIT](LICENSE). Polices Space Grotesk, Inter et JetBrains Mono (OFL), icônes [Lucide](https://lucide.dev) (ISC) : licences dans `web/licences/`.
