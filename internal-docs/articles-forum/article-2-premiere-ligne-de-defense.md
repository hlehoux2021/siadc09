# Une Télésurveillance pour mon Jeedom (2/9) : Première ligne de défense

> **Une Télésurveillance pour mon Jeedom** est un retour d'expérience en 9 épisodes du projet qui m'a amené à créer mon 1er plugin pour Jeedom. J'ai une maison de campagne, vide toute la semaine et cambriolée deux fois. Je raconte comment j'ai relié mon Jeedom à de vrais télésurveilleurs : capteurs, caméras, Frigate, puis le plugin **Télésurveillance SIA DC-09** que j'ai créé pour faire le lien. Avec les détours et les échecs.
>
> Les épisodes : (1) Ils sont restés sept minutes · (2) Première ligne de défense · (3) Des yeux pour la nuit · (4) Frigate, chef d'orchestre · (5) Montrer sans s'exposer · (6) Le plugin, enfin · (7) Qui va surveiller ? · (8) La levée de doute · (9) Le chat peut dormir

---

Dans l'article précédent, je vous racontais les circonstances qui m'ont conduit à renforcer petit à petit les dispositifs de surveillance de ma maison de campagne jusqu'à me lancer dans l'écriture d'un plugin faisant la connexion avec un centre de télésurveillance ; suivons un peu le fil de ces ajouts à Jeedom.

## 1. La première ligne de défense

Comme beaucoup d'utilisateurs de Jeedom, j'ai commencé par l'utiliser (en 2017) pour allumer les lumières ; puis ensuite j'ai piloté la vieille chaudière pour l'allumer en fonction de mes dates de présence grâce au plugin Agenda, en apprenant les concepts de base : les objets, commandes, virtuels et scénarios.

Après le premier cambriolage j'ai renforcé la porte coulissante du garage par laquelle ils étaient entrés et puis j'ai commencé à installer des capteurs sur les volets et les ouvrants pour détecter une ouverture anormale.

C'est là que j'ai découvert le plugin Alarme et que je me suis familiarisé avec la notion de Zone qui permet de regrouper l'alerte d'un ensemble de capteurs.

## 2. La deuxième fois : ils sont entrés quand même

Bon c'est bête, la deuxième fois ils sont passés… par la porte d'entrée, en forçant la serrure 3 points que je croyais solide.

Il y avait des capteurs (déjà pour allumer la lumière) qui ont détecté l'ouverture et leur départ, j'ai eu des notifications Jeedom, sauf que c'était au milieu de la nuit et que j'étais loin.

<!-- IMAGE : capture de la notification Jeedom Connect reçue la nuit (glisser dans l'éditeur, taille conseillée |300x) -->

Jeedom m'a donné l'heure d'arrivée et de départ des intrus - heureusement il n'y avait rien à prendre et ils ne sont pas restés longtemps.

## 3. L'alarme, pour dissuader

Après ça, j'ai commencé par réparer la porte, et je me suis dit que déjà mes capteurs, c'était quand même un bon début, puisqu'ils avaient détecté.

Du coup j'ai mis une alarme qui fait beaucoup de bruit.

### Le choix de l'alarme

Plutôt que d'installer une sirène zwave ou zigbee que je trouvais un peu light, j'ai décidé d'installer une vraie grosse sirène d'alarme en extérieur, plus une sirène interne. J'ai choisi un modèle classique reconnu dans la communauté des installateurs d'alarme : ALTEC SIRUS, marque française.

| ALTEC SIRUS | Pilotage |
|---|---|
| <img src="https://www.altec-atls.fr/images/product/t/altec-atls-sirene-exterieure-sirus-face-322x322.png" width="200"><br><sub>Photo : Altec</sub> | La sirène est pilotée par un double switch zigbee qui permet de commander :<br>• l'armement/désarmement de la sirène avec le flash qui clignote pour le signaler,<br>• le déclenchement avec le puissant flash LED et la sirène hurlante. |

Pour faire bonne mesure, j'ai aussi installé une sirène puissante à l'intérieur, c'est un argument pour convaincre un intrus de ne pas rester.

Vous avez 2 excellents articles sur le community :

https://community.jeedom.com/t/domotisation-dune-sirene-exterieure-filaire/142175

https://community.jeedom.com/t/sirene-exterieure-a-domotiser/97468

> **Note :** dites-moi si vous voulez un article sur l'installation de la sirène.

## 4. Le plugin Alarme : mon usage

Alors pour avoir une alarme un peu efficace, on peut sans doute faire avec des scénarios, mais il y a le plugin Alarme de Loïc qui fait le job bien plus facilement - J'en profite pour remercier Loïc et Jeedom pour ce plugin qui pour quelques minuscules euros permet de piloter tout ça aussi bien qu'une centrale d'alarme beaucoup plus chère.

<!-- IMAGE : capture de l'écran du plugin Alarme (modes), pleine largeur -->

## 5. Ce que mon alarme sait : où et quand

L'important, par contre c'est de bien définir ses zones d'alarme pour avoir une information utile. Après différents essais, voici ce que j'ai fini par définir :

| Type de zone | Capteurs | Exemples |
|---|---|---|
| **Périmétriques** (tout le pourtour de la maison) | capteurs d'ouverture sur les volets et fenêtres ; capteurs de vibration sur les ouvertures sans volet utile | Entrée Nord, Sud, Est, Ouest… |
| **Intérieures** (une par pièce) | capteurs volumétriques | Cuisine, Salon, Entrée… |

Chaque zone périmétrique correspond à 1 ou 2 ouvertures proches (on verra que c'est utile ensuite pour les caméras). Les capteurs de vibration, par exemple sur la porte d'entrée, permettent de déclencher avant l'intrusion effective.

<!-- IMAGE : plan de la maison avec les zones, ou capture de l'écran des zones du plugin Alarme -->

### Deux astuces avec les capteurs

> **Astuce 1 : regrouper 2 capteurs en un seul**, pour n'avoir l'alerte que si les 2 s'activent en même temps.
> Créez un « capteur Virtuel » (avec le plugin du même nom), et une commande info virtuelle dont la valeur est :
>
> ```
> #[Piece][Capteur1][presence]# AND #[Piece][Capteur2][presence]#
> ```
>
> Je trouve que c'est surtout utile pour les capteurs de mouvement, qui peuvent se déclencher de manière intempestive (rarement, mais c'est très gênant). En comparaison, je trouve les capteurs d'ouverture simples, à aimant, fiables.

> **Astuce 2 : déclencher si au moins 2 capteurs sur N se déclenchent**
> Créez 1 capteur virtuel avec 2 commandes info :
> - une qui compte combien de capteurs sont déclenchés, nommée Total :
>
> ```
> #[Piece][Capteur1][presence]# + #[Piece][Capteur2][presence]# + #[Piece][Capteur3][presence]# + ...
> ```
>
> - une Présence, de valeur :
>
> ```
> #[Piece][Capteur Virtuel][Total]# > 1
> ```
>
> Typiquement, je fais une zone « rez-de-chaussée » avec ce capteur virtuel. Comme cela, vous avez une bonne détection en évitant les faux déclenchements d'un capteur isolé.

## 6. Il me faut des yeux, puis quelqu'un qui veille

Au total, avec des capteurs, des zones bien définies, une alarme externe, et le plugin Alarme, je sais maintenant où et quand une tentative d'intrusion se déroule, et je déclenche l'alarme localement, et tout ça avec Jeedom sans acheter des équipements propriétaires coûteux ou payer des abonnements excessifs.

Mais je ne sais toujours pas **ce qui** se passe : un chat, un volet mal fermé, ou de vrais intrus ? Et quand on est loin, on ne peut pas venir vérifier sur place rapidement. Il me faut donc des yeux. Et ensuite, pour pouvoir dormir la nuit, il me faut aussi quelqu'un qui regarde pour moi : une télésurveillance.

**Prochain épisode** : des yeux pour la nuit, les caméras.

---

**Le plugin « Télésurveillance »** transmet les alarmes de votre plugin Alarme Jeedom à une centrale de télésurveillance, avec un protocole normalisé que tous les télésurveilleurs connaissent. Il attend l'accusé de réception, vous prévient si l'envoi échoue, et envoie en continu des signaux de supervision pour que la centrale sache que le lien est vivant.

Il est en bêta : **essayez-le, dites-moi ce qui ne marche pas, ou faites-moi un retour.**

- Documentation : https://hlehoux2021.github.io/siadc09/fr_FR/
- GitHub : https://github.com/hlehoux2021/siadc09
- Market (bêta) : https://market.jeedom.com/index.php?v=d&p=market_display&id=4740
- Vos retours : en réponse sous cet article.
