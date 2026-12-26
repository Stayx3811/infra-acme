# Design du tableau de bord

Page web locale, sans librairie ni étape de compilation : HTML, CSS et JavaScript servis par Python.

## Couleurs

| Rôle | Valeur |
|---|---|
| Fond | `#0E1116` |
| Bloc | `#151A21` |
| Bloc secondaire | `#1C222B` |
| Filet | `#2A313C` |
| Contour des champs | `#64718A` |
| Texte | `#ECEAE3` |
| Texte secondaire | `#A9B0BB` |
| Texte discret | `#87909D` |
| Accent (action principale, sélection, courbe) | `#E6F24A` |
| Bon / alerte / grave | `#6FD19A` / `#F2B84B` / `#FF8273` |

- le citron reste rare : un bouton principal par écran, les notes au-dessus du seuil, la courbe
- un état s'affiche toujours avec une icône et un mot, jamais par la couleur seule
- les textes gardent un contraste d'au moins 4,5:1 sur tous les fonds

## Polices et icônes

- titres et chiffres : Space Grotesk ; texte : Inter ; code et journaux : JetBrains Mono
- fichiers dans `web/polices/`, licences dans `web/licences/`, aucun appel à un service extérieur
- icônes Lucide dans `web/icones.js`, aucun emoji

## Mise en page

- surfaces plates, filet de 1 px, rayon de 6 px, ni ombre ni flou
- chiffres clés en bandeau, listes en lignes séparées par un filet
- sous 620 px, une seule colonne et des boutons d'au moins 38 px de haut
- `prefers-reduced-motion` coupe les animations

## Contraintes techniques

- la politique de contenu interdit `style=""` et tout script en ligne : une largeur calculée passe par `data-largeur` et la fonction `largeurs()`
- toute donnée affichée passe par `h()`, tout lien par `lien()`
