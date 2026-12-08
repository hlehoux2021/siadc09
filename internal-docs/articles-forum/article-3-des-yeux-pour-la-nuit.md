# Une Télésurveillance pour mon Jeedom (3/9) : Des yeux pour la nuit

> **Une Télésurveillance pour mon Jeedom** est un retour d'expérience en 9 épisodes du projet qui m'a amené à créer mon 1er plugin pour Jeedom. J'ai une maison de campagne, vide toute la semaine et cambriolée deux fois. Je raconte comment j'ai relié mon Jeedom à de vrais télésurveilleurs : capteurs, caméras, Frigate, puis le plugin **Télésurveillance SIA DC-09** que j'ai créé pour faire le lien. Avec les détours et les échecs.
>
> Les épisodes : (1) Ils sont restés sept minutes · (2) Première ligne de défense · (3) Des yeux pour la nuit · (4) Frigate, chef d'orchestre · (5) Montrer sans s'exposer · (6) Le plugin, enfin · (7) Qui va surveiller ? · (8) La levée de doute · (9) Le chat peut dormir

---

Dans l'épisode précédent, j'en étais à ce constat : mes capteurs et mon alarme savent **où** et **quand**, mais pas **ce qui** se passe. Il me faut des yeux.

## 1. Pourquoi des caméras

D'abord pour **dissuader** : des caméras bien visibles, avec une lumière rouge qui dit bien que c'est surveillé, et un sticker de télésurveillance à l'entrée du jardin, ça peut suffire à faire changer d'avis un visiteur qui hésite.

Il y a aussi un intérêt purement technologique, je ne vais pas le nier : c'est ce qui est vraiment plaisant avec Jeedom. Et l'envie, tout simplement, de pouvoir **jeter un œil sur ce qui se passe chez moi**, même quand je suis loin (sans oublier mon chat, qui « garde » la maison).

## 2. Pas de système propriétaire

J'ai vite vu que les fabricants d'alarmes et beaucoup de télésurveilleurs vendent ou louent au "grand public" leurs caméras avec une « détection IA » soi-disant intelligente, à un prix exagéré pour la qualité, et qu'elles ne parlent bien souvent qu'à leur propre cloud.

Or Jeedom a de très bons plugins pour gérer les caméras. J'ai donc choisi de m'orienter vers des caméras **non spécifiques à un système d'alarme** : des caméras « normales », que Jeedom sait piloter, et qui ne m'enferment chez personne - c'est plus de travail que payer un installateur, mais avec Jeedom, tout est possible.

Attention, ça ne veut pas dire acheter une chinoiserie à 10 balles !

## 3. Combien et où

Je me suis vite rendu compte qu'**une seule caméra ne suffirait pas** : une maison, ça a quatre côtés, avec des ouvertures partout, dont la porte d'entrée.

J'en ai donc installé **six** :
- une par face : nord (côté entrée), sud (côté jardin), est et ouest (côté garage) ;
- une au porche, devant la porte d'entrée ;
- une dans le garage, au sous-sol.

Les caméras des façades et du porche filment les ouvertures, volets, fenêtres et porte, celles que mes capteurs protègent déjà : chacune en couvre environ deux ou trois. Elles sont fixées sous les avancées de toit, à l'abri de la pluie. J'aurais pu en mettre deux au nord et au sud, qui sont les côtés longs de la maison, mais c'était du budget et surtout du câblage en plus.

La sixième, dans le garage au sous-sol, a une autre mission : elle voit mon chat entrer et sortir par la chatière. C'est là qu'il dort et qu'est le distributeur de croquettes.

Pour l'instant, je n'ai pas mis de caméra dans les pièces de vie. C'est un choix : je trouve que les caméras dehors sont déjà bien assez intrusives. Pour la petite histoire, elles ont filmé le chien de mon fils, la nuit, en train de déchiqueter les coussins du salon de jardin qu'on n'avait pas rangés !

## 4. Le réseau PoE

Avant de choisir un modèle de caméra, il fallait décider comment les alimenter et les relier. Et là, une solution s'est imposée : le **PoE** (Power over Ethernet). Un seul câble Ethernet apporte à la fois les données et l'alimentation : pas de prise électrique à trouver près de chaque caméra, donc moins de fils, et ce câble court sous les avancées de toit, discret.

Autre avantage : le PoE me paraît nettement **plus fiable que le Wi-Fi**. Un câble ne décroche pas quand le voisin change de box, et une caméra de sécurité doit répondre justement le jour où il se passe quelque chose. Mes caméras PoE sont d'ailleurs sur un réseau de prod isolé du reste de la maison.

Cinq de mes caméras sont en PoE, garage compris. Le porche fait exception : il est en Wi-Fi.

### À quoi sert le switch PoE

Le « switch » est le boîtier central sur lequel on branche tous les câbles. Le switch PoE a une particularité : il envoie le courant dans le câble en même temps que les données.

Pour une grande maison, un seul switch au milieu ferait une pieuvre, avec de très grandes distances de câble. Mieux vaut raisonner **par zones** : un switch pour chaque zone, et un injecteur pour une caméra qui serait seule dans son coin. Chez moi, ça donne **2 switchs et 2 injecteurs**.

```
                    câble Ethernet (données + courant)

                 ┌── Switch PoE 1 ──┬── caméra côté Sud
                 │   (zone 1)       └── caméra côté Est
   Box ──────────┤
                 ├── Switch PoE 2 ──┬── caméra côté Nord
                 │   (zone 2)
                 │
                 ├── Injecteur PoE ──── caméra isolée Ouest
                 └── Injecteur PoE ──── caméra isolée Garage
```

<!-- PHOTO : le switch PoE, pour ceux qui n'en ont jamais vu ; et si possible une caméra avec son câble Ethernet unique -->

Il faut donc des caméras compatibles PoE, mais heureusement c'est très courant.

### Mes conseils pour le switch

- **D'occasion**, comptez environ 20 € sur Leboncoin.
- Prenez un switch **Gigabit** et évitez les très anciens modèles 10/100 Mégas : ils ne sont que quelques euros moins chers.
- Vérifiez la **puissance électrique** du switch : elle doit suffire à alimenter plusieurs caméras à la fois. Exemple : le switch PoE 8 ports Gigabit D-Link DGS-1008P, à 21 € livré.
- Vérifiez le **cable électrique 220V** , qu'il soit bien fourni (certains switch sont fait pour être alimentés en 48V continu et pas en 220V)


Et pour **une caméra isolée**, il existe une alternative au switch : l'**injecteur PoE**, un petit boîtier qui ajoute le courant dans le câble.
Attention ici aussi de bien prendre un ijecteur qui se branche sur le 220V et qui produit du 48V continu (pas du 12V!)
<!-- PHOTO : un injecteur PoE -->

<!-- Sections 5 à 6 à rédiger, une par une : 5 quoi acheter (dôme, tourelle, bullet, infrarouge) ; 6 bilan et chute vers Frigate -->

---

**Le plugin « Télésurveillance »** transmet les alarmes de votre plugin Alarme Jeedom à une centrale de télésurveillance, avec un protocole normalisé que tous les télésurveilleurs connaissent. Il attend l'accusé de réception, vous prévient si l'envoi échoue, et envoie en continu des signaux de supervision pour que la centrale sache que le lien est vivant.

Il est en bêta : **essayez-le, dites-moi ce qui ne marche pas, ou faites-moi un retour.**

- Documentation : https://hlehoux2021.github.io/siadc09/fr_FR/
- GitHub : https://github.com/hlehoux2021/siadc09
- Market (bêta) : https://market.jeedom.com/index.php?v=d&p=market_display&id=4740
- Vos retours : en réponse sous cet article.
