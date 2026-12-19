# Une Télésurveillance pour mon Jeedom (4/9) : Frigate, chef d'orchestre

> **Une Télésurveillance pour mon Jeedom** est un retour d'expérience en 9 épisodes du projet qui m'a amené à créer mon premier plugin pour Jeedom. J'ai une maison de campagne, vide toute la semaine et cambriolée deux fois. Je raconte comment j'ai relié mon Jeedom à de vrais télésurveilleurs : capteurs, caméras, Frigate, puis le plugin **Télésurveillance SIA DC-09** que j'ai créé pour faire le lien. Avec les détours et les échecs.
>
> Les épisodes : (1) [Ils sont restés sept minutes](https://community.jeedom.com/t/une-telesurveillance-pour-mon-jeedom-episode-1-ils-sont-restes-sept-minutes/152176) · (2) [Première ligne de défense](https://community.jeedom.com/t/une-telesurveillance-pour-mon-jeedom-episode-2-premiere-ligne-de-defense/152303) · (3) [Des yeux pour la nuit](https://community.jeedom.com/t/une-telesurveillance-pour-mon-jeedom-3-9-des-yeux-pour-la-nuit/152420) · (4) Frigate, chef d'orchestre · (5) Montrer sans s'exposer · (6) Le plugin, enfin · (7) Qui va surveiller ? · (8) La levée de doute · (9) Le chat peut dormir

---

Dans l'épisode précédent, j'avais six caméras qui voient la nuit, mais personne pour enregistrer ni trier ce qu'elles filment. C'est le travail de Frigate.

## 1. Ce que Frigate m'apporte

[Frigate](https://frigate.video/) est un enregistreur vidéo réseau (NVR) open source conçu pour la détection d'objets par IA en temps réel et en local sur vos caméras IP, sans abonnement cloud ni envoi des flux vers l'extérieur.

De plus, sur Jeedom, nous avons la chance d'avoir un excellent [plugin Frigate](https://community.jeedom.com/t/presentation-plugin-frigate/127014) fourni par sagitaz.

> 💡 **Astuce** : je n'ai pas la prétention d'être un expert de Frigate, mais vous trouverez sur le forum, autour des discussions sur le plugin, de l'aide de personnes qui s'y connaissent.

Frigate m'a apporté :
- **la gestion simultanée des 6 caméras** : Frigate gère les différentes marques de caméras sans avoir besoin d'installer le logiciel ou l'app de chaque marque, et permet de les visualiser toutes simultanément dans la même interface ;
- **la détection des mouvements** : Frigate fournit des fonctions avancées de détection de mouvement et de reconnaissance des objets en les classant dans des catégories telles que humain, voiture, animaux, etc. ;
- **l'enregistrement (en continu et des mouvements détectés)** : Frigate permet de définir facilement et précisément ce qu'on enregistre, tant en termes de flux continu que de mouvements détectés, et combien de temps on le conserve ;
- **la rediffusion des flux temps réel** pour les mettre à disposition du télésurveilleur : en utilisant le serveur de streaming [go2rtc](https://go2rtc.org/), il est possible de rediffuser tous les flux vidéo sans exposer directement vos caméras sur internet.

> ℹ️ **Point important** : Frigate fournit des fonctions avancées de détection de mouvement et de reconnaissance de formes sur vos caméras, qui nécessitent des capacités spécifiques sur le hardware (processeur avec traitement GPU performant, cartes d'accélération graphique, etc.). C'est un domaine très intéressant qui pourra faire l'objet de posts passionnants sur le forum.
>
> Personnellement, je considère qu'on n'en a pas vraiment besoin pour la télésurveillance : je base la détection d'événements sur des capteurs de mouvement et des détecteurs d'ouverture physiques, et j'ai besoin de la fonction d'enregistrement de clip vidéo de Frigate.
>
> Donc pour la télésurveillance, on peut utiliser Frigate sur un système plus classique, sans hardware spécifique de type GPU.

## 2. Le matériel

Il y a pas mal de manières différentes d'installer Frigate, qui ont été testées par ses utilisateurs, mais pour faire simple, pour un non-expert comme moi, je conseillerais plutôt :

1. Installation avec Docker directement sur un Raspberry Pi moderne (Pi 4, Pi 5, avec 4 Go de mémoire) ou une [box officielle Jeedom](https://jeedom.com/produits/box-jeedom).
   L'installation Docker est le standard de Frigate et est [bien documentée](https://docs.frigate.video/frigate/installation/).

2. Installation sur un mini PC avec le service de virtualisation [Proxmox](https://pve.proxmox.com/wiki/Main_Page).
   L'installation est facile car il y a des [scripts d'installation automatiques](https://community-scripts.org/scripts/frigate) qui sont fournis pour Frigate et go2rtc.

Pour ma part, j'ai choisi de l'installer sur un mini PC : un ASUS Mini PC NUC14 N150 avec 8 Go, en installation Proxmox, avec un disque SSD de 250 Go.

Dans tous les cas, pensez quand même que vous aurez besoin d'un système moderne, surtout avec plusieurs caméras :
- de la mémoire : je dirais au moins 4 Go ;
- du stockage : n'imaginez pas mettre vos vidéos sur une carte SD ; vous aurez beaucoup d'écritures en continu pour les vidéos, et ça prend pas mal de place ;
- de l'électricité : pensez à avoir une alimentation fiable, pas juste un chargeur USB 5 V.

## 3. Le stockage

Le stockage est réparti entre le disque local rapide du mini PC et un serveur de sauvegarde Synology NAS (modèle DS 414) pour l'historisation.

Pour donner un ordre de grandeur, avec mes 6 caméras, j'ai environ 10 Go de flux vidéo par heure.

Je stocke en continu les dernières 24 heures de vidéo des 6 caméras, donc environ 240 Go, répartis comme suit :
- les 4 dernières heures de vidéo sur le disque SSD local, donc environ 40 Go ; ça me permet d'accéder très vite aux vidéos récentes ;
- le reste sur le NAS d'archivage, donc un peu moins de 200 Go.

J'archive également tous les événements vidéo d'alerte de Frigate pendant 15 jours ; il y en a peu, donc la taille est faible.

> 📎 **Pour aller plus loin** : le détail de mon système de stockage (le pool mergerfs, le script d'archivage, ma config Frigate) est dans un chapitre à part, que je poste en réponse sous cet article. <!-- lien chapitre 4a : à ajouter une fois le chapitre posté -->

## 4. Les flux

Frigate rediffuse les flux temps réel avec le serveur de streaming [go2rtc](https://go2rtc.org/). Pour moi, il apporte trois choses :
- rendre les flux facilement accessibles depuis internet sans exposer les caméras directement (on en reparle dans l'épisode 5),
- fournir facilement un format exploitable par un télésurveilleur, quelle que soit la marque de la caméra,
- ne pas surcharger les caméras.

Les flux rediffusés servent aussi au plugin Frigate, qui permet d'afficher les caméras dans Jeedom.

```
                réseau local (protégé correctement)                    internet
   ┌─────────────────────────────────────────────────────┐
   │                                                     │
   │  caméra 1 ─┐                                        │
   │  caméra 2 ─┤  une seule connexion                   │
   │  caméra 3 ─┼─ par caméra ─▶ ┌────────────────┐      │
   │  caméra 4 ─┤   (flux RTSP)  │ Frigate        │      │
   │  caméra 5 ─┤                │  + go2rtc      │──────┼──▶ télésurveilleur
   │  caméra 6 ─┘                │ (rediffusion)  │      │    (mur d'écrans)
   │                             └───────┬────────┘      │
   │                                     │               │
   │                                     ├──▶ enregistrement (SSD, puis NAS)
   │                                     └──▶ plugin Frigate dans Jeedom
   └─────────────────────────────────────────────────────┘
```

> 📎 **Pour aller plus loin** : la configuration des flux dans Frigate et go2rtc est détaillée dans un chapitre à part, que je poste en réponse sous cet article. <!-- lien chapitre 4b : à ajouter une fois le chapitre posté -->

Les caméras ne sont pas exposées en direct : elles passent derrière Frigate et go2rtc (qu'il faut eux-mêmes protéger, mais ce sera l'objet de l'épisode 5).

## 5. Les enregistrements, les détections, les Alertes

Mon premier choix a été d'enregistrer 24 h de vidéo en continu de toutes les caméras, de manière à pouvoir les consulter en cas d'événement. C'est ma base.

Ensuite, dans Frigate, vous avez 2 notions différentes : les Détections et les Alertes.
- Une **détection** correspond à tout objet reconnu et suivi par l'intelligence artificielle de Frigate, mais qui n'est pas jugé prioritaire. Pour la télésurveillance pure, vous n'êtes pas obligés d'utiliser la notion de détection, ni de les enregistrer : c'est optionnel.
- Une **alerte** est un événement prioritaire, elle doit être signalée. C'est cette notion d'alerte qu'utilise le [plugin *Télésurveillance*](https://market.jeedom.com/index.php?v=d&p=market_display&id=4740) : lorsqu'une alarme est déclenchée, le plugin déclenche dans Frigate un événement d'alerte (type « alarm ») avec un enregistrement vidéo correspondant au moment du déclenchement et à la caméra associée au déclencheur.

> 📎 **Pour aller plus loin** : ma configuration Frigate pour les enregistrements, les détections et les alertes est détaillée dans un chapitre à part, que je poste en réponse sous cet article. <!-- lien chapitre 4c : à ajouter une fois le chapitre posté -->

## 6. L'utilisation du plugin Frigate pour Jeedom

Le [plugin Frigate](https://community.jeedom.com/t/presentation-plugin-frigate/127014) détecte automatiquement les caméras présentes, l'utilisateur n'a rien de compliqué à faire.
Le plugin *Télésurveillance* s'en sert pour récupérer la liste des caméras : pour chaque zone du plugin Alarme, on choisit une caméra associée dans cette liste, de manière à pouvoir enregistrer une capture vidéo liée au déclenchement de l'alarme.

Pour déclencher l'enregistrement de type « alarm » dans Frigate, le plugin n'utilise pas le plugin Frigate mais directement l'API de Frigate.

![Pour chaque zone du plugin Alarme, on choisit une caméra Frigate dans une liste|690x390](liste%20cameras.png)

## 7. Ce que Frigate ne fait pas : détecter l'intrusion

Une anecdote : l'araignée sur sa toile que l'IA de la caméra avait prise pour mon chat. Là, j'ai compris que la détection sur les images, ça ne marche pas encore, et qu'il fallait se baser sur des détecteurs d'ouverture *physiques* : j'en ai donc installé sur les volets extérieurs et sur les fenêtres sans volets.

Ça a éliminé l'idée de faire de la détection d'intrusion par analyse vidéo (c'est un choix qu'on peut débattre : peut-être certains arrivent à faire une bonne détection d'intrusion dans Frigate, je suis preneur).

## 8. Et maintenant ?

J'ai maintenant six caméras qui voient la nuit, et un Frigate qui enregistre tout et rediffuse les flux. Les détecteurs d'ouverture déclenchent les alarmes, Frigate fournit les vidéos pour la levée de doute.

Reste une question : qu'est-ce que le télésurveilleur doit voir, et comment le lui montrer ? Pour que quelqu'un de l'extérieur puisse regarder, il va falloir lui ouvrir une porte, mais pas ouvrir mon réseau au monde entier, et c'est là que les choses se compliquent.

> ➡️ **Prochain épisode** : Montrer sans s'exposer.

---

**Le plugin « Télésurveillance »** transmet les alarmes de votre plugin Alarme Jeedom à une centrale de télésurveillance, avec un protocole normalisé que tous les télésurveilleurs connaissent. Il attend l'accusé de réception, vous prévient si l'envoi échoue, et envoie en continu des signaux de supervision pour que la centrale sache que le lien est vivant.

Il est en bêta : **essayez-le, dites-moi ce qui ne marche pas, ou faites-moi un retour.**

- Documentation : https://hlehoux2021.github.io/siadc09/fr_FR/
- GitHub : https://github.com/hlehoux2021/siadc09
- Market (bêta) : https://market.jeedom.com/index.php?v=d&p=market_display&id=4740
- Vos retours : en réponse sous cet article.
