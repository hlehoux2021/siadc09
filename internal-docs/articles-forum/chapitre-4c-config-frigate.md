# Une Télésurveillance pour mon Jeedom - chapitre détaillé de l'épisode 4 : ma configuration Frigate

<!-- Chapitre à poster dans le fil de l'épisode 4 (Frigate, chef d'orchestre). Il détaille la section « Les enregistrements, les détections, les Alertes » de l'article, avec des extraits du config.yml. -->

## Avertissement

Je ne suis pas un expert de Frigate : voici ce qui marche chez moi, à adapter. <!-- à compléter : version de Frigate utilisée -->

Je ne montre ici que les parties qui concernent les enregistrements, les détections et les alertes. Le reste de mon fichier (accès extérieur, authentification, MQTT) n'est pas dans ce chapitre.

## Les enregistrements

```yaml
record:
  enabled: true
  motion:
    days: 0
  continuous:
    days: 1
  alerts:
    retain:
      days: 15
      mode: all
    pre_capture: 5      # secondes
    post_capture: 5
  detections:
    retain:
      days: 7
      mode: motion
    pre_capture: 10     # secondes
    post_capture: 10
```

- **`continuous: days: 1`** : je garde 24 h d'enregistrement en continu de toutes les caméras. C'est ma base.
- **`motion: days: 0`** : je ne garde pas d'enregistrement « sur mouvement » à part. Mes caméras extérieures voient du mouvement en permanence : ce serait du continu sans le dire.
- **`alerts`** : les alertes sont conservées 15 jours, avec 5 secondes avant et 5 secondes après l'événement.
- **`detections`** : les détections (non prioritaires) sont conservées 7 jours, avec 10 secondes avant et après.

Ces durées dimensionnent l'espace sur le NAS. Le disque local, lui, ne garde que les 4 dernières heures (c'est le script d'archivage qui s'en charge, décrit dans le chapitre sur le stockage).

## Les objets suivis, les alertes et les détections

```yaml
objects:
  track:
    - person
    - car
    - dog
    - cat
    - bird
  filters:
    person:
      min_score: 0.65   # pour commencer à suivre
      threshold: 0.8    # pour déclencher un événement
      max_ratio: 0.85
      min_ratio: 0.2
      min_area: 2500
      max_area: 30000
    car:
      min_score: 0.7
      threshold: 0.8
    dog:
      min_score: 0.7
      threshold: 0.8
    cat:
      min_score: 0.7
      threshold: 0.8

review:
  alerts:
    labels:
      - person
      - car
      - alarm
  detections:
    labels:
      - dog
      - cat
```

- **`objects`** : les objets que Frigate suit, avec des seuils de confiance : `min_score` pour commencer à suivre un objet, `threshold` pour déclencher un événement.
- **`review`** : c'est ce qui sépare les **alertes** (personnes, voitures, et `alarm`) des **détections** (chiens, chats). `alarm` est l'événement que crée le plugin *Télésurveillance* quand une alarme se déclenche.

## Les captures (snapshots)

```yaml
snapshots:
  enabled: true
  timestamp: false
  bounding_box: false
  crop: false
  retain:
    default: 7          # jours
    objects:
      person: 15
      car: 3
      alarm: 15         # événements déclenchés par une alarme
```

Les clés sous `objects` sont les noms d'objets du modèle de détection (`person`, `car`), pas des noms libres : une clé inconnue est ignorée sans erreur. `alarm` fait exception : c'est le nom de l'événement créé par une alarme.

## La détection activée seulement quand l'alarme est armée

Le paramètre `detect: enabled` se bascule à chaud, par MQTT ou depuis l'interface de Frigate, quel que soit ce qui est écrit dans le fichier. Chez moi, **Jeedom active la détection quand l'alarme est armée et la coupe au désarmement**. Elle est donc éteinte hors alarme : c'est voulu, ce n'est pas un défaut à « réparer ». Le fichier porte la valeur « alarme armée » (`true`).

<!-- à compléter : confirmer ce paragraphe, qui vient de vos commentaires dans le config.yml ; est-ce cohérent avec « je n'utilise pas la détection pour la télésurveillance » (section 1 de l'article) ? -->

## Pièges

- **Les clés de `snapshots.retain.objects`** sont des noms d'objets du modèle : une faute de frappe est ignorée sans message, la durée par défaut s'applique alors.
- **Frigate refuse de démarrer** si `detect: enabled` est à `true` alors que le mouvement (`motion`) est désactivé. Ici, `motion` n'est pas précisé, donc il est actif par défaut.

<!-- à compléter : vos autres pièges -->
