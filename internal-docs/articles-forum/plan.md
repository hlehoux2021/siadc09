# Série d'articles community.jeedom.com - plan

> Interne, non déployé sur le Market. Plan à 2 niveaux. `[?]` = information à fournir par l'auteur. Les citations `>` sont le texte de l'auteur **mot pour mot** (source complète : [verbatim-auteur.md](verbatim-auteur.md)) ; elles sont la matière de départ pour rédiger.

## TLDR

Récit à la première personne d'un utilisateur Jeedom (depuis 2017, ingénieur informatique) qui protège une maison de campagne vide toute la semaine, cambriolée deux fois. Il veut qu'un vrai télésurveilleur voie des images quand ça arrive. Neuf articles, un par étape, jusqu'à un scénario d'intrusion complet. Le plugin siaDC09 est la pièce manquante annoncée dès l'article 1.

## Décisions de cadrage

| Sujet | Choix |
|---|---|
| Public | Utilisateur Jeedom qui a (ou peut avoir) des caméras ; objectif : lui donner envie d'essayer le plugin |
| Point de vue | Utilisateur, pas programmeur. Pas d'IA, pas d'epics, rien d'`internal-docs` dans le texte |
| Structure | Étapes logiques reconstruites (détours racontés mais condensés) ; réflexion démarrée en février 2026 |
| Le chat | Présent au début seulement (articles 1 et 4) ; pas de fil rouge ; chute à l'article 9 |
| Plugin Alarm | Capteurs + Alarm dans un seul article ; pas un tuto : spécificités de l'usage, remerciements à Loïc et à Jeedom |
| Point culminant | Scénario d'intrusion simulé complet : alarme, clip, direct des 6 caméras chez l'opérateur |
| Rôle du plugin | Annoncé dès le début comme le but : la brique manquante |
| Obstacles = tension | Fausses détections Frigate ; exposer sans s'exposer ; trouver un télésurveilleur qui joue le jeu |
| Niveau de détail | Récit + mini-résumé de config (5-10 lignes clés, captures) |
| Télésurveilleurs | Nommer maday.fr et cors-online seulement après leur accord (l'auteur le demande) |
| Format | Markdown forum, 2-3 écrans, un article par étape, rédigés au fil de l'eau |
| Chapitres détaillés | Quand un sujet est trop dense pour l'article, on le prépare à part (stockage, go2rtc, enregistrements...) et l'auteur le poste plus tard dans le fil de discussion de l'article |

## Titres et préambule

| Élément | Choix |
|---|---|
| Titre de série | **Une Télésurveillance pour mon Jeedom** |
| Format de titre | `Une Télésurveillance pour mon Jeedom (x/9) : titre de l'article` ; pas de préfixe « REX : » dans le titre (étiquette du forum éventuellement) |
| Préambule | Court, **au début de chaque article** : retour d'expérience, présentation du plugin *Télésurveillance SIA DC-09*, sommaire cliquable des 9 épisodes |
| Paragraphe de fin | **Toujours le même, à la fin de chaque article** : rappel des infos sur le plugin *Télésurveillance SIA DC-09* (ce qu'il fait, où le trouver) et appel à l'action (l'essayer, donner son avis, devenir testeur) ; texte exact `[?]` à fixer une fois |
| Promotion du plugin | Paragraphe de fin dans chaque article ; dans le corps : teaser discret aux articles 2 à 5, montée à l'article 6, appel détaillé à l'article 9 |

Titres d'épisode, **les 9 sont validés** : 
1 **Ils sont restés sept minutes** (validé) ; 
2 **Première ligne de défense** (validé) ; 
3 **Des yeux pour la nuit** (validé) ; 
4 **Frigate, chef d'orchestre** (validé) ; 
5 **Montrer sans s'exposer** (validé) ; 
6 **Le plugin, enfin** (validé ; article assez court sur le plugin) ; 
7 **Qui va surveiller ?** (validé) ; 
8 **La levée de doute** (validé) ; 
9 **Le chat peut dormir** (validé).

Brouillon d'orientation du préambule (ton et longueur seulement) : « Je raconte ici comment j'ai relié Jeedom à une vraie télésurveillance pour ma maison de campagne : détecteurs, caméras, Frigate, puis des télésurveilleurs professionnels qui voient mes images en cas d'intrusion. C'est un retour d'expérience, avec ses détours et ses échecs. Il m'a conduit à écrire le plugin Télésurveillance SIA DC-09, que je vous invite à essayer. Les épisodes : (liste avec liens). »

### Brouillons à valider : préambule et paragraphe de fin

Préambule (en tête de chaque article) :

> **Une Télésurveillance pour mon Jeedom** est un retour d'expérience en 9 épisodes. J'ai une maison de campagne, vide toute la semaine et cambriolée deux fois. Je raconte comment j'ai relié mon Jeedom à de vrais télésurveilleurs : capteurs, caméras, Frigate, puis le plugin **Télésurveillance SIA DC-09** que j'ai créé pour faire le lien. Avec les détours et les échecs.
>
> Les épisodes : (1) Ils sont restés sept minutes · (2) Première ligne de défense · (3) Des yeux pour la nuit · (4) Frigate, chef d'orchestre · (5) Montrer sans s'exposer · (6) Le plugin, enfin · (7) Qui va surveiller ? · (8) La levée de doute · (9) Le chat peut dormir *(liste avec liens)*

Paragraphe de fin (identique partout) :

> **Le plugin Télésurveillance SIA DC-09** transmet les alarmes de votre plugin Alarme Jeedom à une centrale de télésurveillance, avec un protocole normalisé que tous les télésurveilleurs connaissent. Il attend l'accusé de réception, vous prévient si l'envoi échoue, et envoie en continu des signaux de supervision pour que la centrale sache que le lien est vivant.
>
> Il est en bêta : **essayez-le, dites-moi ce qui ne marche pas, ou devenez testeur.** Documentation : https://hlehoux2021.github.io/siadc09/fr_FR/ · Installation : `[?]` lien Market ou procédure bêta · Vos retours : en réponse sous cet article.

À trancher : « que j'ai créé » ou « que j'ai fini par écrire » ; lien d'installation (Market bêta ou procédure) ; longueur du paragraphe de fin (version courte : 2 phrases plus le lien).

## Plan

### 1. Ils sont restés sept minutes
- Accroche : la maison de campagne, vide en semaine, le chat des champs
- Les deux cambriolages ; Jeedom donne l'heure d'arrivée et de départ : 7 minutes
- Pourquoi la sirène ne suffit pas quand on est loin
- L'idée : quelqu'un doit pouvoir regarder pour moi (télésurveillance)
- La promesse : le scénario d'intrusion complet ; le plugin manquant ; sommaire

> Pour ma maison de campagne où je ne vais que le week-end et qui est vide toute la semaine, à part mon chat des champs qui "monte la garde".

> 2 cambriolages (sans conséquence en 8 ans); la première fois j'ai commencé par renforcer certaines fermetures et mettre des capteurs d'ouverture sur les volets ; la deuxième la porte d'entrée à été forcée, jeedom m'a donné l'heure d'arrivée et de départ des intrus (ils sont resté 7 minutes) ; du coup j'ai mis une alarme qui fait beaucoup de bruit ; sauf que c'est à la campagne, et je suis loin. Donc j'ai voulu ajouter des cameras et là je me suis dit qu'il faudrait que quelqu'un puisse télésurveiller  tout ça.

> j'avais déjà jeedom depuis 2017 et j'avais appris petit à petit, les plugins, les scenarios, les virtuels ; je suis ingénieur en informatique ; à partir de février 2026 j'ai commencé à réfléchir à tout ça

### 2. Première ligne de défense
- Jeedom depuis 2017 : plugins, scénarios, virtuels
- 1er cambriolage : fermetures renforcées, capteurs d'ouverture sur les volets
- 2e cambriolage : la porte d'entrée forcée ; l'alarme qui fait beaucoup de bruit
- Plugin Alarm : seulement les spécificités de mon usage (zones, modes, sirène), pas un tutoriel `[?]`
- Remerciements à Loïc et à Jeedom pour ce plugin
- Mini-config : zones et modes `[?]`
- Gain : une alarme locale qui hurle dans le désert ; teaser : « il me faut des yeux »

> capteurs et alarm dans un seul article; l'idée n'est pas de faire un tuto sur le plugin alarme; juste citer les spécificités d'usage dans mon cas et remercier Loic et jeedom pour ce super plugin

> (rappel, texte de l'article 1) la première fois j'ai commencé par renforcer certaines fermetures et mettre des capteurs d'ouverture sur les volets ; la deuxième la porte d'entrée à été forcée, jeedom m'a donné l'heure d'arrivée et de départ des intrus (ils sont resté 7 minutes) ; du coup j'ai mis une alarme qui fait beaucoup de bruit ; sauf que c'est à la campagne, et je suis loin.

### 3. Des yeux pour la nuit
- Pourquoi des caméras : dissuader (caméras visibles, sticker), curiosité technologique, jeter un oeil chez soi
- Refus des systèmes propriétaires (caméras « à détection IA » à prix exorbitant) ; choix de caméras non liées à un système d'alarme, gérées par des plugins Jeedom
- Pourquoi plusieurs : une maison a 4 côtés avec des ouvertures ; « une seule ne suffit pas » (Frigate n'est PAS annoncé ici : il arrive à la chute, option A validée)
- Emplacement : à l'extérieur, filmant les ouvertures (volets) protégées par des capteurs
- Ordre des sections (validé) : pourquoi, pas de propriétaire, combien et où, **réseau PoE avant les modèles** (le PoE conditionne le choix), quoi acheter, bilan
- Réseau : câble Ethernet avec alimentation PoE sous les avancées de toit (moins de fils) ; une caméra en Wi-Fi pour le hall d'entrée
- Astuce : switch PoE d'occasion pas cher ; éviter les modèles trop anciens (débit) ; vérifier la puissance d'alimentation
- Choix du modèle : pas de méga-pixels, pas de détection IA (voir Frigate) ; revenir à l'optique : capteur pas trop petit, bonne réputation en vision infrarouge de nuit (grosses différences entre modèles)
- Dôme, tourelle ou bullet : d'abord des dômes (réputés plus résistants ; les bullets sont disgracieuses sur une façade, « je ne veux pas ressembler à un pénitencier ») ; mais infrarouge plus faible et reflets possibles dans le dôme ; après essais, adoption des Reolink RLC520A en **tourelle**
- Exemple de modèle : plusieurs Reolink RLC520A (5 MP, filaire PoE, bonne qualité infrarouge) ; environ 60 € en surveillant les promos
- Insister sur la qualité infrarouge : sans elle la caméra ne voit rien la nuit, et les 2 intrusions ont eu lieu la nuit
- Installation : **6 caméras**, 4 faces de la maison, le hall d'entrée et le garage ; cinq en PoE (dont le garage), une en Wi-Fi (hall) ; la 6e, dans le garage, voit le chat entrer et sortir par la chatière (clin d'œil discret, le chat dort dans le garage) ; une caméra par face (nord, sud, est, ouest, « grosso modo ») ; on aurait pu en mettre 2 au nord et au sud (côté long de la maison), mais budget et surtout câblage en plus
- Flux RTSP : traité dans l'article Frigate (décision de l'auteur)
- Chute (validée, option A) : 6 caméras qui voient la nuit, mais une caméra qui filme sans que personne n'enregistre ni ne trie ne sert à rien le matin d'après ; découverte du plugin Frigate pour Jeedom, « je m'installe un Frigate » ; prochain épisode : Frigate, chef d'orchestre. Frigate = avant tout un enregistreur d'événements ; la non-exposition des caméras n'est pas annoncée ici (considération de sécurité, articles 4 et 5)

> Besoin de dissuader en mettant des cameras visibles et un sticker de surveillance ; intérêt technologie aussi et envie de pouvoir jeter un oeil sur ce qui se passe chez moi.

> J'ai vite vu que les système propriétaires vendaient les cameras à soit disant détection IA à un prix exorbitant et que jeedom avait des plugins très bien pour gérer les caméras ; donc j'ai voulu m'orienter vers des cameras non spécifiques à un système d'alarme.

> Je me suis vite rendu compte qu'une seule caméra ne suffirait pas, vu qu'une maison ça a 4 côtés avec des ouvertrures. Et la j'ai découvert le plugin frigate pour jeedom et je me suis dit que j'allais m'installer un frigate .
> J'ai choisi de placer les caméras à l'extérieur, pour filmer les ouverture (volets) protégées par des capteurs.

> quelques conseils: pas la peine d'acheter des modèles avec des tas de méga-pixels, niu avec détection IA qui ne servira à rien (cf chapitre sur frigate); par contre revenir aux bases de l'optique, des cameras avec un capteur optique pas trop petit, et qui ont une bonne réputation sur la vision en infrarouge de nuit (il y a de grosses différences entre les modèles)

> le réseau: chez moi je pouvais installer les caméras sous les avancées de toit, en passant du cable ethernet avec alimentation poe (ça fait moins de fils à passer) et j'en ai également une en Wifi pour le hall d'entrée.
> tips: pour alimenter les caméras, on trouve des switchs ethernet avec alimentation POE pour vraiment pas très cher d'occasion ; juste éviter les modèles trop anciens (débit insuffisant) et vérifier la puissance de l'alimentation

> Par exemple j'ai acheté plusieurs exemplaires de Reolink RLC520A ; 5MP, filaire poe et une bonne qualité infrarouge

> oui, pour 60€ en regardant les promos on peut trouver une camera qui convient bien

> on peiut voir si on doit insister sur la qualité infrarouge, sinon la caméra ne voit rien la nuit (mes 2 intrusions ont eu lieu la nuit)

> (rappel, article 5) ils ont également le flux real-time de mes 6 caméras

### 4. Frigate, chef d'orchestre
- Ce que Frigate m'apporte : gestion simultanée des 6 caméras ; détection des mouvements ; enregistrement (en continu et des mouvements détectés) ; rediffusion RTSP des flux temps réel
- Chapitre « Matériel » : ASUS Mini PC NUC14 N150 avec 8 Go, installation sous Proxmox, accélérateur de détection intégré au N150
- Chapitre « Stockage » : réparti entre le disque du NUC et le NAS pour l'historisation `[?]` durée, volumes
- Chapitre « Flux » : config des flux dans Frigate / go2rtc (récupération des flux RTSP des caméras et rediffusion RTSP en temps réel) `[?]` détails
- Chapitre « Enregistrements et détections » : config dans Frigate (en continu, sur mouvements détectés) `[?]` détails
- Chapitre « Plugin Frigate pour Jeedom » : détecte automatiquement les caméras, rien de compliqué ; pour chaque zone du plugin Alarm, on choisit une caméra associée dans une liste
- Conclusion : la détection par analyse vidéo ne sert pas pour l'alarme (anecdote de l'araignée prise pour le chat, sans détail) ; les détecteurs d'ouverture décident, Frigate fournit les images
- Gain : des clips fiables ; teaser : « maintenant, qu'est-ce que le télésurveilleur doit voir ? »
- Format : un seul article dense (option A), chaque chapitre court ; les chapitres détaillés (stockage, flux go2rtc, enregistrements et détections) seront préparés à part et postés plus tard dans le fil de discussion de l'article
- Questions à reprendre pendant la rédaction (l'auteur y répondra alors) : stockage (jours gardés sur le NUC et le NAS, capacités) ; flux (comment trouver l'adresse RTSP d'une Reolink, ce que go2rtc ajoute) ; enregistrements et détections (rétention, objets suivis, zones)

> l'araignée et le chat c'est juste une anecdote, ça ne fait pas un titre. Le sujet c'est frigate, ce qu'il m'a apporté:
> - la gestion simultanée des 6 caméras,
> - la detection des mouvements
> - l'enregistrement (en continu et des mouvements détectés)
> - la rediffusion rtsp des flux temps-réel

> ASUS Mini PC Nuc14 N150 avec 8Go,

> installation proxmox , accélérateur intégré sur le N150

> ça vaut le coup de faire un chapîrte sur le stockage qui est réparti entre le disque du NUC et le NAS pour l'historisation.

> on peut faire un chapirte  parler de la config  des flux dans frigate/go2rtc

> un chaiptre sur la config des enregistrement et des détections dans frigate

> le plugin frigate détecte automatiquement les caméras, du coup l'utilisteur n'a rien de compliqué à faire, pour chaque zone du plugin alarm il choisit une caméra associée dans une liste.

> quelle importance, le point c'est que ça a éliminé l'idée de faire de la détection d'intrusion par analyse vidéo

> l'araignée sur sa toile que l'IA de la caméra avait pris pour mon chat; là j'ai compris que la détection sur les images ça ne marche pas encore et qu'il fallait se baser sur des détecteurs d'ouverture ; j'en ai donc installé sur les volets exterieurs et sur les fenêtres sans volets.

> Il ne faut pas exposer les cameras en direct, donc derrière frigate.

### 5. Montrer sans s'exposer
- Les deux besoins : un clip (10 s avant, 20 s après) et le direct
- Clip : flux web en HTTPS ; direct : flux RTSP à part
- Le mur d'écrans de l'opérateur : fiche de traitement + clip + caméras en direct
- Pourquoi jamais les caméras en direct : tout passe par Frigate
- Reverse proxy (Caddy), authentification (Authelia), pare-feu : seulement le minimum de protection, sans entrer dans la complexité ; on n'expose jamais Frigate en administrateur anonyme `[?]` ce qu'on expose, ce qu'on garde fermé
- Le dilemme du direct RTSP (go2rtc) : un mot de passe long était prévu, mais les télésurveilleurs ne le supportent pas toujours et l'opérateur doit voir et alerter, pas saisir des choses compliquées ; la protection passe par le filtrage sur l'adresse du centre de télésurveillance (partie pare-feu, complexe pour l'utilisateur lambda)
- État actuel : pas encore de filtrage par adresse ; accès ouvert le temps de finaliser les tests (au départ une protection par mot de passe était en place) ; cible : accès sans mot de passe pour le télésurveilleur, avec mot de passe pour tout le reste. Ton de l'article : « voici ma cible et où j'en suis » plutôt que « voici ce que je fais »
- Même question pour les clips : accès à l'API Frigate à filtrer, débat de configuration du reverse proxy
- Le détail de la protection du réseau local : ne sera pas traité dans le fil ; éventuel article de blog de l'auteur, « une autre histoire » (renvoi seulement)
- Gain : un accès contrôlé ; teaser : « reste à parler son langage »

> au départ j'avais prévu une protection par mot de passe long sur go2rtc mais les télésurveilleurs ne le supportent pas toujours et l'opérateur ne  doit pas perdre du temps à saisir des choses compliquées: il doit voir et alerter.
> l'idée est qu'on peut protéger en filtrant sur l'adresse du centre de télésurveillance; le problème c'est qu'on rentre dans la partie firewall est que ça devient complexe pour l'utilisateur lambda
> répondre à ces questions dans le fil ne sera pas possible; je pourrais faire un article de blog sur le sujet mais c'est une autre histoire.
> C'est la même chose pour les clips vidéos : accès à l'api frigate ; il faudrait filtrer ; là ce sera un débat sur la config du reverse-proxy

> non pas encore, j'ai ouvert pour finaliser les tests; au départ j'avais mis en oeuvre une protection par mot de passe; ma cible est accès sans mot de passe pour le télésurveilleur et avec mot de passe pour le reste.

> la difficulté dans cet article c'est de ne pas trop rentrer dans la complexité de la protection du réseau local (reverse proxy caddy, authentification authelia, firewalls) - on pourrait faire tout un article là dessus - et pourtant  introduire un minimum de protection, car l'idée c'est pas de donner l'accès à frigate en administrateur anonyme depuis l'exterieur

> le télésurveilleur a besoin de 2 choses: un clip vidéo (à defaut une image) de la zone d'intrusion autour du moment ou le détecteur d'ouverture déclenche (10s avant, 20s après)
> et la video en temps réel des caméras pour voir la scène
> Il ne faut pas exposer les cameras en direct, donc derrière frigate.
> le clip video c'est un flux web exposé en https .
> la video temps c'est un flux "rtsp" direct qui ne poasse pas par un serveur web.

> le clip:l'opérateur reçoit le lien web vers le clip en même temps que l'alarme; le clip apparaît en même temps que la fiche de traitement du site ; il a également accès à toutes les caméras en direct sur son mur d'écrans.

### 6. Le plugin, enfin
- Le standard SIA DC-09 en quelques phrases (la langue des télésurveilleurs) ; l'alerte d'intrusion est standard, tout le monde la comprend
- Anecdote : le hub Ajax d'occasion acheté pour analyser les trames réseau
- Grandes lignes du plugin : ce qu'il fait, ce qu'il ne fait pas `[?]`
- Place dans la chaîne : capteurs, Alarm, Frigate, siaDC09, télésurveilleur (schéma)
- La vidéo : seulement évoquée en une phrase (l'alerte est facile, la vidéo est « une autre histoire ») ; le mur de la vidéo et les deux modes de transmission sont développés à l'article 7
- Assistant de configuration (captures)
- Gain : le plugin installé ; teaser : « trouver quelqu'un pour l'écouter »

> l'envoie de l'alerte d'intrusion c'est standard dans le protocole SIA, tout le monde le comprend.
> Pour la petite histoire, j'avais acheté un hub ajax d'occasion pour analyser les trames réseau pour vérifier le format.

> le mur de la video je me mettrais plutôt dans l'artcile 6

> ok (= recentrer l'article 6 sur le plugin ; la vidéo passe à l'article 7)

### 7. Qui va surveiller ?
- Arrivée naïve : mon système ouvert, mon implémentation du « standard » SIA DC-09, dans un monde fermé
- Un milieu fermé : installateurs, fabricants qui poussent leur cloud, offres tout-en-un (Verisure...), commerciaux peu compétents
- Les échecs du début : ceux qui ne connaissent pas le standard, ceux qui exigent la marque de l'alarme (Ajax, Vesta...)
- Le moment de doute : « personne ne verra jamais mes caméras »
- Apprendre les protocoles pour parler aux services techniques
- La recherche qui paie : acteurs plus petits, via installateurs locaux, qui acceptent les particuliers sans location de matériel ni marque imposée
- Le tournant : maday.fr et cors-online (nommés après accord) donnent de vrais renseignements techniques et font des tests avec moi
- Le mur de la vidéo : détecteurs vidéo hors de prix, clouds propriétaires, intégrations facturées par les logiciels de télésurveillance
- La sortie : validation des 2 modes de transmission vidéo non propriétaires (upload FTP chez le télésurveilleur ; lien HTTPS vers le clip dans l'événement d'alarme)

> Par contre pour la vidéo, c'est une autre histoire, les fabriquants d'alarme vendent des détecteurs vidéo hors de prix, envoient la vidéo sur leur cloud propriétaires, et les logiciels de télésurveilleurs facturent des intégrations spécifiques.
> MAIS j'ai finis gràce à l'aide de maday.fr et cors-online à réussir à valider 2 modes de transmission non propriétaires:
> un par upload de fichier sur un serveur ftp du télésurveilleur
> un autre par insertion d'un lien https vers le clip directement dans l'evenement d'alarme in trusion.

- Gain : un récepteur qui répond pour de bon ; teaser : le grand test

> le 7 plutôt sur les télésurveilleurs; on peut commencer en indiquant qu'au début je suis arrivé un peu naïf avec mon système ouvert dans ce monde fermé et mon implémentation du "standard" SIA-DCS ; d'ou les echecs et le moment de doute au début: les télésurveilleurs qui ne connaissent pas le standard, ceux qui veulent absolument la marque de mon alarme (ajax, vesta,...) et je me dis que personne ne verra jamais mes caméras.
> Puis enfin maday et cors-online qui me donnent des vrais renseignements techniques, font des tests avec moi

> les télésurveilleurs; il a d'abord fallu bien se renseigner sur les protocoles pour être capable de parler à leurs services techniques ; en général les télésurveilleurs travaillent avec des installateurs de systèmes d'alarmes (ajax, vesta, etc) qui ont des contrats avec eux ; sinon il y a des sociétés comme verisure qui vous vendent/louent le matériel et fournissent le service de surveillance
>
> Donc il fallait chercher ceux qui voulaient bien travailler avec les particuliers en direct, qui ne veulent pas obligatoirement vous louer du matériel, et qui ne supportent aps juste certaines marques d'alarmes.
> C'est un milieu assez fermé, les fabriquants d'alarmes essayent quasi tous de vous faire passer par leur "cloud" propriétaire et les commerciaux ne sont pas tous compétents
> J'ai donc cherché, et finit par trouver qu'il y a pas mal d'acteurs, pas forcément les plus gros, qui servent des entreprises, des commerces par le biais souvent de réseaux d'installateurs locaux, et qui acceptent aussi les particuliers.
> Certains ont accepté de faire des tests, et 2 d'entre eux, maday.fr et cors-online m'ont même beaucoup aidé

> ils m'ont aidé
> - en me donnant accès à leur environnement de test,
> - en testant les dirréentes options de leur logiciel jusqu'à ce qu'on trouve lesquelles reconnaissaient mes alertes
> - ils m'ont partagé leur connaissance et expertise de télésurveilleurs, du protocole, SIA,
> - ils ont vérifié qu'ils recevaient bien les alertes, avec les bonnes vidéos, sur la bonne zone
> - ils ont validé les flux vidéo temps-réel rtsp sur leur mur d'imagesw

### 8. La levée de doute
- Mise en scène : simulation (capteurs d'ouverture virtuels déclenchés, caméras qui filment à vide) ; centre de test prévenu
- Chronologie : capteur, alarme SIA, lien du clip reçu avec l'alarme (ou fichier déposé en FTP)
- La levée de doute : l'opérateur voit la fiche de traitement et le clip, puis le direct de mes 6 caméras sur son mur d'écrans (le télésurveilleur voit tous les flux)
- Ce que voit l'opérateur : captures de la fiche et du clip `[?]`
- Le moment où ça marche (captures, minutage) `[?]`

> j'ai fait des tests simulés, je déclenche des capteurs d'ouverture virtuels, j'ai les cameras qui filment à vide, je contact le centre de test et je lui envoie la capture vidéo ; on appel ça la levée de doute
> ils ont également le flux real-time de mes 6 caméras

> le clip:l'opérateur reçoit le lien web vers le clip en même temps que l'alarme; le clip apparaît en même temps que la fiche de traitement du site ; il a également accès à toutes les caméras en direct sur son mur d'écrans.

### 9. Le chat peut dormir
- Coût réel (matériel, abonnement) `[?]`
- Limites actuelles `[?]`
- Conseils à qui veut se lancer `[?]`
- Installer la bêta, appel à testeurs, liens
- Chute : le chat peut dormir sur ses deux oreilles

> On pourra conclure humoristiquement sur le fait que mon chat peut maintenant dormir tranquille sur ses 2 oreilles (ça toimbe bien, il dort 16h par jour).

## Points ouverts

| # | Question |
|---|---|
| a | Nommer maday.fr et cors-online : attendre leur accord (l'auteur le demande) |
| b | Article 7 : une anecdote précise sur une option de leur logiciel qui a fait la différence (facultatif) |
| c | Photos : captures de la fiche opérateur, du clip, de l'assistant du plugin |
| d | Articles 3 et 5 : peu de matière de l'auteur (caméras, reverse proxy, exposition) à recueillir |
