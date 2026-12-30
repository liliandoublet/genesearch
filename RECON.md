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
- **Cote parfois absente du manifeste.** Constat de M0 corrigé en M1 : elle est vide pour l'état civil annuel, présente pour le paroissial. Voir §5.
- **Énumération des registres : non résolue.** robots.txt interdit les pages de recherche et de résultats avec paramètres. Le sitemap, cité en commentaire, est derrière Anubis (testé en M1).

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

---

## 5. Jalon M1, tâche 1a : clé d'identification du Bas-Rhin

Relevé du 30/12/2026. Neuf ARK testés : celui de M0 et huit trouvés dans un moteur de recherche. Aucun n'a été deviné. Huit ont des images (630 vues).

### 5.1 Clé retenue

    clé registre : ark:/78665/2023531          (l'ARK de la notice)
    clé page     : (67, "ark:/78665/2023531", 1)

- `page` est le numéro du canvas dans le manifeste, à partir de 1.
- Contrainte SQLite proposée : `UNIQUE (dept, ark, page)`, et non `UNIQUE (dept, cote, page)`.
- La cote officielle devient une **donnée descriptive**, qui peut être vide.
- Le nom du fichier image (`FRAD067_0098NUM97001010_1`) est conservé pour contrôler les doublons et les changements.

### 5.2 Les trois sources du brief

| Source | Résultat |
|---|---|
| 1. `label` du manifeste et des canvas | **Insuffisant.** Contient la cote pour 4 notices sur 8, sinon seulement l'année (« 1810 - (1810) »). Le même constat vaut pour `ligeoClasseur.unitid`, le champ structuré à utiliser. Canvas : « Image 1 sur 9 ». |
| 2. URL du manifeste (ARK) | **Retenue.** |
| 3. data.gouv.fr | **Rien d'exploitable.** Les Archives d'Alsace n'y publient que les monuments de 1870. La [liste nationale des inventaires](https://www.data.gouv.fr/datasets/6aaa72e824ad794c370ddca4) a 205 lignes pour le Bas-Rhin : aucune cote 3 E ou 4 E, aucun ARK. |

### 5.3 Pourquoi pas la cote officielle

| ARK | Commune, type, dates | Cote (`unitid`) | Lot d'images | Vues |
|---|---|---|---|---|
| 2104746 | Surbourg, mariages, 1732-1778 | `3 E 487 /9` | 48700080 | 289 |
| 1996795 | Lingolsheim, BMS, 1750-1789 | `3 E 267 /10` | 26700080 | 84 |
| 2106159 | Thanvillé, BMS, 1717-1755 | `3 E 490 /1` | 49000010 | 154 |
| 2004611 | Mattstall, table décennale, 1893-1902 | `4 E 900 /16` | 28400201 | 4 |
| 2072646 | Saint-Nabor, décès, 1855 | vide (`4 E 428 /6` dans « Contexte ») | 42802890 | 7 |
| 2023531 | Niederbetschdorf, décès, 1810 | vide | 97001010 | 9 |
| 2105075 | Surbourg, mariages, 1887 | vide | 48704340 | 9 |
| 2099051 | Strasbourg, naissances, 1831 | vide | 48214000 | 74 |

- **Absente** pour les 4 registres annuels d'état civil testés.
- **Non unique.** `4 E 428 /6` est le niveau parent de la notice annuelle 1855. `4 E 900 /16` est la table du canton de Woerth, rangée sous Mattstall : d'autres communes du canton ont probablement la même cote [H]. Avec `(dept, cote, page)`, leurs pages 1 entreraient en collision.

### 5.4 Pourquoi pas le numéro de lot d'images

Un lien indexé associe l'ARK 1996795 (Lingolsheim) à l'image `FRAD067_0098NUM32404760_20`. Cette image existe, mais le manifeste actuel ne contient que le lot 26700080. Lien erroné ou réindexation : je ne peux pas trancher. Le lien ARK → lot n'est donc pas une base sûre.

### 5.5 Preuves et limites

**Unicité**
- [P] Un ARK correspond à une seule notice (`notice_id`) dans les 8 cas.
- [P] Aucune image n'est partagée entre deux ARK, sur 630.
- [P] Les canvas sont numérotés de 1 à n sans trou, et ce numéro égale le suffixe du fichier, dans les 8 cas.

**Stabilité**
- [P] Le permalien de l'ARK 2023531 relevé le 17/11/2026 (`docs/jalon-0-evaluation.md`) est identique le 30/12/2026.
- [P] Les 8 ARK venus du moteur de recherche mènent toujours à la notice annoncée.
- ARK est un identifiant conçu pour être pérenne, attribué par l'institution (autorité 78665).

**Limites**
- Échantillon de 8 registres, choisis par un moteur de recherche et non tirés au hasard.
- Recul de 43 jours seulement. Le site date du 13/11/2025 et les liens de l'ancien site ne redirigent pas [S].
- L'ordre des vues pourrait changer si un registre est renumérisé. D'où le nom de fichier et le SHA-256 conservés : un écart sur une page connue doit être signalé, pas écrasé.

### 5.6 Pour l'adaptateur

- **Type d'acte** : dans `label` pour le paroissial et les tables, dans « Contexte » pour l'état civil annuel. Un registre BMS mélange baptêmes, mariages et sépultures : `type: paroissial`.
- **Notice sans images.** L'ARK 2072720 (décès 1933-1942) renvoie du **HTML en 200** à la place du manifeste. Contrôler que la réponse est bien un manifeste JSON.
- **Dimensions.** Celles du canvas sont souvent fausses (celles de la première vue, recopiées). Utiliser `images[0].resource` ou `info.json`.

### 5.7 Énumération : toujours ouverte

- Notices HTML et sitemap sont derrière Anubis. L'inventaire data.gouv.fr ne donne rien.
- L'URL `/manifest` d'une notice sans images renvoie la page HTML sans défi. S'en servir pour parcourir l'arborescence reviendrait à passer par une faille d'Anubis : exclu.
- **Pour M1, ce n'est pas bloquant** : les ARK ci-dessus suffisent aux 20 pages sur 2 registres.
- **Pour un lot de masse, ça l'est.** Il faut demander aux Archives d'Alsace la liste des ARK (export EAD ou CSV), avec l'accord écrit déjà recommandé.

### 5.8 Langue et écriture : à prévoir avant l'OCR

[P] La page 2 du registre 2023531 (Niederbetschdorf, 1810) est rédigée en **allemand, en écriture Kurrent**, sous une page de garde imprimée en français. Un modèle Kraken entraîné sur du français n'y donnera rien d'exploitable.

- Repère du jalon 0 pour l'Alsace : allemand surtout de 1793 à 1810 et de 1871 à 1919, français de 1810 à 1871, latin ou allemand dans les registres paroissiaux avant 1793.
- Le routage par type d'acte ne suffit donc pas pour ce département : il faut aussi la langue, déduite de la période puis contrôlée sur une page.
- Pour l'essai de 20 pages, Strasbourg 1831 convient à un modèle français. Surbourg 1732-1778 est probablement en latin [H].

---

## 6. Essai de bout en bout, 20 pages (M1, tâche 1c, 30/12/2026)

Registres : Strasbourg, naissances 1831, pages 1 à 13 (`ark:/78665/2099051`, sans cote) et Saint-Nabor, décès 1855, pages 1 à 7 (`ark:/78665/2072646`, cote `4 E 428 /6`). Modèle : [ManuMcFondue v4](https://zenodo.org/records/10886224), CC BY 4.0.

### 6.1 Critères

| critère | résultat [P] |
|---|---|
| énumération, image, MD, purge | 20 pages validées, 20 images purgées (24,1 Mo) |
| en-tête complet avec `diffusion` | 20 sur 20, toutes `publiable` |
| SHA-256 vérifié avant purge | 20 sur 20 ; une purge lancée avant validation n'a rien supprimé |
| `kill -9` pendant le téléchargement | tué à 9 images, 11 demandées ensuite : ni doublon ni trou |
| `kill -9` pendant la transcription | tué 2 fois, reprise à la page interrompue |
| nouveau `fetch` après purge | aucune image redemandée |
| débit | 5,53 s au minimum entre deux départs, 7,60 s en moyenne (13 écarts mesurés au second passage) |
| blocage | aucun |

### 6.2 Limites de la transcription

- **Noms propres peu fiables.** Sur la page 3 de Saint-Nabor, lue à l'œil, 2 patronymes de défunts sur 4 sont exacts en marge : Jetter devient « Petter », Sutter devient « Suter ». Ce n'est pas une mesure d'erreur, qui relève de M3.
- **La confiance ne reflète pas la qualité** : cette même page affiche 0,85.
- **Ordre de lecture parfois mélangé** entre la page de gauche et celle de droite : voir 6.4.
- **Lignes perdues.** Kraken en a ignoré 52 sur les 15 pages où le compte est relevé, dont 24 sur un formulaire vierge en petits caractères. Le journal les signale, le MD non.
- **Feuillets insérés.** La page 4 de Strasbourg est une traduction allemande de 1944, dactylographiée et collée dans le registre de 1831 : le modèle n'en tire rien. Sa valeur `diffusion` suit la date du registre, pas celle du feuillet.

### 6.3 Durées

La transcription prend environ 40 s par page sur un cœur, contre 7,6 s pour le téléchargement : c'est elle qui limite le volume. Pour 1 000 pages, compter environ 11 h de transcription et 2 h de téléchargement.

### 6.4 Découpe des doubles pages

Les 20 mêmes images ont été retéléchargées, transcrites avec et sans découpe, puis purgées [P]. La reliure est trouvée sur les 19 doubles pages ; la page simple reste entière.

| mesure | sans découpe | avec découpe |
|---|---|---|
| vues où gauche et droite se mélangent | 6 sur 19 (46 lignes sur 2 141) | 0 |
| lignes à cheval sur la reliure | 1 sur 2 147 | 0 |
| lignes ignorées par Kraken | 57 | 63 |
| noms exacts | 20 sur 51 | 22 sur 51 |
| noms approchants (similarité ≥ 0,75) | 37 sur 51 | 38 sur 51 |

- **La découpe corrige l'ordre de lecture, pas la lecture des noms.** Cinq noms gagnés, trois perdus : l'écart n'est pas significatif.
- Noms relevés à l'œil sur 5 vues avant de lire le nouveau texte, sans relecture par un paléographe. Seuls les noms bien lisibles sont comptés : le score réel est sans doute plus bas.
- Le rapprochement approximatif se trompe dans environ 5 % des cas (10 faux sur 186 noms absents de la page).
- **La limite est donc le modèle de lecture**, à comparer avec d'autres en M3.

---

## 7. Comparaison des modèles de lecture (30/12/2026)

Cinq vues (19 actes), les mêmes 51 noms qu'en 6.4, plus 58 âges et métiers manuscrits relevés sur les images [P].

| mesure | ManuMcFondue (actuel) | LECTAUREP | Teklia DAI-CReTDHI |
|---|---|---|---|
| noms exacts | 22 / 51 | 3 / 51 | **27 / 51** |
| noms approchants (≥ 0,75) | 38 / 51 | 22 / 51 | **43 / 51** |
| faux rapprochements | 10 / 186 | 8 / 186 | **3 / 186** |
| âges et métiers justes | 13 / 58 | 2 / 58 | **56 / 58** |
| mots du formulaire | 44 / 105 | 27 / 105 | 104 / 105 |
| durée sur 4 cœurs, sans GPU | ~40 s par vue | ~40 s par vue | ~195 s **par acte** |

ManuMcFondue et Teklia réunis : 32 noms exacts et 47 approchants sur 51.

### 7.1 Le modèle Teklia

- [RecordGold-ATR](https://huggingface.co/Teklia/Qwen2.5-VL-7B-DAI-CReTDHI-RecordGold-ATR) : Qwen2.5-VL 7B spécialisé sur environ 38 000 actes paroissiaux français du XVIe au XVIIIe siècle. Sa fiche annonce 9,24 % de caractères faux, contre 16,31 % pour Gemini 3.0 Pro et 20,15 % pour Claude Opus 4.5 [S].
- [Record-Detection](https://huggingface.co/Teklia/YOLOv26-DAI-CReTDHI-Record-Detection) : détecte les actes sur une double page. 19 actes trouvés sur 19 en 7 s par vue, mais la marge gauche est parfois rognée ; les cadres ont été élargis avant lecture.

### 7.2 Ses erreurs sont crédibles, donc dangereuses

- Jetter et Sutter, deux familles, deviennent toutes deux « Beller » sur le même acte.
- « courant » devient « nivose » ou « ventous » : le modèle connaît surtout des registres plus anciens.
- « Mort le 16 mars 1833 » devient 1839 ; un veuvage daté du 14 avril 1829 devient « domiciliée depuis quatorze ans ».
- Il ne donne aucun score de confiance par mot dans cet essai.

Conséquence : garder les deux lectures dans l'index, et ne jamais présenter un nom ou une date sans le lien vers l'image.

### 7.3 Limites de l'essai

- Vérité relevée par une seule personne, sur les noms bien lisibles, dans deux registres seulement.
- Teklia a lu des actes isolés, avec l'année et la commune fournies, en version compressée 8 bits. Les modèles Kraken ont lu des demi-vues entières.
- McCATMuS n'a pas été testé : Zenodo a refusé le téléchargement (HTTP 429) à chaque essai.
- Autre piste, non testée : une [étude de 2026](https://www.researchsquare.com/article/rs-9353651/v1) (prépublication) sur 370 actes de décès français donne 3,5 % d'erreur à GPT-4o, 6,0 % à Qwen3-VL 30B et 29,5 % à Transkribus [S].

### 7.4 Grands modèles généralistes : Claude

Les 19 mêmes actes, lus une seule fois chacun, à l'aveugle, sans les noms attendus ni les autres transcriptions [P].

| mesure | Teklia | Claude Haiku 5.5 | Claude Sonnet 5.6 | Claude Opus 5.6 |
|---|---|---|---|---|
| noms exacts | 27 / 51 | 42 / 51 | **49 / 51** | **49 / 51** |
| noms approchants (≥ 0,75) | 43 / 51 | 44 / 51 | 51 / 51 | 51 / 51 |
| âges et métiers justes | 56 / 58 | 46 / 58 | **58 / 58** | 57 / 58 |
| faux rapprochements | 3 / 186 | 7 / 186 | 3 / 186 | 4 / 186 |

- **Biais important** : la vérité a été relevée par Claude lui-même (Opus 5.6). L'écart entre modèles Claude et les autres est donc à confirmer par une relecture humaine.
- Coût estimé de Sonnet 5.6 : 25 à 50 $ pour 1 000 vues de 4 actes, selon l'usage ou non du mode différé (moitié prix). Opus : le double. Estimation à partir de ~2 200 jetons lus et ~700 écrits par acte, à mesurer sur un vrai lot.
- Les images partent chez un prestataire : à accorder avec les conditions des Archives, et à exclure pour les pages `interne` sans décision explicite.
- Gemini et GPT n'ont pas été essayés : il faut un compte payant.
- Sur les registres paroissiaux d'avant 1800, la fiche de Teklia place son modèle devant Claude Opus 4.5 (7,19 % contre 14,17 % d'erreur sur 1750-1800) [S]. Non vérifié sur nos pages ni avec les modèles Claude récents.

### 7.5 Incident

`archives67.alsace.eu` a répondu 503 à quatre requêtes espacées sur robots.txt, à 12 h 46 UTC. Le client s'est arrêté seul. L'essai a utilisé les images déjà préparées en 6.4.
