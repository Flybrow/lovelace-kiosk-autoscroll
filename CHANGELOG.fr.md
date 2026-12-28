# Journal des modifications

🇬🇧 **[English version](CHANGELOG.md)**

## 2.5.6 — 28 décembre 2026

### Rotation (`rotateViews`)

- **Une vue lente à charger n'est plus quittée avant de s'afficher.** Sur un réseau
  ou une tablette lents, une vue encore vide après quelques secondes (8 avec la
  `pause` par défaut) passait pour une vue qui tient à l'écran, et la rotation
  continuait. Elle attend désormais les cartes et les images de la vue, 20 secondes
  au maximum, avant de faire courir sa `pause` et son temps d'affichage. Une vue
  volontairement vide n'est pas attendue.

### Développement

- Le dépôt contient désormais des tests, qui font tourner le plugin dans la vraie
  interface de Home Assistant : voir [tests/README.md](tests/README.md).

## 2.5.5 — 28 décembre 2026

### Rotation (`rotateViews`)

- **Plus de vues sautées.** Home Assistant change de vue juste après l'adresse : le
  plugin voyait encore la vue précédente, déjà en bas, et repartait aussitôt. Sur
  cinq vues, la deuxième et la quatrième ne s'affichaient jamais au premier tour.
  Il attend désormais la nouvelle vue, et `pause` s'applique en bas de chaque vue,
  puis en haut de la suivante.
- **La rotation ne se bloque plus sur une vue qui tient à l'écran.** Cette vue reste
  affichée deux fois la `pause`, 5 secondes au minimum (ou `duration` en mode
  `duration`), puis la rotation continue.
- **La rotation ne revient plus sans cesse à la première vue** quand le chemin d'une
  vue contient un caractère accentué.
- **`entity` est désormais suivie sur les vues sans carte** : éteindre l'entité
  pendant que l'une d'elles était affichée n'arrêtait rien.
- **Une grande carte n'est plus prise pour la page** : sur une vue sans carte, une
  carte à défilement interne pouvait se mettre à défiler à la place de la vue.

### Corrections

- **La page Paramètres ne défile plus toute seule** quand on quitte un tableau de
  bord en rotation. Home Assistant laisse l'ancien tableau de bord à l'écran le
  temps de charger la page suivante, et la carte prenait cette page pour la sienne.
- **Le `mode: duration` ne saute plus après une interaction.** La page rattrapait en
  une seule image le temps passé en pause ; elle reprend désormais à la même allure.
- **Plus de trou dans les vues « sections ».** La carte occupait encore une cellule
  de la grille et décalait les autres ; toute la cellule est maintenant masquée.
- **Réglages qui bloquaient tout sans message.** `users: []`, que l'éditeur laissait
  après le retrait de la dernière personne, signifie de nouveau « tout le monde ».
  Un nombre entre guillemets (`pause: "4000"`) est lu comme un nombre. Une option
  laissée vide (`speed:`) garde sa valeur par défaut.
- **Fermer une fenêtre de détail de Home Assistant** n'écourte plus la pause et
  n'inverse plus le sens.
- **Le défilement ne reprend plus sous un doigt** maintenu sur l'écran plus longtemps
  que `pauseOnInteraction`.
- **Éditeur** : les options non réglées affichent désormais la valeur réellement
  appliquée (`easing` apparaissait désactivé alors qu'il était actif), et changer de
  mode ne corrompt plus une liste `users` écrite en texte.
- La barre de défilement masquée ne réapparaît plus un instant au changement de vue.
- Un recul de l'horloge système ne prolonge plus la pause.
- Les erreurs du moteur sont signalées une fois dans la console du navigateur
  (`KIOSK-AUTOSCROLL`) au lieu d'être ignorées, et ne se répètent plus à chaque image.

### Performances

- **Plus de gel régulier en rotation** sur une grande vue sans carte : tout le tableau
  de bord était fouillé toutes les 5 secondes pour trouver son conteneur de
  défilement. La recherche part désormais de la vue affichée. Mesuré sur une vue de
  7 800 éléments, processeur ralenti 6 fois : les gels d'environ 0,3 s disparaissent
  et l'usage du processeur passe de 16 % à 7 %.
- Une vue qui n'a rien à faire défiler est fouillée toutes les 5 secondes au lieu de
  chaque seconde.

### Documentation

- L'option `enabled` figure désormais dans le README.

## 2.5.4 — 13 septembre 2026

Regroupe les versions 2.5.2 et 2.5.3, publiées le 13 septembre 2026.

### Fluidité

- **Défilement plus doux sur écrans haute densité** (tablettes, téléphones,
  écrans HiDPI) : le moteur avançait par pixels CSS entiers, si bien qu'à vitesse
  normale la vue bougeait une image puis restait immobile la suivante. Il avance
  désormais au pixel physique (un demi-pixel CSS sur écran x2). Mesuré à
  `speed: 1` sur écran x2 : mouvement sur **88 % des images au lieu de 44 %**,
  **3 fois moins d'irrégularité**, vitesse identique, sous Firefox comme sous
  Chromium. Un écran standard x1 ne peut pas afficher plus fin qu'un pixel : pas
  de changement visible dessus.
- Les positions de défilement sont écrites avec `behavior: "instant"`, pour
  qu'un thème imposant `scroll-behavior: smooth` ne perturbe pas le défilement
  automatique.

### Performances

- **Moins de CPU** : quand c'est la page elle-même (et non un conteneur interne)
  qui défile, le conteneur de défilement était recherché à nouveau à chaque
  image — un parcours complet du DOM du tableau de bord, environ 60 fois par
  seconde. Il est désormais mis en cache et revérifié toutes les 5 secondes.
- **Beaucoup moins de CPU dans le pire cas** : si le tableau de bord n'était pas
  détecté (page en cours de chargement, ou structure interne de Home Assistant
  modifiée), tout le DOM était reparcouru à chaque image. La recherche est
  désormais retentée toutes les 2 secondes, et les parcours du DOM ne recopient
  plus leur liste de travail à chaque nœud. Mesuré : temps de script ramené de
  2,2 s à 0,1 s par tranche de 12 s, deux fois moins de mémoire à ramasser. En
  fonctionnement normal, le plugin retient ~0,1 Mo et moins de 1 % de CPU.
- **Rien d'actif sans carte** : le plugin n'enregistre plus aucun écouteur à son
  chargement. Ils sont ajoutés à l'apparition de la première carte et retirés
  dès qu'aucune carte ni rotation n'est active.

### Corrections

- **Le menu latéral défilait à la place du tableau de bord** quand
  la fenêtre du navigateur était réduite. Le plugin cherchait dans toute la page
  la plus grande zone défilable, qui pouvait être le menu latéral de Home
  Assistant. Il part désormais de la carte elle-même et fait défiler la vue qui
  la contient. Sur une vue sans carte (rotation du tableau de bord), la
  recherche est limitée au panneau du tableau de bord et ignore toujours le menu
  latéral. Les zones défilables plus petites que 30 % de la fenêtre (carte
  journal, listes…) ne sont plus prises pour la vue.
- **Le défilement pouvait mettre jusqu'à 5 secondes à démarrer** (régression de
  la 2.5.2) après le chargement d'un tableau de bord ou un changement de vue,
  donc à chaque page avec `rotateViews`. Pendant que Lovelace construisait
  encore la vue, le plugin retenait « rien à faire défiler » pendant 5 secondes.
  Il réessaie désormais chaque seconde, tout en gardant l'économie de CPU
  ci-dessus.
- **La rotation s'arrête quand sa carte est supprimée** : retirer une carte
  `rotateViews` depuis une autre vue du même tableau de bord laissait la rotation
  tourner jusqu'au changement de tableau de bord. Elle s'arrête désormais en
  2 secondes.

### À savoir

- Vérifié dans Firefox : le plugin ne déclenche pas l'avertissement console
  *« effet de positionnement lié au défilement »*, avec ou sans carte. Il
  n'enregistre aucun écouteur `scroll`. Si cet avertissement apparaît, il vient
  d'une autre carte qui écoute `scroll`.

## 2.5.1 — 7 septembre 2026

- **L'anglais devient la documentation par défaut.** HACS ne fait aucune
  négociation de langue et n'affiche jamais que `README.md` : ce fichier est
  désormais l'anglais, pour que les utilisateurs non francophones tombent
  dessus. Les versions françaises sont dans
  [README.fr.md](README.fr.md) et [CHANGELOG.fr.md](CHANGELOG.fr.md), liées en
  haut de chaque fichier. Aucun changement dans le plugin lui-même.

## 2.5.0 — 7 septembre 2026

Regroupe les versions 2.3.0 et 2.4.0, publiées le même jour.

### Nouveautés

- **Anglais et français** : la carte et son éditeur sont désormais traduits.
  L'affichage suit automatiquement la **langue de Home Assistant** de
  l'utilisateur connecté, avec repli sur l'**anglais** pour toute autre langue.
  Nouvelle option **`language`** (`auto` par défaut, `en`, `fr`) pour forcer la
  langue. Documentation anglaise dans [README.md](README.md).
- **Nouvelle option `hideScrollbar`** (Réglages avancés, désactivée par défaut) :
  masque la barre de défilement de la vue pour un rendu plein écran, sans
  empêcher le défilement manuel. Compatible Chrome/WebView, Firefox et Safari.
  La barre est rétablie automatiquement en mode édition, au changement de vue et
  au retrait de la carte.
- **Invisibilité totale en production** : dans les vues « sections » (Home
  Assistant 2024.3+), la carte ne laisse plus de cellule vide dans la grille —
  le conteneur qui l'entoure est masqué avec elle. Emprise nulle également
  déclarée via `getGridOptions()`.

### Corrections

- Une carte présente mais **désactivée**, ou **interdite à l'utilisateur**
  courant, n'interrompait pas la rotation globale héritée d'une autre vue ; le
  défilement continuait à tort (et contournait le filtre utilisateur).
- La rotation de tableau de bord traversait les **sous-vues** (`subview: true`)
  et les **vues masquées** (`visible`). Elles sont désormais exclues.
- La pause consécutive à une interaction n'était pas réinitialisée lors d'un
  changement de vue ; la nouvelle vue restait figée jusqu'à 8 s.

### Divers

- **Économie de ressources** : hors plage horaire, entité inactive, mode édition
  ou pause, la boucle d'animation ne tourne plus à 60 images/s — elle passe sur
  un minuteur (1 s au repos, 250 ms pendant les pauses).
- **Configuration validée** : une configuration invalide (mode, axe, valeurs
  négatives, `activeHours` mal formé) lève désormais une erreur explicite dans
  l'éditeur au lieu d'être acceptée silencieusement.
- Version minimale de Home Assistant portée à **2023.9** (requise par l'éditeur
  graphique), et documentation interne remise à jour.

## 2.2.1 — 20 juin 2026

- Après une interaction, le défilement reprend désormais dans le **sens où il
  allait avant** votre geste (et non plus dans le sens du geste), depuis la
  position où vous l'avez laissé.
- Nouveau logo.

## 2.2.0 — 20 juin 2026

- Panneau de réglages simplifié : seuls **3 réglages essentiels** restent visibles
  (mode, vitesse/durée, pause). Tout le reste est rangé dans **Réglages avancés**.
- Champ « Finesse de la vitesse » retiré (les anciennes configurations restent
  compatibles).

## 2.1.1 — 20 juin 2026

- Correction : le message « Plusieurs cartes Kiosk sur cette page » s'affichait à
  tort en entrant en mode édition alors qu'il n'y avait qu'une seule carte.

## 2.1.0 — 20 juin 2026

- **Rotation sur tout le tableau de bord** : avec l'option activée, une seule
  carte fait défiler toutes les pages, page après page (même celles sans carte).
  Une carte posée sur une autre page reste prioritaire sur cette page.
- **Durée vraiment constante** : en mode durée, le temps de parcours reste stable
  même si le contenu de la page change de taille.
- **Reprise intelligente** : après une interaction, le défilement repart dans le
  sens de votre geste (molette, flèches).
- **Défilement horizontal** en option (vues en colonnes, panneaux larges).
- **Choix des personnes** autorisées via un sélecteur, au lieu d'un champ texte.
- **Message d'erreur** si la plage horaire est mal écrite, et avertissement si
  plusieurs cartes sont posées sur la même page.
- Détection du conteneur à faire défiler plus fiable selon les thèmes/mises en page.
- Comportement remis à zéro proprement à chaque changement de vue.

## 2.0.1 — 20 juin 2026

- Panneau de réglages de la carte plus clair : chaque option a une **description**,
  les réglages avancés sont regroupés dans une section repliable, et seuls les
  champs utiles au mode choisi sont affichés.

## 2.0.0 — 20 juin 2026

- Défilement **plus fluide**, avec un ralenti doux en haut et en bas.
- Nouveau mode **durée fixe** : la vue est parcourue en un temps choisi, quelle
  que soit sa longueur (en plus du mode vitesse classique).
- **Rotation des vues** : possibilité de passer automatiquement à la vue suivante
  une fois en bas.
- Le défilement peut être conditionné à une **entité** (ex. un interrupteur) et
  à une **plage horaire**.
- Éditeur de carte amélioré (interface native Home Assistant).

## 1.2.0 — 20 juin 2026

- Défilement plus léger et plus fluide (moins de charge sur les tablettes et
  écrans muraux).
- Le défilement se met en veille quand l'écran/onglet n'est pas affiché, pour
  économiser la batterie.
- Correctifs de sécurité et de robustesse.

## 1.1.1 — 20 juin 2026

- Correction : en mode édition du tableau de bord, la carte s'affiche bien et le
  défilement s'arrête.

## 1.1.0 — 20 juin 2026

- Nouvel **éditeur graphique** : on règle la carte sans toucher au YAML.
- Possibilité de **ralentir fortement** le défilement (valeurs inférieures à 1).
- En mode édition, la carte affiche un encart visible (titre + description) ;
  le défilement est suspendu pendant qu'on édite.
- Le plugin fonctionne désormais **uniquement via la carte**.

## 1.0.0 — 20 juin 2026

- Première version : défilement automatique des vues en boucle (mode kiosque),
  avec pause en haut/bas et pause pendant l'interaction.
- Carte invisible à ajouter sur le tableau de bord pour activer le défilement.
- Filtre par utilisateur Home Assistant.
