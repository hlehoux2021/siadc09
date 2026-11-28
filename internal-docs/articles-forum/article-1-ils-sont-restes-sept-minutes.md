# Une Télésurveillance pour mon Jeedom (1/9) : Ils sont restés sept minutes

> **Une Télésurveillance pour mon Jeedom** est un retour d'expérience en 9 épisodes du projet qui m'a amené à créer mon 1er plugin pour Jeedom. J'ai une maison de campagne, vide toute la semaine et cambriolée deux fois. Je raconte comment j'ai relié mon Jeedom à de vrais télésurveilleurs : capteurs, caméras, Frigate, puis le plugin **Télésurveillance SIA DC-09** que j'ai créé pour faire le lien. Avec les détours et les échecs.
>
> Les épisodes : (1) Ils sont restés sept minutes · (2) Première ligne de défense · (3) Des yeux pour la nuit · (4) Frigate, chef d'orchestre · (5) Montrer sans s'exposer · (6) Le plugin, enfin · (7) Qui va surveiller ? · (8) La levée de doute · (9) Le chat peut dormir

---

## Une maison qui garde le silence

Ma maison de campagne, je n'y suis que le week-end. Du lundi au vendredi, elle est vide, à part mon chat des champs qui « monte la garde ». Il fait de son mieux, mais il dort au moins 16 heures par jour.

J'utilise Jeedom depuis 2017. J'ai appris petit à petit : les plugins, les scénarios, les virtuels, avec l'aide de la communauté. Pas besoin d'être technicien pour suivre cette histoire : je la raconte en utilisateur Jeedom, pas en programmeur.

## Deux cambriolages en huit ans

Sans conséquence grave, heureusement. Mais deux fois, c'est deux fois.

La première fois, j'ai réagi comme on le fait : j'ai renforcé certaines fermetures et posé des capteurs d'ouverture sur les volets.

La deuxième fois, c'est la porte d'entrée qui a été forcée. Et là, Jeedom m'a donné ce que je n'aurais jamais eu autrement : **l'heure d'arrivée et l'heure de départ des intrus. Ils sont restés sept minutes.**

Sept minutes, c'est très court. C'est aussi très long quand on pense à ce qu'on peut faire chez les gens pendant ce temps-là.

## Une alarme et puis

J'ai donc installé une alarme qui fait beaucoup de bruit. Sauf que c'est la campagne, je suis à l'entrée du village, il n'y pas grand monde. Une sirène qui hurle dans la nuit, ça effraie peut-être les cambrioleurs, mais ça ne prévient personne.

Mon problème n'était plus de détecter : Jeedom le fait très bien. Le problème, c'était **que personne ne regarde**. Entre le moment où une porte s'ouvre et le moment où je peux réagir, il peut se passer bien plus que sept minutes.

## L'idée : que quelqu'un regarde pour moi

J'ai alors voulu ajouter des caméras, et en y réfléchissant je me suis dit qu'il faudrait surtout que **quelqu'un puisse télésurveiller tout ça**. Un vrai télésurveilleur, un professionnel qui reçoit l'alarme, voit ce qui se passe et peut agir.

C'est en février 2026 que j'ai commencé à y réfléchir sérieusement. Une idée qui paraît simple, et qui m'a emmené beaucoup plus loin que prévu : des capteurs, des caméras, Frigate, un reverse proxy, un protocole de télésurveillance, des télésurveilleurs qui ne répondent pas, et au bout un plugin qui n'existait pas.

## Ce que je vous promets

Cette série raconte le chemin, étape par étape. Au bout, un scénario d'intrusion complet, simulé : un capteur se déclenche chez moi, un télésurveilleur reçoit l'alarme avec le clip vidéo de ce qui vient de se passer, et voit en direct mes caméras sur son mur d'écrans.

Il manquait une brique entre Jeedom et le télésurveilleur. C'est le plugin **Télésurveillance SIA DC-09**, que vous découvrirez à l'épisode 6, et que vous pouvez déjà essayer.

**Prochain épisode** : la première ligne de défense, avec les capteurs d'ouverture et le plugin Alarme.

---

**Le plugin "Télésurveillance" ** transmet les alarmes de votre plugin Alarme Jeedom à une centrale de télésurveillance, avec un protocole normalisé que tous les télésurveilleurs connaissent. Il attend l'accusé de réception, vous prévient si l'envoi échoue, et envoie en continu des signaux de supervision pour que la centrale sache que le lien est vivant.

Il est en bêta : **essayez-le, dites-moi ce qui ne marche pas, ou faites moi un retour.** 
Documentation : https://hlehoux2021.github.io/siadc09/fr_FR/ · 
GitHub : https://github.com/hlehoux2021/siadc09 · 
lien Market (bêta) : https://market.jeedom.com/index.php?v=d&p=market_display&id=4740 · 
Vos retours : en réponse sous cet article.
