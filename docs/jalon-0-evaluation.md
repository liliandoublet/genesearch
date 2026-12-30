# Jalon 0 : évaluation des sources, de la transcription et de la stack

Recherche documentaire menée le 17/11/2026, volet juridique relu et corrigé le 29/12/2026 (§5, §7 et §10). Aucune ligne de code de production n'a été écrite.

Niveaux de confiance utilisés :

- **[V]** : vérifié sur une page ou un document officiel, lu en entier ;
- **[T]** : constat technique sur une ressource publique (robots.txt, manifeste, code JavaScript servi par le site), sans documentation officielle ;
- **[S]** : source secondaire ;
- **[NV]** : non vérifié.

Les conséquences pour la transcription et les recommandations sont mon analyse. Elles ne sont pas sourcées en tant que telles.

---

## 0. Synthèse

| Territoire | Verdict | Condition bloquante principale |
|---|---|---|
| **Bas-Rhin** (Archives d'Alsace, site de Strasbourg) | **GO conditionnel**, à traiter en premier | Souscrire la licence nominative gratuite et obtenir l'accord écrit des Archives pour un téléchargement par lots via IIIF. |
| **Paris** (Archives de Paris) | **GO conditionnel**, limité à l'état civil de 1860 et après | Au-delà de 10 000 vues, une demande de réutilisation massive est obligatoire. Les CGU contredisent la licence. Les fonds reconstitués sont exclus. Il n'existe aucun permalien de vue documenté. |
| **Haut-Rhin** (Archives d'Alsace, site de Colmar) | **NO-GO en l'état**, à réévaluer | Protocole d'accès aux images inconnu : API propriétaire, cookie d'acceptation de licence, captcha présent dans le code. |

**Ordre conseillé :**

1. Bas-Rhin, période française 1810-1870.
2. Bas-Rhin, période allemande 1871-1906, limitée par la règle des 120 ans.
3. Paris 1860-1906, une fois l'accord écrit obtenu.
4. Haut-Rhin, une fois le protocole d'accès clarifié.

Pourquoi le Bas-Rhin d'abord :

- C'est le seul portail qui expose un manifeste IIIF public avec un **permalien ARK pour chaque vue**. Cela satisfait directement la règle du jalon 1 : « aucun acte sans lien vérifiable vers sa source ».
- Sa licence est explicitement gratuite pour l'usage commercial.
- Sa période française permet de mettre au point le pipeline avant d'affronter le Kurrent.

**Recommandation de stack : option A**, PostgreSQL seul sur un serveur hébergé en France (voir §4).

---

## 1. Paris (Archives de Paris)

### 1.1 Portail et protocole d'accès aux images

**Plateforme. [V]**

- Arkothèque, éditée par la société 1 égal 2 : https://archives.paris.fr/mentions-legales
- Point d'entrée de l'état civil : https://archives.paris.fr/archives-numerisees/etat-civil-de-paris
- Recherche des actes : https://archives.paris.fr/archives-numerisees/etat-civil-de-paris/etat-civil-a-partir-de-1860/consulter-les-actes-detat-civil

**Identification d'un registre et d'une vue. [V]**

- Un registre est identifié par sa cote (par exemple 6N 246 pour un acte, V11E 103 pour une table décennale).
- Une vue est désignée par sa position, par exemple « p.15/31 ».
- Source : guide officiel « Rechercher un acte d'état civil », mis à jour en novembre 2025 : https://archives.paris.fr/image/302956/12147678?size=!800,800&region=full&format=pdf&download=1&crop=centre&realWidth=2000&realHeight=1125&force-inline

**URLs de la visionneuse. [V pour la forme, non testé]**

- L'identifiant de la vue se trouve dans le **fragment `#`** de l'URL, donc côté navigateur. Exemple publié par le site : `…#/_recherche-api/visionneuse-infos/arko_default_660c2686b1e65/arko_fiche_6ad0e36c2a248/arko_default_660c28533dcff/image/12150557`
- Page où figure cet exemple : https://archives.paris.fr/informations-pratiques/actualites/actualites-du-site-internet-des-archives-de-paris-mise-a-jour-du-7-octobree-2026

**Images. [T]**

- La visionneuse repose sur OpenSeadragon et charge des `info.json` de type IIIF Image API.
- La table de routage publique déclare une route `/_recherche-images/show/{idFiche}/{mediaType}/{idImage}/{pos}/{iiifString}`.
- Aucun manifeste IIIF Presentation n'est public ni documenté **[NV]**. Rien n'a été testé.

**Permaliens par vue : aucun n'est documenté.**

- Une route `/ark:{link}` existe dans le code **[T]**.
- Selon des forums de fin 2025, les anciens liens de visionneuse ont été cassés par la refonte du site **[S]**.
- **C'est un risque direct pour la contrainte du jalon 1.**

**Téléchargement. [V]**

- Le téléchargement à l'unité est proposé par le bouton « Enregistrer l'image » (guide, p. 22-24).

**robots.txt. [V]**

- https://archives.paris.fr/robots.txt n'interdit que `/_arkotheque/` et `/tags/`.
- Il ne fixe aucun `Crawl-delay`.

### 1.2 Licence et redevances

**Licence ouverte. [V]**

- Délibération **2018 DAC 8G**, Conseil de Paris siégeant en formation de Conseil départemental, séance des 2-5 juillet 2018.
  - Elle adopte la Licence Ouverte (décret 2017-638) pour les archives numérisées publiées sur archives.paris.fr.
  - Elle réserve les droits de tiers et les droits d'exclusivité au sens de l'article L.325-3 du CRPA.
  - Elle fixe un coût horaire de mise à disposition de 26 €.
- PDF : https://archives.paris.fr/image/303271/11814930?size=!800,800&region=full&format=pdf&download=1&crop=centre&realWidth=1240&realHeight=1754&force-inline

**Page « Réutilisation ». [V]**

- Adresse : https://archives.paris.fr/archives-numerisees/reutilisation-des-informations-publiques
- Elle déclare la réutilisation gratuite, « y compris commerciale ».
- Mention exigée : titre, date, « Archives de Paris », cote, date du téléchargement.
- Une « déclaration de diffusion/publication » est demandée en cas de diffusion.

**Réutilisation massive (plus de 10 000 vues). [V]**

- Elle passe par un formulaire de demande.
- Les Archives remettent alors les images JPEG sur un disque dur fourni par le demandeur. Les frais techniques sont de 26 €/h, sur devis.
- Formulaire : https://archives.paris.fr/image/303271/11814929?size=!800,800&region=full&format=pdf&download=1&crop=centre&realWidth=1240&realHeight=1754&force-inline

**Exclusivité FamilySearch. [V]**

- La liste des fonds exclus de la réutilisation massive, datée du 28/12/2021, comprend les **actes reconstitués (XVIe-1859)**, avec la mention « Le droit d'exclusivité appartient à FamilySearch ».
- Liste : https://archives.paris.fr/image/303271/11814931?size=!800,800&region=full&format=pdf&download=1&crop=centre&realWidth=1240&realHeight=1754&force-inline
- La page « Réutilisation » (§3, relue le 29/12/2026) va plus loin : elle exclut de la réutilisation, **sans condition de volume**, les fonds numérisés par des partenaires privés, dont ceux du partenariat FamilySearch approuvé par le Conseil de Paris des 20-22 novembre 2017. À clarifier par écrit ; d'ici là, ne pas utiliser ces actes.
- La liste exclut aussi le fichier des électeurs de Paris (1860-1870), celui du département de la Seine (1921-1939), le fichier des successions déclarées (1858-1899) et les tables des successions (1791-1853).
- La durée de l'exclusivité n'a pas été trouvée **[NV]**. Le CRPA (article L.325-3) plafonne à 15 ans les exclusivités liées à la numérisation de ressources culturelles **[V]** : https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000031366350/LEGISCTA000031367750/
- Les **fichiers** alphabétiques de la reconstitution ne sont pas cités nommément dans cette liste **[NV]**.

**Contradiction avec les CGU. [V]**

- L'article 4 des CGU (https://archives.paris.fr/cgu) dit : « toute utilisation à des fins commerciales et publicitaires est strictement interdite ».
- Ces CGU émanent de l'éditeur du site, la société 1 égal 2, et non des Archives. Elles contredisent la délibération 2018 DAC 8G.
- Il faut une confirmation écrite des Archives.

**Aucune redevance propre à l'usage commercial ou généalogique n'a été trouvée.** Le seul montant identifié est le forfait de 26 €/h.

### 1.3 Particularités des fonds et effet sur la transcription

**Destruction de 1871. [V]**

- Les incendies de mai 1871 ont détruit environ 8 millions d'actes : l'état civil antérieur à 1860 et les registres paroissiaux antérieurs à 1792.
- Source : https://archives.paris.fr/recherches/presentation-des-fonds/sources-genealogiques/etat-civil-reconstitue-xvisupesup-siecle-1859
- Les chiffres officiels de la reconstitution divergent : « un tiers », « près de trois millions » ou « environ 2 millions » d'actes selon les pages.

**État civil reconstitué.** Il est exclu de la réutilisation massive (§1.2), donc **hors périmètre du pilote**. Pour mémoire, il se présente ainsi :
- fiches cartonnées préimprimées remplies à la main ;
- formulaires de la Préfecture de la Seine ;
- images en noir et blanc issues de microfilms.

**État civil de 1860 et après, 20 arrondissements. [V]**

| Fonds | Période en ligne |
|---|---|
| Naissances | 1860-1924 |
| Mariages | 1860-1950 (les sources divergent entre 1946 et 1950) |
| Décès | 1860-1986 |
| Tables décennales | 1860-1932 |

- Communicabilité : décès sans délai, naissances et mariages après 75 ans (guide, p. 34 et 38).
- La collection numérisée est celle des mairies, avec les mentions marginales.

**Effet probable sur la transcription (mon analyse) :**

- **Mise en page.** Ce sont des registres manuscrits en pleine page, avec deux pages par vue et plusieurs actes par page. Il faut donc **segmenter les actes** avant d'extraire les champs. Le nom et le numéro portés en marge aident à repérer les actes.
- **Mentions marginales.** Certaines relèvent des catégories que la CNIL demande d'occulter : reconnaissance, adoption, francisation, changement de sexe, « mort en déportation » (voir §5). Elles sont conservées telles quelles (décision du 30/12/2026, §10).
- **Écriture.** Elle est cursive française administrative et relativement régulière. Les tables décennales ont des en-têtes imprimés et des colonnes, ce qui les rend plus faciles à structurer.
- **Référence la plus proche.** Le jeu M-POPP (mariages de Paris et de sa banlieue, 1880-1940) donne un taux d'erreur par caractère (CER) de 6,57 % sur le manuscrit et un F1 d'extraction de 73,51 % : https://arxiv.org/html/2404.19329
  - Autrement dit, environ un champ sur quatre serait faux ou manquant sans relecture. C'est l'ordre de grandeur à attendre avant le contrôle du jalon 4.

### 1.4 Recommandation pour Paris

**GO conditionnel, en deuxième position.** Le périmètre se limite aux registres de 1860 et après des 20 arrondissements, plus les tables. Il exclut tout l'état civil reconstitué.

Préalables :

1. Écrire aux Archives de Paris pour faire confirmer :
   - que la Licence Ouverte prime sur l'article 4 des CGU ;
   - les modalités d'un téléchargement automatisé à débit limité ;
   - l'existence d'un identifiant stable par vue.
2. Décider entre deux modes (voir les décisions attendues) :
   - la **demande de réutilisation massive**, qui implique une remise sur disque, en contradiction avec le plafond de 10 Go et l'absence de stockage durable des images ;
   - un **téléchargement limité à 10 000 vues**, qui ne suffit qu'à un échantillon.
3. Si aucun permalien n'existe, la règle « lien vérifiable vers la vue » ne pourra reposer que sur le triplet cote + numéro de vue + URL de recherche. Ce point est à arbitrer au jalon 1.

---

## 2. Alsace (Archives d'Alsace : Bas-Rhin et Haut-Rhin)

### 2.1 Organisation

**Fusion des services. [V]**

- Les deux services ont fusionné en « Archives d'Alsace », service de la Collectivité européenne d'Alsace (CeA) : https://www.data.gouv.fr/api/1/organizations/archives-dalsace/
- Il y a un site institutionnel commun, https://archives.alsace.eu/, mais **deux portails distincts sur deux logiciels différents** :
  - Strasbourg : https://archives67.alsace.eu/ (nouveau site depuis le 13/11/2025, avec des ARK) ;
  - Colmar : https://archives68.alsace.eu/
- Les anciens domaines archives.bas-rhin.fr et archives.haut-rhin.fr redirigent vers ces portails.

**Archives municipales. [NV]** Les villes de Strasbourg et de Mulhouse ont leurs propres archives et leurs propres bases. Ce sont d'autres déposants, avec d'autres licences. Elles sont **hors périmètre** tant que rien n'est vérifié.

### 2.2 Licence et redevances (commune aux deux sites)

**Délibération CD-2021-8-6-1 du Conseil de la CeA, 6 décembre 2021. [V]**

- Elle vote « la gratuité de réutilisation, **y compris commerciale**, des informations publiques détenues par les Archives d'Alsace à compter du 1er janvier 2022 ».
- Elle soumet toute réutilisation à la **souscription d'une licence gratuite** conforme à la licence ouverte.
- Elle abroge les délibérations tarifaires de 2017 : CD/2017/015 pour le Bas-Rhin, CD-2017-3-7-2 pour le Haut-Rhin.
- PDF : https://archives.alsace.eu/media/3ackvjny/délibération-du-6-décembre-2021.pdf

**Modèle de licence. [V]**

- « Licence ouverte 2.0 », nominative : un formulaire à signer, avec un champ « à M/Mme … ».
- Paternité exigée : « Archives d'Alsace, site de Strasbourg / site de Colmar », avec le lien et la date de dernière mise à jour.
- PDF : https://archives.alsace.eu/media/z21hqaxq/licence-etalab.pdf

**Aucune redevance de réutilisation n'est en vigueur. [V]** Les tarifs 2026 portent sur les prestations de reproduction ; leur détail n'a pas été lu **[NV]**.

### 2.3 Bas-Rhin : accès technique

**IIIF confirmé. [T]**

- Manifeste réel : https://archives67.alsace.eu/ark:/78665/2023531/manifest
  - IIIF Presentation 2 ;
  - `"license": "Licence ouverte 2.0 Etalab"` ;
  - `"attribution": "Archives d'Alsace Site de Strasbourg"`.
- Image API 3 de niveau 1. Exemple : vue de 3808 × 3296 px, tuiles de 256 px.
- Permalien stable par vue : `https://archives67.alsace.eu/ark:/78665/2023531/img:FRAD067_0098NUM97001010_1`

**robots.txt** (https://archives67.alsace.eu/robots.txt) **[T]** :
- `Crawl-delay: 5` ;
- `Disallow: /data/`, qui est le chemin des fichiers « originaux » téléchargeables ;
- `/iiif/` et `/ark:` ne sont pas interdits.

**Protection anti-robot Anubis. [T]**

- Les pages HTML sont protégées par Anubis, un défi de preuve de travail en JavaScript. Sa page indique qu'elle vise le moissonnage agressif.
- Les manifestes et les `info.json` IIIF répondaient sans défi le 17/11/2026.
- **Il ne faut pas contourner Anubis.** Le pipeline s'en tiendra aux points d'accès IIIF, à un rythme d'une requête toutes les 5 s au plus, et après accord écrit.

**Couverture en ligne. [V]**

- État civil 1792-1912 pour les naissances et mariages, 1792-1922 pour les décès.
- Registres paroissiaux du XVIe siècle à 1792.
- Source : https://archives.alsace.eu/votre-recherche/aide-a-la-recherche/famille-et-genealogie/etablir-la-genealogie-de-sa-famille/

### 2.4 Haut-Rhin : accès technique

**Notices et visionneuse. [V]**

- Les notices et la visionneuse ont des ARK. Exemple : https://archives68.alsace.eu/ark:/46858/5zjkf8h67dr9 (« Mariages, Mittelwihr, 5Mi320/7, 1863-1872, 77 medias »).

**Accès aux images. [T]**

- La visionneuse appelle une API propriétaire, `/visualizer/api/record/{arkName}/media/{uuid}`.
- Le code contient une configuration hCaptcha et une option `isDownloadEnabled`. Je ne sais pas si ces fonctions sont actives.
- Les mentions légales indiquent qu'un cookie « license » enregistre l'acceptation des conditions de réutilisation, et que sans cette acceptation l'accès aux médias est impossible : https://archives.alsace.eu/mentions-legales/
- Aucun IIIF public n'a été trouvé **[NV]**.

**robots.txt** (https://archives68.alsace.eu/robots.txt) **[T]** : interdit `/private/`, `/oai-pmh` et `/user/`.

**Couverture en ligne. [V]** État civil 1792-1902 (même page que pour le Bas-Rhin).

### 2.5 Particularités des fonds et effet sur la transcription

**Chronologie des langues** (fiche officielle « Jalons historiques et spécificités alsaciennes ») **[V]** : https://archives.alsace.eu/media/1rsouozq/jalons-historiques-et-spécificités-alsaciennes.pdf

| Période | Langue |
|---|---|
| Avant 1793 | Latin (registres catholiques) et allemand (registres protestants, dès le XVIe siècle) |
| 1793-1810 | « Allemand principalement » |
| 1810-1871 | Français |
| 1871-1919 | Allemand |
| 1919-1940 | Français |
| 1940-1944 | Allemand |
| Après 1944 | Français |

Autres points de cette fiche : la confession est mentionnée dans les actes de 1876 à 1919, et les mentions marginales n'apparaissent en Alsace qu'en 1920.

**Écriture de la période 1871-1918. [V]**

- Les actes sont tenus « à l'allemande », sans mentions marginales, et « rédigé[s] en allemand gothique » : https://archives.alsace.eu/informations-pratiques/preparer-sa-visite/precisions-historiques/
- La page « Lire les actes en allemand » présente les écritures Kurrent et Sütterlin, ainsi que la formule fixe du Standesamt (« Vor dem unterzeichneten Standesbeamten erschien heute… ») : https://archives.alsace.eu/votre-recherche/aide-a-la-recherche/boite-a-outils/lire-les-actes/lire-les-actes-en-allemand/
- Une illustration officielle de 1879 montre un **formulaire préimprimé en Fraktur, rempli à la main en Kurrent** : https://archives.alsace.eu/media/rcqhkrip/chercher-dans-les-registres-paroissiaux-et-détat-civil.pdf, p. 7.
- Restent à vérifier **[NV]** : le caractère systématique du formulaire préimprimé, et la date exacte du passage à l'allemand selon les communes (1871-1872 ou 1876).

**Période 1940-1944.** Elle n'est présente en ligne qu'à travers certaines tables décennales du Bas-Rhin. Les actes eux-mêmes s'arrêtent en 1912, 1922 ou 1902 selon les cas.

**Droit local alsacien-mosellan.** Aucune restriction spécifique d'accès à l'état civil n'a été trouvée. Les Archives appliquent le régime national : https://archives.alsace.eu/informations-pratiques/pendant-ma-visite/conditions-de-communicabilite/

**Effet sur la transcription (mon analyse) :**

- **Plusieurs régimes d'écriture.** Il faudra au moins trois modèles ou réglages distincts, plus un quatrième hors pilote :
  - cursive française pour 1810-1870 ;
  - Kurrent manuscrit pour 1793-1810 ;
  - formulaires imprimés en Fraktur avec champs manuscrits en Kurrent pour 1871-1918 ;
  - latin des registres paroissiaux catholiques (hors pilote).
- **Formulaires 1871-1918.** La partie imprimée est fixe et facile à repérer, ce qui aide l'extraction structurée. Les champs manuscrits en Kurrent sont en revanche le point dur : les modèles généralistes et les LLM y sont faibles (voir §3).
- **Lieux.** Les toponymes changent en 1871, 1918-1919, 1940 et 1944. Il faut une table de concordance entre les formes allemandes et françaises et le Code Officiel Géographique.
- **Noms.** Les variantes de graphie sont nombreuses (Schmitt, Schmidt, Schmid, Schmit). La recherche phonétique doit donc gérer l'allemand, par exemple avec la Kölner Phonetik ou Daitch-Mokotoff.
- **Mentions marginales.** Leur absence avant 1920 réduit le risque lié aux mentions sensibles, mais aussi le nombre de liens entre actes.

### 2.6 Recommandation pour l'Alsace

**Bas-Rhin : GO conditionnel, en premier.**

1. Souscrire la licence nominative.
2. Écrire aux Archives d'Alsace pour décrire le projet : téléchargement par lots via IIIF, User-Agent explicite, une requête toutes les 5 s au plus, plafond de 10 Go, suppression des images après traitement. Obtenir un accord écrit.
3. Commencer par 1810-1870 en français, puis passer à 1871-1906 en allemand.

**Haut-Rhin : NO-GO en l'état.** Le protocole d'accès aux images n'est pas documenté. Le cookie d'acceptation et le captcha laissent penser que l'accès automatisé n'est pas prévu. Il faut demander aux Archives un accès par lots, ou un accès IIIF équivalent à celui de Strasbourg, puis réévaluer.

---

## 3. Outils de transcription (HTR)

**Aucun taux d'erreur publié ne porte exactement sur nos fonds**, ni l'état civil parisien de 1860 à 1950, ni les registres du Standesamt alsacien. Les chiffres ci-dessous ne sont pas comparables entre eux, car chacun est mesuré sur un jeu de test différent. Seul l'échantillon de référence du jalon 4 permettra de trancher.

### 3.1 Tableau comparatif

| Outil | Coût (source) | Qualité publiée (source) | Auto-hébergement | Limites |
|---|---|---|---|---|
| **Transkribus** (READ-COOP) | 1 crédit par page pour la HTR manuscrite, 1 crédit de plus pour l'extraction de champs. L'API consomme deux fois moins de crédits. Offres Organisation : 6 490 €/an HT pour 75 000 crédits, 11 990 €/an pour 200 000. [plans](https://www.transkribus.org/plans), [organisation](https://www.transkribus.org/organisation), [crédits](https://help.transkribus.org/credit-system) | Modèle German Kurrent : CER de 5,4 %. Modèle French Model 1 : 7,8 %. Ces chiffres sont mesurés sur la validation interne. [Kurrent](https://www.transkribus.org/models/german-kurrent-and-sutterlin-17th-20th-century), [français](https://www.transkribus.org/models/french-general-model) | Offre sur site, prix non publié | Par ses CGU (§ 6.2.2), l'utilisateur concède à READ-COOP une licence sur le contenu « for … improving our Products » ([CGU](https://legal.transkribus.org/terms)). L'API pour les champs et les tables est annoncée « upcoming ». Un modèle « État civil français » est annoncé, sans identifiant ni CER publié. |
| **Kraken + eScriptorium** | Logiciels gratuits (Apache 2.0 et MIT). Coût d'infrastructure GPU non chiffré. [kraken.re](https://kraken.re/main/index.html) | McCATMuS : précision de 78,7 % sur le manuscrit, donc insuffisant sans affinage. [Zenodo](https://zenodo.org/records/13788177) | Oui | Aucun modèle Kraken pour le Kurrent du XIXe siècle n'a été trouvé. Un affinage est obligatoire. |
| **Teklia** (Arkindex, PyLaia, DAN) | Édition Community gratuite sous AGPL. Licences payantes de 1 500 à 4 000 €/mois, services sur devis. [arkindex](https://www.teklia.com/en/arkindex) | Socface : CER de 14,47 % et F1 de 0,85 sur les entités ([arXiv](https://arxiv.org/html/2404.18706v2)). BALSAC (registres paroissiaux) : CER de 6,29 % ([arXiv](https://ar5iv.labs.arxiv.org/html/2304.14044)) | Oui (PyLaia sous licence MIT) | L'AGPL impose de publier les sources du projet si l'on n'achète pas de licence commerciale. |
| **TrOCR** (Hugging Face) | Gratuit (MIT) | Kurrent du XIXe : CER de 2,66 % en test, ligne par ligne ([dh-unibe](https://huggingface.co/dh-unibe/trocr-kurrent)). Français : 9,42 % ([agomberto](https://huggingface.co/agomberto/trocr-large-handwritten-fr)) | Oui | Traite une ligne à la fois, donc il faut une segmentation en amont. Les deux modèles sont déclarés peu testés. |
| **OCR cloud** (Google, Azure, AWS) | Environ 1,50 $ pour 1 000 pages. [Google](https://cloud.google.com/document-ai/pricing), [AWS](https://aws.amazon.com/textract/pricing/) | Azure Layout : CER de 49,1 % sur le manuscrit et 70,4 % sur l'allemand ([METATR, arXiv](https://arxiv.org/html/2605.26712)). Textract ne lit le manuscrit qu'en anglais ([FAQ](https://aws.amazon.com/textract/faqs/)) | Non | **À écarter** : trop faibles sur les écritures anciennes. |
| **LLM multimodaux** (Claude, Gemini, GPT) | Voir §3.2. [Claude](https://platform.claude.com/docs/en/about-claude/pricing), [Gemini](https://aistudio.google.com/docs/pricing), [OpenAI](https://developers.openai.com/api/docs/pricing) | METATR, sur le manuscrit : Gemini 3 Pro 28,5 %, Claude Opus 4.5 31,2 %. En français, 6,2 % et 14,1 %. En allemand ancien, 33,9 % et 53,6 % ([arXiv](https://arxiv.org/html/2605.26712)) | Non | Pas de score de confiance natif. Hallucinations plausibles. Aucune évaluation publiée sur le Kurrent du XIXe siècle. |

### 3.2 Ordre de grandeur pour 100 000 pages

Seuls les prix sont sourcés. Les volumes en tokens des LLM sont des hypothèses.

| Option | Calcul | Total |
|---|---|---|
| Transkribus, HTR seule par l'API | 50 000 crédits, couverts par l'offre Epoch | **6 490 € HT** (cumul des remises non confirmé) |
| Transkribus, HTR et champs dans l'application | 200 000 crédits, couverts par l'offre Era | **11 990 € HT** |
| Claude Sonnet 5.5, en lot | Environ 5 284 tokens en entrée (image plafonnée à 4 784, plus 500 de consigne) et 2 000 en sortie (hypothèse) | **≈ 1 530 $** |
| Claude Opus 5.5, en lot | Mêmes hypothèses | **≈ 3 060 $** |
| Gemini 3.1 Pro Preview, en lot | Image de 1 120 tokens, plus 500 de consigne ; 2 000 en sortie | **≈ 1 362 $** |
| Auto-hébergé (Kraken, PyLaia, TrOCR) | Logiciel gratuit, GPU non chiffré. Socface a traité 450 000 images en moins de 8 jours sur des GPU V100. | **Non chiffré** |

Le prix affiché pour Claude Haiku 5.5 (0,10 $ en entrée et 0,50 $ en sortie par million de tokens, en tarif standard) donnerait environ 76 $ pour 100 000 pages. Il est atypique : **à reconfirmer sur la page tarifs avant toute décision.**

### 3.3 Orientation pour le jalon 3

Aucun choix de moteur ne sera fait à ce stade, comme tu l'as demandé. Ma proposition : construire au jalon 3 un banc d'essai sur l'échantillon de référence du jalon 4, avec trois candidats.

1. **Transkribus**, avec les modèles French et German Kurrent. C'est la meilleure base publiée pour le Kurrent, avec un score de confiance par ligne.
2. **Une chaîne auto-hébergée** : Kraken ou PyLaia pour la segmentation, TrOCR affiné pour la reconnaissance. Elle est gratuite, mais demande un GPU et un travail d'affinage.
3. **Un LLM multimodal**. Il est sans doute compétitif sur la période française, faible sur le Kurrent, et il faut lui construire un score de confiance (par exemple en le confrontant à une sortie HTR).

Une variante hybride est probable : une HTR spécialisée produit le texte et le score par ligne, puis un LLM extrait les champs depuis le **texte seul**, ce qui est peu coûteux. Le banc d'essai dira si elle tient.

**Vérité terrain publique utile pour l'affinage :**

- Tables décennales : [GenAuto TD](https://github.com/jpmjpmjpm/genauto-td-htr), CC BY 4.0.
- Mariages de Paris : [M-POPP](https://zenodo.org/records/10980636), CC BY 4.0.
- Kurrent du XIXe siècle, jeu Gantner : [Zenodo](https://zenodo.org/records/17252677), en majorité sous CC BY 4.0, certaines parties sous licence NC (non commerciale) à exclure.

---

## 4. Stack du site interne

**Écartés d'emblée :**

- **Meilisearch et Typesense** : ils tolèrent les fautes de frappe mais n'ont **pas de phonétique native**.
  - Meilisearch : https://www.meilisearch.com/docs/learn/relevancy/typo_tolerance_settings
  - Typesense : https://typesense.org/docs/latest/api/search.html
- **Tailscale gratuit** : réservé à un usage « non-commercial » (https://tailscale.com/pricing).

### Option A : PostgreSQL seul, sur un serveur hébergé en France (recommandée)

**Composants :**

- **Hébergement.** Un VPS chez un hébergeur français, en France.
  - Scaleway, région fr-par : DEV1-S à environ 6,55 €/mois, d'après l'API publique du catalogue (https://api.scaleway.com/product-catalog/v2alpha1/public-catalog/products).
  - OVHcloud : VPS-2 ou VPS-3, entre 7,21 et 19,99 € HT/mois selon les sources. Les deux sources d'OVH se contredisent : https://www.ovhcloud.com/fr/vps/ et https://blog.ovhcloud.com/en/posts/pricing-evolution-of-public-cloud-bare-metal-and-vps-at-ovhcloud/
  - En option, une base managée Scaleway DB-DEV-S à environ 11,39 €/mois, plus le stockage.
- **Base.** PostgreSQL 16 ou plus.
  - `fuzzystrmatch` : Daitch-Mokotoff depuis la version 16 (https://www.postgresql.org/docs/16/release-16.html) et Levenshtein. La documentation précise que soundex et metaphone fonctionnent mal en UTF-8 : https://www.postgresql.org/docs/current/fuzzystrmatch.html
  - `pg_trgm` : similarité par trigrammes, avec index GIN ou GiST. https://www.postgresql.org/docs/current/pgtrgm.html
  - `unaccent`. https://www.postgresql.org/docs/current/unaccent.html
- **Phonétique.** Des clés sont calculées en Python à l'ingestion, dans la couche silver déjà prévue :
  - Kölner Phonetik pour l'allemand (bibliothèque `cologne-phonetics`, MIT) ;
  - phonex ou soundex2 pour le français ;
  - Daitch-Mokotoff directement dans PostgreSQL.
  - Chaque dépendance ajoutée sera soumise à ton accord.
- **Application.** Une API FastAPI, déjà prévue dans le README, et un front TypeScript léger.
- **Accès.** Caddy (HTTPS automatique) avec Authelia : authentification en « forward auth », double facteur WebAuthn ou TOTP, fichier d'utilisateurs et SQLite (Apache-2.0, https://github.com/authelia/authelia). On peut ajouter une restriction d'accès par IP ou par VPN.
- **Sauvegarde.** `pg_dump` chiffré vers un stockage objet distinct.

**Avantages :**

- Un seul système à sécuriser et à sauvegarder.
- Les contraintes du jalon 1 (clés étrangères, `CHECK`, `NOT NULL` sur le lien de source) et le circuit de relecture transactionnel du jalon 4 sont natifs.
- Coût d'environ 10 à 30 €/mois.
- Hébergeur français, donc pas de transfert hors de l'Union européenne.

**Risques :**

- Beider-Morse n'existe pas dans PostgreSQL. Le seul module Python trouvé, `abydos`, est sous GPLv3 et n'est plus maintenu depuis 2020.
- La performance des trigrammes sur des dizaines de millions de mentions reste à mesurer au jalon 8.
- Le classement par pertinence est plus rudimentaire que dans un moteur dédié.

### Option B : PostgreSQL et OpenSearch

**Composants :**

- PostgreSQL reste la base de référence : contraintes, relecture, liens entre personnes.
- OpenSearch (Apache 2.0) sert d'index de recherche, avec deux greffons :
  - `analysis-phonetic` : Beider-Morse avec les langues `french` et `german`, Kölner Phonetik, Daitch-Mokotoff, et l'option `replace=false` pour conserver le terme d'origine. https://docs.opensearch.org/latest/analyzers/token-filters/phonetic/
  - `analysis-icu` : pliage des accents et des ligatures. https://docs.opensearch.org/latest/analyzers/token-filters/icu-folding/
- Hébergement : un serveur plus gros, par exemple OVHcloud VPS-4 (24 Go) à partir de 19,96 € HT/mois, ou Hetzner CPX32 à 35,99 €/mois (Allemagne).
- Les besoins réels en mémoire d'OpenSearch n'ont pas été vérifiés **[NV]**.

**Avantages :**

- La meilleure couverture phonétique native pour le français et l'allemand, Beider-Morse compris.
- Pertinence, facettes et surlignage prêts à l'emploi.

**Risques :**

- Deux systèmes à synchroniser, à sécuriser et à sauvegarder.
- Un moteur JVM gourmand en mémoire.
- Une exploitation nettement plus lourde pour un seul utilisateur.
- Une synchronisation à écrire entre la base et l'index : c'est une abstraction de plus, prématurée à ce stade.

### Recommandation

**Option A.** Elle couvre le besoin au démarrage avec un seul système, et les contraintes de traçabilité sont garanties par la base elle-même. On passe à l'option B seulement si les mesures du jalon 8 montrent un rappel phonétique ou une performance insuffisants. Les tables PostgreSQL restent la référence dans les deux cas, donc la migration ne remet rien en cause.

**Écart avec le dépôt actuel.** Le README prévoit une couche gold dans DuckDB et un fonctionnement « entièrement en local ». L'option A remplace DuckDB par PostgreSQL pour la base servie au site, parce qu'il faut des écritures concurrentes (relecture, validation des liens), des contraintes et une authentification. Le modèle à un seul écrivain de DuckDB n'a pas été revérifié pour ce rapport **[NV]**. On peut garder Parquet et DuckDB pour les couches bronze et silver et pour l'analyse de qualité.

---

## 5. Données personnelles et règle des 120 ans

**Délibération CNIL n° 2010-460 du 9 décembre 2010. [V]**

- Elle vise les **réutilisateurs**, y compris les sociétés de généalogie : https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000023492921
- Elle recommande de rendre impossible l'indexation par les moteurs de recherche des personnes nées depuis moins de 120 ans.
- Elle juge qu'un accès restreint « ne peut constituer, par principe, une garantie suffisante ». La phrase figure dans le passage sur l'indexation : une base privée cherchable par nom n'est donc pas dispensée de précautions.
- Elle exclut la réutilisation commerciale des données sensibles, **y compris pour des personnes décédées**, dès lors que leur divulgation peut porter préjudice aux ayants droit. Elle exclut les données d'infractions et de condamnations sans cette condition.
- Elle demande d'occulter certaines mentions marginales : reconnaissance d'enfant naturel, adoption, révocation d'adoption, francisation, changement de sexe, « mort en déportation ». Cela vaut aussi pour les personnes décédées, sous la même condition de préjudice.
- Elle prévoit un droit de suppression sans condition pour les personnes vivantes.

**Autorisation unique AU-029 (délibération 2012-113). [V]**

- Elle s'adresse aux services d'archives : https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000025753449
- Selon la CNIL, les autorisations uniques « n'ont plus de valeur juridique à compter du 25 mai 2018 » : https://cnil.fr/fr/les-cadres-de-reference/anciennes-normes?page=6

- Elle distingue la **mise en ligne** des actes et leur **indexation nominative** par l'outil de recherche interne du service, dont les délais sont plus longs : 120 ans pour les naissances, 100 ans pour les mariages, 75 ans pour les décès, 120 ans pour les autres archives (fiche CNIL, lue le 29/12/2026) **[V]** : https://www.cnil.fr/fr/archives-publiques-sur-internet-quelles-sont-les-donnees-personnelles-concernees

**Aucun texte de loi ni de règlement lu n'impose aux réutilisateurs une règle générale de 120 ans.** Elle relève de la recommandation de la CNIL. C'est la justification documentée du réglage par défaut que tu as demandé.

**Personnes décédées.** Les droits prévus par la loi Informatique et libertés s'éteignent au décès (article 84), sous réserve des directives post mortem (article 85). Cela ne lève pas les exclusions de la délibération 2010-460 ci-dessus : https://www.legifrance.gouv.fr/codes/section_lc/JORFTEXT000000886460/LEGISCTA000037805115/

**Conséquences pour la conception (à arrêter au jalon 1) :**

- **Seuil configurable.** *(Remplacé par des délais par type d'acte, voir §10.)* Avec le seuil par défaut de 120 ans, en 2026 :
  - seuls les actes de **1906 ou avant** sont affichables si le critère est la date de l'acte ;
  - si le critère est la date de naissance de chaque personne citée, un acte de 1906 peut encore citer un enfant né en 1906, qui atteint tout juste le seuil.
  - **Ma proposition** : appliquer le seuil à la date de naissance connue ou estimée de chaque mention, et se replier sur la date de l'acte quand elle est inconnue.
- **Mentions marginales.** *(Exclusion abandonnée le 30/12/2026 : actes conservés tels quels, voir §10.)*
- **Usage professionnel.** L'exemption « strictement personnelle ou domestique » (RGPD, article 2.2 c) ne semble pas applicable. Il faudra donc :
  - un registre des traitements ;
  - une base légale ;
  - une analyse d'impact : nécessité incertaine pour une base privée non diffusée.
  
  Le registre et la base légale sont précisés au §7.

---

## 6. Points relevés dans le projet

1. **Skill d'arbre généalogique introuvable.** Le brief cite `[NOM_DU_SKILL]` sans le remplacer par un nom. Aucun skill de ce type n'existe dans ce dépôt ni dans les skills installés. Le seul candidat trouvé est le projet voisin `~/doudoumil` : son skill `nouvel-ordinateur` sert à l'installer, et ce projet génère un arbre via `generer_arbre.py` à partir d'un export GEDCOM. **Il me faut le nom ou le chemin exact du skill avant le jalon 7.**
2. **Nom du projet.** Le brief parle d'« archives-index », alors que le dépôt s'appelle `doudoumil-search` et que son modèle pivot porte déjà les sources INSEE décès et Socface. Je suppose que le pipeline d'archives s'ajoute à ce dépôt. À confirmer.

---

## 7. Questions juridiques : réponses au 29/12/2026

Le cadre national et les fiches de 43 départements sont dans `cadre-juridique-par-departement.docx` (18/11/2026), qui a lu sur Légifrance plusieurs articles cités ici. Les délais d'affichage de sa section 2.5 sont remplacés par ceux du §10.

Cadre retenu : la base est privée, conservée sur disque et utilisée par une seule personne. Seuls les arbres généalogiques sont vendus. Ces réponses ne remplacent pas l'avis d'un avocat.

Légifrance et EUR-Lex refusent les accès automatisés, et les sites des Archives d'Alsace n'étaient pas accessibles. Les points qui en dépendent sont marqués **[S]** ou **[NV]**.

1. **Exemption domestique : non.** Elle est réservée à une activité « strictement personnelle ou domestique » (RGPD, art. 2.2 c) **[V]**.
   - Registre des traitements : obligatoire, car le traitement n'est pas occasionnel (art. 30.5) **[V]**. Une réforme européenne relevant le seuil est en cours, publication non confirmée **[S]**.
   - Base légale : intérêt légitime, « presque toujours » admis pour des données en open data selon la CNIL (https://www.cnil.fr/sites/default/files/2024-06/recommandations_reutilisateurs_donnees_publiees_sur_internet.pdf) **[V]**. La mise en balance est à écrire.
   - Information : exception d'effort disproportionné (art. 14.5 b), à condition de rendre une information générale publique **[V]**.
   - Analyse d'impact : **incertain**.
2. **Délibération CNIL 2010-460 : non contraignante, mais à suivre.** Antérieure au RGPD, elle est toujours diffusée par la CNIL **[V]**. Elle vise les bases commerciales et les index nominatifs, et considère comme potentiellement vivante toute personne née depuis moins de 120 ans.
3. **Mentions marginales et données sensibles : exclusion recommandée par la CNIL**, y compris pour des personnes décédées si leur divulgation peut nuire aux ayants droit (§5) **[V]**. La fiche AU-029 fixe 150 ans pour l'occultation des données sensibles en ligne **[V]**. La religion mentionnée dans les actes alsaciens de 1876 à 1919 est donc concernée. **Décision du 30/12/2026 : tout est conservé tel quel dans la base privée (§10).**
4. **Paris, à partir de 1860 : usage professionnel possible** sous Licence Ouverte (page « Réutilisation » et délibération 2018 DAC 8G) **[V]**.
   - CGU contradictoires : confirmation écrite à demander.
   - Téléchargement automatisé sous 10 000 vues : **incertain**. La page parle de documents « téléchargeables à l'unité » ; robots.txt ne l'interdit pas.
   - Déclaration : demandée en cas de diffusion ou de publication, donc a priori pas pour la base privée. À clarifier pour un arbre remis à un client.
5. **Paris, exclusivité FamilySearch : fonds exclus de la réutilisation** (§1.2) **[V]**. Durée, terme et sort des fichiers alphabétiques inconnus : la convention est à demander.
6. **Alsace, moissonnage : possible sous conditions.** IIIF public, une requête toutes les 5 s, licence souscrite et accord écrit demandé avant de commencer.
   - Contourner Anubis ou un captcha : **non**. Risque pénal (code pénal, art. 323-1) **[NV]**, et la CNIL demande d'exclure les sites qui s'opposent au moissonnage par robots.txt ou CAPTCHA (https://www.cnil.fr/fr/focus-interet-legitime-collecte-par-moissonnage) **[V]**.
   - Une collectivité ne peut pas opposer son droit de producteur de base de données à la réutilisation (Conseil d'État, 8/02/2017, n° 389806, arrêt annulé et renvoyé à la CAA de Bordeaux) **[V]**.
7. **Moteur de transcription tiers : sans objet**, la transcription restant locale (§10).
8. **Mention de source : possible sans conserver l'image.** La Licence Ouverte 2.0 autorise les informations dérivées et exige la source et la date de mise à jour (https://github.com/etalab/licence-ouverte/blob/master/LO.md) **[V]**. Signaler que la transcription est automatique et non vérifiée. La mention doit figurer dans l'arbre remis au client.
9. **Ouverture au public : non prévue.** À réexaminer entièrement si le projet change.

**Autres départements.** Licence, redevance, accès technique et fonds exclus sont à vérifier un par un avant toute collecte, en partant de `cadre-juridique-par-departement.docx`. Certains prévoient une redevance pour l'usage commercial, par exemple le Lot-et-Garonne au-delà de 5 000 images **[S]**.

**Restent à confirmer :** article L.326-1 du CRPA sur les sanctions (l'article L.324-2 sur les redevances a été lu le 18/11/2026), article 323-1 du code pénal, nécessité d'une analyse d'impact.

---

## 8. Points non vérifiés

- **Paris.** Durée de l'exclusivité FamilySearch et numéro de la délibération de 2017. Existence d'un IIIF public et de permaliens par vue. Statut des fichiers reconstitués. Divergences entre pages officielles sur les bornes chronologiques et sur le nombre d'actes reconstitués.
- **Haut-Rhin.** Protocole d'accès aux images (IIIF ou non), captcha actif ou non, téléchargement autorisé ou non.
- **Alsace.** Date exacte du passage à l'allemand selon les communes. Caractère systématique des formulaires préimprimés entre 1871 et 1918. Détail des tarifs 2026.
- **Volumes et formats.** Nombre total de vues par territoire. Poids moyen d'une image, donc nombre d'images par lot de 10 Go.
- **Transcription.** CER réels sur nos fonds. Prix de Transkribus sur site. Cumul des remises Transkribus. Prix de Claude Haiku 5.5 à reconfirmer. Volume réel de tokens en sortie. Besoins en GPU d'une chaîne auto-hébergée.
- **Hébergement.** Prix OVH (deux sources contradictoires). Besoins en mémoire d'OpenSearch. Modèle de concurrence de DuckDB.
- **Juridique.** Points listés à la fin du §7. Issue de l'affaire NotreFamille c/ Vienne après renvoi : seule la décision du Conseil d'État du 8/02/2017, n° 389806, est vérifiée (https://www.conseil-etat.fr/fr/arianeweb/CE/decision/2017-02-08/389806). Numéros des arrêts de la CAA de Lyon dans l'affaire du Cantal.

---

## 9. Volume des actes en France (complément du 17/11/2026)

Deux méthodes indépendantes ont été croisées :

- **séries démographiques** : naissances, mariages et décès additionnés année par année à partir des fichiers de l'INSEE et de la Statistique générale de la France ;
- **statistiques de numérisation** : chiffres du SIAF et volumes déclarés par les acteurs de l'indexation.

Le territoire est la France métropolitaine dans ses frontières de l'époque.

### 9.1 Actes produits et conservés

| Période et type | Nombre d'actes | Sources | Fiabilité |
|---|---|---|---|
| Registres paroissiaux 1670-1791 (actes conservés) | Baptêmes 89,6 à 94,3 M ; mariages 17,7 à 20,0 M ; sépultures 82,5 à 87,2 M. **Total ≈ 190 à 200 M** | Taux de natalité et de mortalité et taux de couverture des registres : L. Henry, « L'enquête de l'INED sur la population de la France avant 1800 », JSSP 1978, https://www.numdam.org/item/JSFS_1978__119_3_229_0.pdf | **Ordre de grandeur.** La série annuelle de Blayo (1975, *Population*) n'a pas pu être lue. Le taux de nuptialité est extrapolé à partir de 1800-1810. |
| État civil 1792-1859 | Naissances 63 784 229 ; mariages 16 743 158 ; décès 54 817 121. **Total ≈ 135 M** | 1806-1859 : INSEE POP1 et MAR1 (https://www.insee.fr/fr/statistiques/fichier/8999013/1_Pop_annu_compo_evol.xlsx, https://www.insee.fr/fr/statistiques/fichier/8999021/1_Mariages_tnup.xlsx). 1800-1805 : SGF (https://www.numdam.org/item/JSFS_1871-1872__12-13__221_0.pdf) | Vérifié depuis 1800. Les années 1792-1799 sont interpolées sur la moyenne de 1800-1804. |
| État civil 1860-1906 | Naissances 43 146 613 ; mariages 13 757 425 ; décès 39 764 818. **Total ≈ 97 M** | INSEE POP1 et MAR1. Mariages de 1870-1871 : SGF (https://www.insee.fr/fr/statistiques/fichier/2659665/mvtpop_T114_I.xls, https://www.insee.fr/fr/statistiques/fichier/2659665/mvtpop_T115.xls) | Vérifié. |
| État civil après 1906 | Naissances 1907-1925 : 13 457 868 ; mariages 1907-1950 : 13 931 694 ; décès 1907-1990 : 51 784 085. **Total ≈ 79 M** | INSEE POP1 et MAR1 | Vérifié. Une grande partie n'est pas en ligne : les dates limites varient selon les départements. |
| Recensements 1836-1936, en lignes individuelles | Somme des populations des 20 recensements : **≈ 753 M** (calcul) | 1836-1866 : https://www.insee.fr/fr/statistiques/fichier/2653233/REC_T01.xls. 1872-1936 : https://www.insee.fr/fr/statistiques/fichier/2118512/rp99pipe_r1.xls | Population vérifiée. Les listes conservées sont estimées à 400 à 700 M d'enregistrements selon Teklia (http://www.teklia.com/en/socface) et l'ANR (https://anr.fr/Projet-ANR-21-CE38-0013). |

**Total : environ 500 M d'actes** d'état civil et de registres paroissiaux, **plus 400 à 700 M de lignes de recensement.**

**Corrections à appliquer :**

- **Paris.** Environ 8 M d'actes antérieurs à 1860 ont été détruits en 1871, et environ 3 M seulement ont été reconstitués (§1.3), soit environ 5 M de moins.
- **Territoires absents des séries nationales.** L'Alsace-Moselle de 1869 à 1900, ainsi que la Savoie et Nice avant 1860, ne figurent pas dans les séries, alors que leurs actes existent aux archives. Cela représente environ 4 M d'actes de plus (estimation non vérifiée).
- **Morts militaires de 1914-1918** (environ 1,3 M). Ils sont exclus des séries de l'INSEE ; leur transcription à l'état civil du domicile n'a pas été vérifiée.
- **Avant 1670.** La couverture est faible : 31 % des années entre 1600 et 1667, moins de 10 % avant 1600 (Henry 1978).
- **Règle des 120 ans.** Avec un seuil unique de 120 ans, l'état civil affichable s'arrête vers 1906 (les délais du §10 vont plus loin pour les mariages et les décès). Cela représente environ 340 M d'actes, registres paroissiaux compris.

### 9.2 Recoupement par la numérisation

- **Archives départementales.** Environ 593 M de vues ont été numérisées en cumul, tous fonds confondus, selon les données ouvertes 2025 du SIAF : https://static.data.gouv.fr/resources/activite-des-services-darchives-en-france/20260803-095704/20260729-donnees-ea-ra-dataculture.xlsx. Pour l'ensemble des services d'archives, la fiche 2022 donne 470 M de documents en ligne : https://www.culture.gouv.fr/fr/Media/medias-creation-rapide/chiffres-cles-2024_deps_archives_fiche.pdf
- **Actes par page.** Filae déclare « plus de 100 millions de pages d'état-civil contenant 200 millions d'actes », soit environ 2 actes par page (source commerciale) : https://www.filae.com/ressources/etat-civil-numerise-dou-viennent-les-donnees/
  - Ce chiffre est cohérent avec les 232 M d'actes produits entre 1792 et 1906 selon les séries démographiques.
  - Avec ce ratio, 500 M d'actes représentent environ 250 M de pages, soit autour de 40 % des vues numérisées des archives départementales (calcul).
- **Recensements.** Socface compte 291 M de notices en ligne sur FranceArchives au 17/03/2026, selon une source secondaire : https://www.rfgenealogie.com/infos/socface-291-millions-d-ancetres-a-portee-de-clic

### 9.3 Conséquence sur le stockage local

Ce sont mes hypothèses : de 5 à 10 Go par million d'actes, index compris.

| Périmètre | Volume estimé |
|---|---|
| France entière, état civil et registres paroissiaux | ≈ 2,5 à 5 To |
| France entière, recensements | ≈ 0,5 à 1,5 To de plus |
| Pilotes Paris et Alsace | Quelques dizaines à une centaine de Go |

Ces hypothèses seront remplacées par une mesure réelle dès le premier lot.

---

## 10. Décisions prises après le rapport

- **17/11/2026 : tout reste en local**, c'est-à-dire la base, le site et la transcription. Cela modifie le rapport sur deux points :
  - **Stack (§4).** L'option A s'applique sur la machine de l'utilisateur : PostgreSQL dans Docker, site accessible uniquement sur la machine, sauvegardes chiffrées sur disque externe, accès distant éventuel par VPN auto-hébergé. L'hébergement distant, les bases managées et Cloudflare Access sont abandonnés.
  - **Transcription (§3.3).** Seule la chaîne auto-hébergée (Kraken, PyLaia ou TrOCR) reste candidate. Transkribus et les API LLM sont abandonnés. Le matériel disponible est une NVIDIA RTX 3060 Ti avec 8 Go de mémoire vidéo.
- **Objectif confirmé.** Le moteur de recherche interne, du type de Filae, porte uniquement sur les archives indexées par le pipeline. Chaque résultat garde le lien web vers sa source officielle.
- **29/12/2026 : délais par type d'acte.** Ils remplacent le seuil unique de 120 ans du brief et la grille du 17/11/2026 (100, 75, 25 et 100 ans). Cette grille reprenait les délais de *mise en ligne* de l'AU-029, alors que la base est un *index nominatif*, pour lequel la CNIL retient des délais plus longs. Par défaut, un acte n'est affiché que si son ancienneté atteint le délai de son type. Les délais restent configurables, et le filtre sera appliqué au jalon 6.

  | Type d'acte | Ancien délai | Délai par défaut | Dernière année affichable en 2026 |
  |---|---|---|---|
  | Naissance, baptême | 100 ans | **120 ans** | 1906 |
  | Mariage | 75 ans | **100 ans** | 1926 |
  | Décès, sépulture | 25 ans | **75 ans** | 1951 |
  | Recensement | 100 ans | **120 ans** | 1906 |

  - **Fondement :** délais d'indexation nominative de l'AU-029 (délibération CNIL 2012-113), d'après la fiche de la CNIL citée au §5. Ils courent à compter de la clôture du registre, ou de la date du document pour le recensement, classé dans les « autres archives publiques ».
  - **Portée :** l'AU-029 s'adressait aux services d'archives et n'a plus de valeur juridique depuis le 25/05/2018. Ces délais sont un choix de prudence, pas une obligation.
- **30/12/2026 : actes conservés tels quels, avec toutes leurs données.** Les registres paroissiaux restent dans le périmètre. Chaque acte est transcrit en entier dans la base privée, y compris la religion, les mentions marginales et les autres données sensibles : ni filtre, ni masquage. Les délais par type d'acte ci-dessus restent appliqués.
  - **Écart assumé :** la délibération CNIL 2010-460, non contraignante, recommande d'occulter ces données avant une réutilisation commerciale (§5).
  - **Limite :** pour une personne encore vivante, les articles 9 et 10 du RGPD (données sensibles, condamnations) restent obligatoires. Les délais écartent presque tous ces cas, mais pas les personnes vivantes citées dans l'acte d'un tiers.
  - **Arbre vendu :** le contenu repris dans un arbre se décide au cas par cas ; c'est là que ces données sortent de la base privée.
