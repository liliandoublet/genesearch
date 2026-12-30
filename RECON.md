# RECON — jalon M0

Relevé du 30/12/2026, une requête par seconde au plus. Aucun code métier n'a été écrit.

Niveaux de preuve : **[P]** prouvé par une requête ce jour ; **[S]** source secondaire ; **[H]** hypothèse, non prouvée.

## Verdict

| Département | Verdict | Raison |
|---|---|---|
| **38 Isère** | **Bloqué, M0 non validé** | La visionneuse est derrière une protection anti-robot. L'endpoint image n'est **pas prouvé**. La licence n'est pas la LO-2.0. |
| **67 Bas-Rhin** (repli) | **Techniquement prêt** | Manifeste IIIF et image pleine résolution obtenus sans défi. Licence Ouverte 2.0 déclarée dans le manifeste. |

---

## 1. Isère (38)

### 1.1 Domaines

| Domaine | Rôle | Constat |
|---|---|---|
| `archives.isere.fr` | Portail éditorial (Drupal 11) | [P] Accessible. **N'héberge pas la visionneuse des registres.** |
| `archivesenligne1.archives-isere.fr` | Visionneuse et images | [P] Protégé contre les robots. C'est le domaine à mettre en config, pas `archives.isere.fr`. |
| `www.archives-isere.fr` | Ancien site | [P] Certificat TLS auto-signé vu depuis cette session. Non exploré. |

Point d'entrée, relevé sur la page [Registres paroissiaux et d'état civil](https://archives.isere.fr/page/registres-paroissiaux-et-detat-civil) :

    https://archivesenligne1.archives-isere.fr/etat-civil-et-registres-paroissiaux-5?arko_default_68495321cfc3a--ficheFocus=

### 1.2 Visionneuse

- Le paramètre `arko_default_…` est la signature d'**Arkothèque**, l'éditeur du site de Paris (voir `docs/jalon-0-evaluation.md`, §1.1). [H], très probable.
- Conséquence : `adapter: iiif` est sans doute faux pour l'Isère. Ce serait `arko`.
- Endpoint image, manifeste, ARK, bouton de téléchargement, métadonnées : **inconnus**. Aucune URL n'est proposée ici, puisqu'aucune n'a pu être prouvée.

### 1.3 Anti-robot

[P] Trois requêtes (`/robots.txt`, le portail, la page état civil) ont reçu la même réponse, HTTP 200 :

    set-cookie: bot_mitigation_cookie=…
    x-robots-tag: noindex
    <script>window.location.href='/redirect_…'</script>
    <noscript>This website requires JS enabled and cookies</noscript>

- Le **robots.txt de ce domaine est donc illisible** : ses règles sont inconnues. Celui de `archives.isere.fr` est lisible et permissif, mais ne vaut que pour le portail.
- Un client `httpx` ne passera pas. Attention : le code est **200**, pas 403. Un fetch naïf enregistrerait la page de défi comme une image.
- Je me suis arrêté là. Résoudre le défi avec un navigateur automatisé serait un contournement, ce que le cadre du dépôt exclut déjà.
- FranceArchives renvoie le même défi.

### 1.4 Licence et conditions

**La Licence Ouverte 2.0 n'apparaît dans aucun des documents lus.** L'Isère applique son propre [règlement](https://archives.isere.fr/sites/isere-archives-fr/files/2021-01/reglement_reutilisation_infos_publiques_0.pdf) et ses [tarifs](https://archives.isere.fr/sites/isere-archives-fr/files/2021-01/tarifs.pdf), adoptés le 24/09/2010 et toujours publiés sur la page [Réutiliser un document](https://archives.isere.fr/page/reutiliser-un-document). [P]

La page cite « l'indexation des fonds, la constitution de bases de données » comme des réutilisations. Le projet est donc bien concerné.

| Usage | Régime (règlement, art. 5) |
|---|---|
| Interne, non commercial | **Libre et gratuit**, avec « licence clic » pour les documents en ligne |
| Interne, commercial | Gratuit, licence à demander |
| Diffusion non commerciale | Gratuite, licence à demander |
| Diffusion commerciale | Licence et redevance |

- **Fourniture d'images par les Archives.** Pour un usage interne commercial : de 0,35 €/vue/an (jusqu'à 10 000 vues) à 0,03 € (au-delà d'un million). Pour un usage interne non commercial, le tarif n'indique pas de redevance, mais l'art. 4.2.1 évoque des frais de fourniture.
- **Remise en lot prévue.** L'art. 4.1 prévoit la remise des images déjà numérisées, en JPEG, sur un support fourni par le demandeur. C'est la voie officielle pour un volume important.
- **Délai.** Réponse sous un mois ; le silence vaut rejet (art. 6).
- **Mention exigée.** « Archives départementales de l'Isère, cote » (art. 3.7).
- **Mentions légales contraires.** Les [mentions légales](https://archives.isere.fr/page/mentions-legales-et-credits) de `archives.isere.fr` soumettent à accord toute exploitation d'une partie substantielle du site, « même à titre privé ». Leur portée face au CRPA (L.321-3) et sur le domaine de la visionneuse reste à trancher.
- **Non lus.** Les CGU de la visionneuse et le texte de la « licence clic ».

### 1.5 Couverture en ligne

[P] Registres paroissiaux : le plus ancien du département remonte à 1541 (Artas), sa mise en ligne n'est pas précisée. État civil : Grenoble et La Tour-du-Pin jusqu'en 1902, Saint-Marcellin jusqu'en 1896 (commune de Saint-Marcellin : 1892), Vienne jusqu'en 1906. Une partie de l'état civil de la ville de Grenoble est sur le site des archives municipales.

[S] Le recensement de 1946 serait en ligne. Il est plus récent que le délai de 100 ans retenu par le projet le 17/11/2026.

### 1.6 Pour débloquer

1. **Demande écrite aux Archives de l'Isère**, la seule voie qui permette un traitement en volume : remise en lot (art. 4.1), ou autorisation d'accès automatisé avec un débit convenu.
2. **Relevé manuel.** Ouvrir un registre dans un navigateur normal, afficher et télécharger une vue, puis exporter le HAR sans données sensibles. Cela prouverait l'endpoint et compléterait M0, mais **n'autoriserait pas** le fetch automatique, qui resterait bloqué par le défi.

---

## 2. Repli : Bas-Rhin (67)

Cinq requêtes au total sur `archives67.alsace.eu`. La toute première, sur robots.txt avec le User-Agent par défaut de `curl`, a reçu un 403 ; les suivantes, avec un User-Agent explicite, sont passées.

### 2.1 Chaîne prouvée [P]

| Étape | URL | Résultat |
|---|---|---|
| Manifeste | `https://archives67.alsace.eu/ark:/78665/2023531/manifest` | 200, IIIF Presentation 2, 9 vues |
| Service | `…/iiif/FRAD067_0098NUM/FRAD067_0098NUM970/FRAD067_0098NUM97001010/FRAD067_0098NUM97001010_1.jpg/info.json` | 200, Image API 3, `level2`, 3808 × 3296 |
| Image | `<service>/full/max/0/default.jpg` | 200, `image/jpeg`, **3808 × 3296, 1 390 522 octets**, 2,9 s |

L'image a été ouverte et regardée : première page du registre des décès de Niederbetschdorf, 1810. Une seule image a été téléchargée.

### 2.2 Pièges pour l'adaptateur

- **`full/max`, pas `full/full`.** Le manifeste annonce Image API 2, mais `info.json` répond en API 3, où `full` n'existe plus comme taille. Se fier à `info.json`.
- **Le lien direct du manifeste est à éviter.** `resource.@id` pointe vers `/archive/download?file=…/data/…`, et `/data/` est interdit par robots.txt. Passer par `service.@id`.
- **`info.json` est servi en `text/html`.** Ne pas valider sur le Content-Type.
- **Aucune cote dans le manifeste.** Il donne le lieu, le contexte (dont le type, « Décès »), les dates et le nombre de vues. La clé `(dept, cote, page)` demande donc de trouver la cote ailleurs, ou d'utiliser l'ARK.
- **Énumération des registres : non résolue.** robots.txt interdit les pages de recherche et de résultats avec paramètres. Le sitemap y est cité en commentaire, non testé.

### 2.3 Règles d'accès

- robots.txt [P] : `Crawl-delay: 5` ; interdits : `/data/`, `/img/`, `/archive(s)/*/view:*`, et la recherche avec paramètres. `/iiif/` et `/ark:` ne sont pas interdits. Soit `rate: 0.2`, et non 1.0.
- Licence [P] : le manifeste déclare « Licence ouverte 2.0 Etalab » et `manifestDownloadable: true`.
- Licence nominative gratuite à souscrire, d'après la délibération du 06/12/2021 relevée au jalon 0. Le même rapport recommande un accord écrit avant tout téléchargement par lots.
- Débit : sur la base de cette seule image, 10 Go font environ 7 200 vues, soit 10 h à une requête toutes les 5 s.

---

## 3. Écarts avec le brief, à trancher avant M1

1. **« Le moissonnage est autorisé » est trop large.** Le droit de réutiliser (CRPA L.321-1) ne donne pas le droit de passer une protection technique. L'art. L.324-2 permet aussi aux services d'archives de percevoir une redevance. Le cadre juridique du dépôt recense plusieurs départements avec seuils, licence payante ou fonds exclus. « Tous les départements » n'est donc pas atteignable par le seul moissonnage.
2. **`licence: LO-2.0` ne doit pas être une valeur par défaut.** Pour l'Isère, elle serait fausse dans chaque fichier MD. Il faut une valeur par domaine, par exemple `REG-38-2010`.
3. **La stack contredit le dépôt.** Brief : Python 3.12, SQLite, `core/` à la racine. Dépôt : Python 3.11, registre PostgreSQL, `src/doudoumil_search/`. Remplacement ou cohabitation ?
4. **Données personnelles absentes du brief.** Le dépôt a fixé des délais par type d'acte (naissance 100 ans, mariage 75, décès 25, recensement 100) et relevé les mentions marginales sensibles (adoption, reconnaissance…). À reprendre dans le schéma MD et l'index.
5. **L'OCR sera le goulot, pas le réseau.** Socface a traité 450 000 images en près de 8 jours sur des GPU V100. À ce rythme, les 250 millions de pages d'actes estimées au jalon 0 prendraient environ 12 ans.
6. **Landes, « 0,004 EUR/vue » :** chiffre non sourcé, département non étudié dans le dépôt.

## 4. Configuration proposée (non appliquée)

    archivesenligne1.archives-isere.fr:
      licence: REG-38-2010    # règlement du 24/09/2010, pas LO-2.0
      redevance: false        # usage interne non commercial
      rate: 0                 # bloqué tant qu'il n'y a pas d'accord écrit
      adapter: arko           # à confirmer
    archives67.alsace.eu:
      licence: LO-2.0
      redevance: false
      rate: 0.2               # Crawl-delay: 5
      adapter: iiif
