# Matière brute de l'auteur (verbatim)

> Interne, non déployé sur le Market. Texte de l'auteur reproduit mot pour mot, sans correction ni reformulation, dans l'ordre où il a été donné. Source pour la rédaction. Le plan structuré est dans [plan.md](plan.md).

## 0. Demande initiale et cadrage

> je voudrais ecrire une série d'articles sur la création de ce plugin pour relater mon expérience. Pour publier sur le forum community.jeedom.com
> Le format est .md, il faurdait des articles de 2 ou 3 pages écran .

> la série d'article ne vise pas à donner le point de vue du programmeur qui fabrique le plugin mais plutot mon point de vue d'utilisateur jeedom qui voulait connecter la télésurveillance sur son jeedom; cela comprend donc toute la démarche, y compris l'installation des cameras, frigate, la configuration reverse proxy , l'exposition internet, les grands lignes du plugin avec le lien vers les plugin frigate et alarm, les tests avec des télésurveilleurs
> Il faut que ce soit une histoire suffisament captivante pour un utilisateur jeedom qui aurait des cameras à sa disposition
> Public visé: utilistauer jeedom, lui donner envie d'essayer le plugin
> la place de l'IA n'est pas le sujet, je ferai peut-être un article un jour mais pas là
> je ne pense pas qu'internal docs soit intéressant pour le lecteur; c'est interne
> 4 je pense qu'on va rédiger au fur et à mesure, je verrai le rythme de publication

> tu stockes ça dans internal docs; ça doit pas être déployé sur le market.
> pour l'instant je ne veux pas que tu rédiges, je veux faire un plan détaillé à jusqu"à 2 niveaux
> c'est la logique du récit qui m"intéresse; inetrview moi

## 1. Le déclencheur (réponses 1 et 2)

> 1. Pour ma maison de campagne où je ne vais que le week-end et qui est vide toute la semaine, à part mon chat des champs qui "monte la garde".
> 2 cambriolages (sans conséquence en 8 ans); la première fois j'ai commencé par renforcer certaines fermetures et mettre des capteurs d'ouverture sur les volets ; la deuxième la porte d'entrée à été forcée, jeedom m'a donné l'heure d'arrivée et de départ des intrus (ils sont resté 7 minutes) ; du coup j'ai mis une alarme qui fait beaucoup de bruit ; sauf que c'est à la campagne, et je suis loin. Donc j'ai voulu ajouter des cameras et là je me suis dit qu'il faudrait que quelqu'un puisse télésurveiller  tout ça.

> 2 j'avais déjà jeedom depuis 2017 et j'avais appris petit à petit, les plugins, les scenarios, les virtuels ; je suis ingénieur en informatique ; à partir de février 2026 j'ai commencé à réfléchir à tout ça

## 2. Frigate, exposition, télésurveilleurs (réponses 3, 4 et 5)

> 3 l'araignée sur sa toile que l'IA de la caméra avait pris pour mon chat; là j'ai compris que la détection sur les images ça ne marche pas encore et qu'il fallait se baser sur des détecteurs d'ouverture ; j'en ai donc installé sur les volets exterieurs et sur les fenêtres sans volets.

> 4 le télésurveilleur a besoin de 2 choses: un clip vidéo (à defaut une image) de la zone d'intrusion autour du moment ou le détecteur d'ouverture déclenche (10s avant, 20s après)
> et la video en temps réel des caméras pour voir la scène
> Il ne faut pas exposer les cameras en direct, donc derrière frigate.
> le clip video c'est un flux web exposé en https .
> la video temps c'est un flux "rtsp" direct qui ne poasse pas par un serveur web.

> 5 les télésurveilleurs; il a d'abord fallu bien se renseigner sur les protocoles pour être capable de parler à leurs services techniques ; en général les télésurveilleurs travaillent avec des installateurs de systèmes d'alarmes (ajax, vesta, etc) qui ont des contrats avec eux ; sinon il y a des sociétés comme verisure qui vous vendent/louent le matériel et fournissent le service de surveillance
>
> Donc il fallait chercher ceux qui voulaient bien travailler avec les particuliers en direct, qui ne veulent pas obligatoirement vous louer du matériel, et qui ne supportent aps juste certaines marques d'alarmes.
> C'est un milieu assez fermé, les fabriquants d'alarmes essayent quasi tous de vous faire passer par leur "cloud" propriétaire et les commerciaux ne sont pas tous compétents
> J'ai donc cherché, et finit par trouver qu'il y a pas mal d'acteurs, pas forcément les plus gros, qui servent des entreprises, des commerces par le biais souvent de réseaux d'installateurs locaux, et qui acceptent aussi les particuliers.
> Certains ont accepté de faire des tests, et 2 d'entre eux, maday.fr et cors-online m'ont même beaucoup aidé

## 3. Le test d'intrusion (réponse 1 du tour suivant)

> 1 j'ai fait des tests simulés, je déclenche des capteurs d'ouverture virtuels, j'ai les cameras qui filment à vide, je contact le centre de test et je lui envoie la capture vidéo ; on appel ça la levée de doute
> ils ont également le flux real-time de mes 6 caméras

## 4. Le clip, SIA, la vidéo (réponses 2, 3 et 4 du tour suivant)

> 2 le clip:l'opérateur reçoit le lien web vers le clip en même temps que l'alarme; le clip apparaît en même temps que la fiche de traitement du site ; il a également accès à toutes les caméras en direct sur son mur d'écrans.
> 3 pas encore, je vais leur demander.
> 4 oui; l'envoie de l'alerte d'intrusion c'est standard dans le protocole SIA, tout le monde le comprend.
> Pour la petite histoire, j'avais acheté un hub ajax d'occasion pour analyser les trames réseau pour vérifier le format.
> Par contre pour la vidéo, c'est une autre histoire, les fabriquants d'alarme vendent des détecteurs vidéo hors de prix, envoient la vidéo sur leur cloud propriétaires, et les logiciels de télésurveilleurs facturent des intégrations spécifiques.
> MAIS j'ai finis gràce à l'aide de maday.fr et cors-online à réussir à valider 2 modes de transmission non propriétaires:
> un par upload de fichier sur un serveur ftp du télésurveilleur
> un autre par insertion d'un lien https vers le clip directement dans l'evenement d'alarme in trusion.

## 5. Le chat et le plugin Alarm

> le chat seulement au début, ensuite je ne vois pas le fil rouge. On pourra conclure humoristiquement sur le fait que mon chat peut maintenant dormir tranquille sur ses 2 oreilles (ça toimbe bien, il dort 16h par jour).
> capteurs et alarm dans un seul article; l'idée n'est pas de faire un tuto sur le plugin alarme; juste citer les spécificités d'usage dans mon cas et remercier Loic et jeedom pour ce super plugin

## 6. Articles 6 et 7

> le mur de la video je me mettrais plutôt dans l'artcile 6; d'ailleurs tu en parles déjà.
> le 7 plutôt sur les télésurveilleurs; on peut commencer en indiquant qu'au début je suis arrivé un peu naïf avec mon système ouvert dans ce monde fermé et mon implémentation du "standard" SIA-DCS ; d'ou les echecs et le moment de doute au début: les télésurveilleurs qui ne connaissent pas le standard, ceux qui veulent absolument la marque de mon alarme (ajax, vesta,...) et je me dis que personne ne verra jamais mes caméras.
> Puis enfin maday et cors-online qui me donnent des vrais renseignements techniques, font des tests avec moi

> pour 7 :
> ils m'ont aidé
> - en me donnant accès à leur environnement de test,
> - en testant les dirréentes options de leur logiciel jusqu'à ce qu'on trouve lesquelles reconnaissaient mes alertes
> - ils m'ont partagé leur connaissance et expertise de télésurveilleurs, du protocole, SIA,
> - ils ont vérifié qu'ils recevaient bien les alertes, avec les bonnes vidéos, sur la bonne zone
> - ils ont validé les flux vidéo temps-réel rtsp sur leur mur d'imagesw

## 7. Article 3 : les caméras (réponses aux questions 1, 2, 3, 5 et 6 ; pas de réponse à la 4 sur le flux RTSP)

> 1 Besoin de dissuader en mettant des cameras visibles et un sticker de surveillance ; intérêt technologie aussi et envie de pouvoir jeter un oeil sur ce qui se passe chez moi.
> 2 J'ai vite vu que les système propriétaires vendaient les cameras à soit disant détection IA à un prix exorbitant et que jeedom avait des plugins très bien pour gérer les caméras ; donc j'ai voulu m'orienter vers des cameras non spécifiques à un système d'alarme.
> 3 Je me suis vite rendu compte qu'une seule caméra ne suffirait pas, vu qu'une maison ça a 4 côtés avec des ouvertrures. Et la j'ai découvert le plugin frigate pour jeedom et je me suis dit que j'allais m'installer un frigate .
> J'ai choisi de placer les caméras à l'extérieur, pour filmer les ouverture (volets) protégées par des capteurs.
> 5 quelques conseils: pas la peine d'acheter des modèles avec des tas de méga-pixels, niu avec détection IA qui ne servira à rien (cf chapitre sur frigate); par contre revenir aux bases de l'optique, des cameras avec un capteur optique pas trop petit, et qui ont une bonne réputation sur la vision en infrarouge de nuit (il y a de grosses différences entre les modèles)
> 6 le réseau: chez moi je pouvais installer les caméras sous les avancées de toit, en passant du cable ethernet avec alimentation poe (ça fait moins de fils à passer) et j'en ai également une en Wifi pour le hall d'entrée.
> tips: pour alimenter les caméras, on trouve des switchs ethernet avec alimentation POE pour vraiment pas très cher d'occasion ; juste éviter les modèles trop anciens (débit insuffisant) et vérifier la puissance de l'alimentation

Compléments (réponses aux questions 1, 2, 3, 4, 5 du tour suivant) :

> 1 --> dans l'article frigate
> 2 Par exemple j'ai acheté plusieurs exemplaires de Reolink RLC520A ; 5MP, filaire poe et une bonne qualité infrarouge
> 3 nsp
> 4 non; on peiut voir si on doit insister sur la qualité infrarouge, sinon la caméra ne voit rien la nuit (mes 2 intrusions ont eu lieu la nuit)
> 5 oui

> oui, pour 60€ en regardant les promos on peut trouver une camera qui convient bien
> Le titre 3 (= « Des yeux pour la nuit », titre de l'article 3)

Article 3, relecture du plan (2026-12-08) :

> note, il y a 6 cameras, avec une dans le garage.
> le chat dort dans le garage. la 6ème caméra le voit entrer et sortir par la chatière.
> le garage est en poe.
> le télésurveilleur verra tous les flux.

> j'ai commencé par acheter des caméras dome car elle sont réputées plus résistantes et par avis personnel les cameras bullet je les trouve disgracieuses (vu que c'est sur ma facade, je veux par ressembler à un pénitencier)
> mais j'ai trouvé que celle que j'avais acheté étaient plus faibles en infrarouge et que le dome pouvait générer des reflets
> donc j'ai testé et adopté les reolink RLC520A en tourelle

> le réseau poe conditionne les modèles. (= réseau avant le choix des modèles)
> frigate est avant tout un enregistreur d'evenements; la non exposition c'est pas la fonctionnalité principale, c'est une considération de sécurité
> option A (= Frigate annoncé seulement à la chute) ; ok pour la chute

> oui nord, sud, est ouest grosso modo, on pourrait avoir 2 cameras au nord et au sud car c'est le côté long de la maison, mais c'est un budget et surtout du cablage en plus

## 8. Article 4 : Frigate (cadrage du sujet)

> l'araignée et le chat c'est juste une anecdote, ça ne fait pas un titre. Le sujet c'est frigate, ce qu'il m'a apporté:
> - la gestion simultanée des 6 caméras,
> - la detection des mouvements
> - l'enregistrement (en continu et des mouvements détectés)
> - la rediffusion rtsp des flux temps-réel

Réponses aux questions sur le contenu de l'article 4 :

> 1 ASUS Mini PC Nuc14 N150 avec 8Go,

> 2 installation proxmox , accélérateur intégré sur le N150
> 4 ça vaut le coup de faire un chapîrte sur le stockage qui est réparti entre le disque du NUC et le NAS pour l'historisation.
> 3 et 5 on peut faire un chapirte  parler de la config  des flux dans frigate/go2rtc
> 4 un chaiptre sur la config des enregistrement et des détections dans frigate
> 6 le plugin frigate détecte automatiquement les caméras, du coup l'utilisteur n'a rien de compliqué à faire, pour chaque zone du plugin alarm il choisit une caméra associée dans une liste.
> 7 quelle importance, le point c'est que ça a éliminé l'idée de faire de la détection d'intrusion par analyse vidéo

> A. on peut par contre préparer des chapirtes un peu plus détaillés que je posterai dans le fil de discussion de l'article un peu plus tard.
> on abordera tes questions plus tard dans lka rédaction de l'article; niote les

## 9. Article 5 : la protection du réseau local

> la difficulté dans cet article c'est de ne pas trop rentrer dans la complexité de la protection du réseau local (reverse proxy caddy, authentification authelia, firewalls) - on pourrait faire tout un article là dessus - et pourtant  introduire un minimum de protection, car l'idée c'est pas de donner l'accès à frigate en administrateur anonyme depuis l'exterieur

> (je parlais de l'article 5)

> 1 au départ j'avais prévu une protection par mot de passe long sur go2rtc mais les télésurveilleurs ne le supportent pas toujours et l'opérateur ne  doit pas perdre du temps à saisir des choses compliquées: il doit voir et alerter.
> l'idée est qu'on peut protéger en filtrant sur l'adresse du centre de télésurveillance; le problème c'est qu'on rentre dans la partie firewall est que ça devient complexe pour l'utilisateur lambda
> répondre à ces questions dans le fil ne sera pas possible; je pourrais faire un article de blog sur le sujet mais c'est une autre histoire.
> C'est la même chose pour les clips vidéos : accès à l'api frigate ; il faudrait filtrer ; là ce sera un débat sur la config du reverse-proxy

> non pas encore, j'ai ouvert pour finaliser les tests; au départ j'avais mis en oeuvre une protection par mot de passe; ma cible est accès sans mot de passe pour le télésurveilleur et avec mot de passe pour le reste.
> refais moi le résumé du $6, j'aime pas tes titres

Titre de l'article 6 (échanges) :

> j'aime mieux l'idée de lien, de pont  - entre jeedom et le télésurveilleur; et il faut faire court
> le 1 ne nomme pas ,jeedom
> ça fait quoi en itre complet
> le titre dit deja telesurveillance et dit deja jeedom....
> non sia-dc09 C'EST DU JARGON
> manque la notion de plugin ?
> trop long
> bof bof bof ; après c'est juste un article assez court sur le plugin finalement
> 5 (= « Le plugin, enfin »)

> ok (= recentrer l'article 6 sur le plugin ; la vidéo passe à l'article 7)

Titre de l'article 7 :

> le 4 est plus court, le 5 donne envie
> qui va surveiller? (= « Qui va surveiller ? », titre de l'article 7)

Titre de l'article 8 :

> 1 (= « La levée de doute », titre de l'article 8)

Titre de l'article 9 :

> 3 (= « Le chat peut dormir », titre de l'article 9)

## 10. Article 2 : recadrage

> on ne change pas le titre; par contre le nouveau plan est mieux
> (= fil « l'alarme sait où et quand, pas quoi » ; la zone comme sujet)

> Pour la scène on peut mettre une notification sur jeedomconnect, sauf que moi je ne suis pas sur place

> Dans l'article précédent, je vous racontais les circonstances qui m'ont conduit à renforcer petit à petit les dispositifs de surveillance de ma maison de campagne jusqu'à me lancer dans l'écriture d'un plugin faisant la connexion avec un centre de Télésurveillance

> Attend c'est pas encore bon ;
> L'idée c'est que après le premier cambriolage j'ai renforcé la porte du garage, mis des capteurs d'ouverture sur les volets et une alarme.
> ça n'a pas empêché la 2ème fois de forcer la porte d'entrée et de rester 7 minutes le temps de ne rien trouvcer à prendre et de repartir
> ça nous donne la chute sur le besoin des yeux et puis de la télésurveillance ; les yeux parce quand on est loin on ne peut pas venir vérifier sur place rapidement ; la télésurveillance ensuite pour pouvoir dormiur la nbuit

> c'est vrai au 2eme j'avais des capteurs mais pas l'alarme. je l'ai ajouté dans un but dissuasif
> (= correction de la chronologie : l'alarme date d'après le 2e cambriolage, comme dans l'article 1 ; le message précédent la plaçait après le 1er par erreur)

## 11. Article 3 : section 5, quoi acheter (réponses aux questions 1 à 3 ; pas de réponse à la 4)

> 1 En ce qui concerne la forme, j'ai exclu les cameras "tube" à cause de l'aspect estéthique trop voyant et style prison. J'ai commencé par essayer des cameras "dome" pour la discrétion et la résistance au vandalisme mais j'ai trouvé qu'elles avaient des reflets de nuit sur le dôme. Au final, j'ai acheté le format Tourelle
> 2 Concernant la vision de nuit, il y a de réelles différences qui viennent principalement du nombre de leds infrarouge et de leur puissance ; cela fait une réelle différence donc je ne peux que conseiller de bien se renseigner via les sites de tests sur la vision nocturne de la camera
> 3 3x RLC520A , 2x Tp-link Vigi C240i, 1x reolink Lumus pour le proche
> Les Vigi sont un peu juste pour la vision de nuit ; j'en ai mis une dans le garage en sous-sol et l'autre sur une zone mieux éclairée.
> J'ai aussi 2 cameras sans marque chinoises très peu chers mais qui sont quasi aveugles la nuit - pas utile pour la surveillance.
> tu peux corriger les typos

## 12. Article 4 : stockage (matière du chapitre 4a, collée par l'auteur le 2026-12-19)

> /mnt/frigate-pool est un montage mergerfs sur pve. Il présente comme un seul dossier deux disques réels, que Frigate ne distingue pas. Frigate le voit en /media/frigate, via mp0: /mnt/frigate-pool,mp=/media/frigate dans la config du conteneur.
>
> Branche /mnt/local-frigate : LV thin pve/frigate-local, 70 Go, ext4 -m 0. Reçoit toutes les écritures. Le dossier sous le point de montage est chattr +i : si le volume ne se monte pas, l'écriture échoue au lieu de remplir pve-root.
> Branche /mnt/frigate-nas : NFSv4 vers le partage /volume4/frigate du NAS. Archive. Le script y déplace ce qui a plus de 4 h.
>
> Options mergerfs (ligne fstab) :
> - /mnt/frigate-nas=NC : la branche NAS est retirée des créations. Frigate peut lire, supprimer et renommer dessus, mais jamais créer de nouveau fichier ou dossier. Sinon son uid, inconnu du NAS, créerait des dossiers illisibles pour le script.
> - category.create=ff : le premier disque qui accepte la création gagne. Avec NC sur le NAS, c'est donc toujours le local.
> - minfreespace=10G : sous 10 Go libres, une branche est écartée des créations. Sans autre branche, tout nouveau chemin échoue en EROFS.
> - moveonenospc=true : filtré de la même façon, une écriture ne glisse jamais vers le NAS.
>
> Ce qui y vit aujourd'hui : 242 Go au total : ~199 Go sur le NAS et ~43 Go en local. Un dossier par jour, en UTC, puis un par heure : recordings/2026-12-19/08/. Un segment archivé garde le même chemin dans le pool et reste lisible. Seule la branche qui le porte change.
>
> Pièges propres au pool : écrire directement dans /mnt/frigate-pool fait toujours passer par mergerfs, donc par le local. Le script d'archivage contourne le pool : il lit la branche locale et écrit sur la branche NFS. Après toute modification d'une règle NFS sur DSM, il faut un exportfs -ra côté NAS.
>
> (note de l'auteur) Le README parle encore du 102 alors que Frigate est maintenant dans le 114, je ne sais donc pas si ce mp0 y est identique.

## 13. Article 4 : pourquoi go2rtc (section 4, les flux)

> 2 oui le plugin frigate permet d'afficher les cameras.
> 1 les points pour moi
> rendre facilement accessible depuis internet sans exposer les cameras directement
> fournir facilemlent le format exploitable par un télésurveilleur quelle que soit la marque de la cameras
> ne pas surcharger les cameras
