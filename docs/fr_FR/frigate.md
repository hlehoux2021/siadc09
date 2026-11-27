# Conseils Frigate pour la télésurveillance

> 🧪 Version de test : ces conseils ont été vérifiés avec **Frigate 0.17** et le plugin Jeedom **Frigate**. Revérifiez-les si vous utilisez une autre version.

**En bref**

- siaDC09 peut joindre à l'alarme une **photo** et une **vidéo** Frigate de l'événement, pour la levée de doute par la centrale.
- Cette page décrit le mode **« Une adresse (URL) dans le message d'alarme »** : la centrale ouvre un lien vers votre Frigate. Elle explique aussi comment régler Frigate (objets suivis, snapshots, enregistrements, conservation).
- Si vous préférez que le plugin **dépose** la photo et la vidéo sur un serveur FTP/FTPS, lisez le guide [Dépôt de la photo et de la vidéo par FTP/FTPS](media-ftps.md). Les sections « Exposer Frigate » et le gabarit d'adresse ne vous concernent alors pas.

Le câblage côté Jeedom est décrit dans le [guide utilisateur](index.md#photos-et-vidéos-frigate-optionnel). Le format du lien (U ou V) dépend de votre centrale ; il se règle dans les options avancées de l'étape 2 de l'assistant.

**Sommaire**

1. [Comment siaDC09 choisit l'image](#comment-siadc09-choisit-limage)
2. [Deux accès différents à Frigate](#deux-accès-différents-à-frigate)
3. [Exposer Frigate à la centrale](#exposer-frigate-à-la-centrale)
4. [Objets suivis et labels](#objets-suivis-et-labels)
5. [Photos (snapshots)](#photos-snapshots)
6. [Enregistrements et durée de conservation](#enregistrements-et-durée-de-conservation)
7. [Caméras et zones](#caméras-et-zones)
8. [Délais](#délais)
9. [Exemple de configuration](#exemple-de-configuration)
10. [Vérifications](#vérifications)

---

## Comment siaDC09 choisit l'image

Dès que le capteur déclenche, la commande **Prefetch événement Frigate** (action immédiate) crée, sur la caméra de la zone, **un seul événement manuel** de **20 s**, avec enregistrement, sous le label `alarm`. Il n'y a **aucune recherche** d'événement réel et aucun classement : cet événement est la **seule source** de la photo, de la série de photos et de la vidéo.

| Étape | Ce qui se passe |
|-------|-----------------|
| Déclenchement du capteur | siaDC09 crée l'événement `alarm` (20 s) et mémorise son identifiant dans une **file par zone** |
| Alarme (BA, FA ou PA) | siaDC09 prend l'**identifiant le plus ancien** de la file de la zone, vieux de 120 s au plus, et le retire de la file |
| Désarmement | Toutes les files de l'équipement sont vidées |
| Création refusée ou Frigate injoignable | L'alarme part **sans média** |

Ce qui est joint dépend des cases cochées dans la carte **Levée de doute photo / vidéo** (étape 1 de l'assistant) : la **photo**, la **vidéo**, ou les deux.

**Prérequis Frigate** (voir [Enregistrements](#enregistrements-et-durée-de-conservation)) :

- **enregistrement continu**, avec au moins **1 à 2 minutes** de conservation ;
- **`pre_capture` à 10 s** : la série de photos commence 10 s avant le déclenchement. Si le début de l'événement n'est pas 10 s (à 1 s près) avant sa création, siaDC09 écrit un **avertissement** dans le log ;
- **délai de déclenchement de l'alarme d'au moins 30 s**, pour que les 30 photos existent au moment où l'alarme part.

**La photo ne retarde et ne bloque jamais l'alarme.** Si Frigate est injoignable ou lent, l'alarme part quand même, sans média.

## Deux accès différents à Frigate

siaDC09 utilise Frigate par **deux chemins distincts** :

| Qui | Adresse utilisée | Pour quoi |
|-----|------------------|-----------|
| Le démon siaDC09, sur votre réseau | L'**adresse et le port configurés dans le plugin Frigate** de Jeedom | Créer l'événement manuel et lire ses images |
| La centrale, depuis Internet | Le champ **Adresse de votre serveur Frigate** (étape 1 de l'assistant, carte **Levée de doute photo / vidéo**, groupe « Adresse pour la centrale ») | Afficher la photo et la vidéo |

Ce champ n'apparaît que si vous avez choisi « Une adresse (URL) dans le message d'alarme ». Exemple de saisie : `https://frigate.maison.fr`.

**Côté Jeedom (réseau local).** La capture forcée exige le rôle `admin` de Frigate. Frigate l'accorde d'office sur son port interne non authentifié (**5000**), et siaDC09 n'envoie jamais d'identifiants à Frigate. Si le plugin Frigate pointe vers le port authentifié (**8971**), la création est refusée : siaDC09 écrit un avertissement dans le log et l'alarme part sans média. Le plugin Frigate doit donc utiliser le port 5000, **joignable uniquement depuis votre réseau local**.

**Côté centrale (Internet).** La centrale ouvre des adresses de la forme :

```
<adresse Frigate>/api/events/<id de l'événement>/snapshot.jpg
<adresse Frigate>/api/events/<id de l'événement>/clip.mp4
```

Il faut donc un accès depuis Internet, **authentifié**, à ces deux chemins. C'est l'objet de la section suivante.

## Exposer Frigate à la centrale

Cette section ne concerne que le transport par adresse. Frigate donne accès à vos caméras, et à l'intérieur de votre maison. Exposez-le avec prudence :

- **N'exposez jamais le port 5000 sur Internet.** Il n'a aucune authentification et donne le rôle `admin` à tout le monde.
- **Passez par un reverse-proxy en HTTPS** (Caddy, Nginx, Traefik, Nginx Proxy Manager…), avec un certificat valide (Let's Encrypt). Ne redirigez pas un port de votre box directement vers Frigate.
- **Exigez une authentification** : soit l'authentification de Frigate (port 8971), soit celle du reverse-proxy. Ne laissez pas l'accès anonyme.
- **Créez un compte dédié à la centrale**, avec le rôle `viewer` (lecture seule) si vous utilisez l'authentification de Frigate. Ne lui donnez pas votre compte administrateur : vous pourrez ainsi lui retirer l'accès sans toucher au vôtre.
- **Limitez ce qui est exposé.** Si votre reverse-proxy le permet, n'ouvrez à la centrale que les chemins `/api/events/*/snapshot.jpg` et `/api/events/*/clip.mp4`, pas l'interface complète ni le flux en direct.
- **Filtrez par adresse IP** si la centrale vous communique les adresses d'où elle se connecte.
- **Tenez Frigate et le reverse-proxy à jour.**

**Les identifiants ne sont jamais stockés dans le gabarit d'adresse.** Si votre reverse-proxy en demande, l'adresse contient des **marqueurs littéraux** à la place des identifiants, par exemple :

```
https://<user>:<pass>@frigate.example.org/
https://frigate.example.org/?accesstoken=<token>
```

Choisissez la forme que votre reverse-proxy accepte. Vous communiquez les vrais identifiants à la centrale par un autre moyen ; c'est elle qui remplace les marqueurs. **N'écrivez jamais un vrai mot de passe dans cette adresse** : elle part en clair dans chaque trame d'alarme.

> Cette règle ne vaut que pour l'adresse. Le mot de passe d'un serveur FTP/FTPS, lui, est enregistré dans Jeedom : voir [media-ftps.md](media-ftps.md#secrets-et-sécurité-du-compte).

## Objets suivis et labels

Les objets suivis (`objects.track`) ne servent plus à choisir l'image : siaDC09 ne cherche plus d'événement réel, il crée son propre événement `alarm`. Ces réglages restent utiles pour vos propres besoins Frigate.

- **N'ajoutez pas `alarm` à `objects.track`.** Ce n'est pas un objet du modèle : Frigate le supprimerait de la liste. Le label `alarm` n'est utilisé que pour les événements manuels de siaDC09, et Frigate l'accepte tel quel.

Chaque déclenchement crée un événement **manuel** (`api`) de label `alarm`, qui est la seule source de la photo, de la vidéo et de la série de photos. Frigate le garde dans ses archives.

## Photos (snapshots)

- **Activez les snapshots** (`snapshots.enabled: true`), globalement ou pour chaque caméra reliée à une zone. Sans snapshot, l'événement `alarm` n'a pas de photo à retrouver.
- Pour une image lisible par un opérateur : `clean_copy: true`. Vous pouvez désactiver `bounding_box` (le cadre de détection) et `timestamp` ; les deux conviennent.
- **Durée de conservation** : la centrale doit pouvoir ouvrir le lien **pendant son traitement de l'alarme, et plus tard** en cas de litige. Réglez `snapshots.retain` en conséquence, label par label. La clé `objects` accepte aussi `alarm`, pour garder les captures forcées :

```yaml
snapshots:
  enabled: true
  clean_copy: true
  retain:
    default: 7
    objects:
      person: 15
      alarm: 15
```

## Enregistrements et durée de conservation

La vidéo jointe (`clip.mp4`) n'existe que si Frigate **enregistre** la caméra :

- **Activez l'enregistrement** (`record.enabled: true`) sur chaque caméra reliée à une zone.
- **Les captures forcées `alarm` sont toujours classées en « alertes »** par Frigate, quel que soit `review.alerts.labels`. Leur vidéo suit donc `record.alerts.retain`.
- Donnez à `record.alerts.retain.days` une durée cohérente avec celle des photos, par exemple 15 jours.
- **`pre_capture: 10`** (10 s) est requis : la série de photos part 10 s avant le déclenchement. Un autre réglage donne un avertissement dans le log.
- Gardez l'**enregistrement continu** au moins **1 à 2 minutes** : les photos sont lues dans l'enregistrement.

La vidéo de l'événement `alarm` n'est complète qu'après ses 20 s. Juste après le déclenchement, elle est **partielle**, voire pas encore disponible ; en dépôt FTP/FTPS, le démon l'attend (voir [media-ftps.md](media-ftps.md)).

> En dépôt FTP/FTPS, la copie se trouve sur votre serveur : la conservation Frigate importe moins. L'enregistrement (`record.enabled`) reste toutefois nécessaire pour la vidéo. Voir [media-ftps.md](media-ftps.md).

## Caméras et zones

- **Une caméra par zone**, cadrée **serré sur l'accès protégé** de la zone (porte, fenêtre, portail), plutôt qu'un plan large de tout le jardin. Un cadrage serré donne des images qui correspondent vraiment à l'intrusion.
- Le nom de caméra utilisé est celui de **Frigate** (repris par le plugin Frigate lors de la création de l'équipement caméra). Si vous renommez une caméra dans Frigate, vérifiez que l'équipement caméra du plugin Frigate porte bien le nouveau nom, puis revérifiez la configuration de l'assistant.
- Une caméra partagée entre deux zones fonctionne : chaque zone a sa propre file d'événements. Si deux déclenchements successifs ont lieu dans la même zone, les alarmes reprennent les événements dans l'ordre.

## Délais

- Le **Prefetch** doit être câblé en **action immédiate** : il part au premier capteur, pendant le délai de déclenchement de l'alarme. Le câblage est décrit dans le [guide utilisateur](index.md#photos-et-vidéos-frigate-optionnel).
- Le délai de déclenchement de l'alarme doit être **d'au moins 30 s** : la série de 30 photos est lue dans l'enregistrement, donc doit exister quand l'alarme part. Avec un délai plus court, la série est incomplète.
- Un événement reste utilisable **2 minutes** dans la file. Si l'alarme part plus de 2 minutes après le premier capteur, elle part sans média. Seul le **désarmement** vide les files.

## Exemple de configuration

Extrait à adapter, pour une caméra `entree` reliée à une zone :

```yaml
objects:
  track: [person, car, dog, cat]
  filters:
    person:
      min_score: 0.65
      threshold: 0.8

snapshots:
  enabled: true
  clean_copy: true
  retain:
    default: 7
    objects:
      person: 15
      alarm: 15

record:
  enabled: true
  alerts:
    pre_capture: 10
    post_capture: 5
    retain:
      days: 15
      mode: all
  detections:
    retain:
      days: 7
      mode: motion

review:
  alerts:
    labels: [person, car]

cameras:
  entree:
    # ffmpeg, detect… selon votre installation
    snapshots:
      enabled: true
    record:
      enabled: true
```

## Vérifications

Avant de compter sur les médias, faites un essai coordonné avec votre centrale :

1. Déclenchez la zone (en prévenant la centrale). Dans Frigate, vérifiez qu'un événement **`alarm`** apparaît sur la caméra de la zone. S'il manque, regardez le log `siaDC09_daemon` : un refus de création veut dire que le plugin Frigate n'utilise pas le port 5000.
2. Vérifiez le lien envoyé. En niveau de log **Debug**, le log `siaDC09` indique l'adresse média résolue (`résolu media_url=…`).
3. Ouvrez vous-même ce lien **depuis l'extérieur de votre réseau** (téléphone en 4G par exemple), en remplaçant les marqueurs par les identifiants de la centrale : la photo doit s'afficher, et l'accès sans identifiants doit être refusé.
4. Demandez à la centrale de confirmer qu'elle voit la photo et la vidéo depuis sa console.
