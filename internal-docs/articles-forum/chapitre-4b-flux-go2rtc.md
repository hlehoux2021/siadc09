# Les flux temps-réel, Frigate et go2rtc

<!-- Chapitre à poster dans le fil de l'épisode 4 (Frigate, chef d'orchestre). Il détaille la section « Les flux » de l'article. -->

## À quoi servent les flux

Frigate récupère les flux RTSP de mes 6 caméras et les rediffuse en temps réel avec le serveur de streaming [go2rtc](https://go2rtc.org/). C'est cette rediffusion que je mets à disposition du télésurveilleur, sans exposer directement mes caméras sur internet.

## Pourquoi go2rtc

Pour moi, il apporte trois choses :
- rendre les flux facilement accessibles depuis internet sans exposer les caméras directement,
- fournir facilement un format exploitable par un télésurveilleur, quelle que soit la marque de la caméra,
- ne pas surcharger les caméras.

Les flux rediffusés servent aussi au plugin Frigate, qui permet d'afficher les caméras dans Jeedom.

<!-- à compléter : le relais (« une seule connexion par caméra, le flux est dupliqué pour chaque lecteur ») est dans le schéma de l'article ; à confirmer et à détailler ici si vous le souhaitez -->

<!-- à compléter : conversions faites par go2rtc (ex. H.265 vers H.264, audio) : à confirmer sur vos caméras avant d'écrire -->

```
  caméra 1 ─┐
  caméra 2 ─┤  une seule connexion
  caméra 3 ─┼─ par caméra ─▶ Frigate + go2rtc ─┬──▶ enregistrement
  caméra 4 ─┤   (flux RTSP)   (rediffusion)    ├──▶ plugin Frigate dans Jeedom
  caméra 5 ─┤                                  └──▶ télésurveilleur (mur d'écrans)
  caméra 6 ─┘
```

## Activer le flux RTSP d'une caméra

Sur une caméra Reolink, le flux RTSP est désactivé par défaut sur les modèles récents : il faut l'activer manuellement dans les paramètres réseau avancés, avec le logiciel PC Reolink Client, l'application mobile ou l'interface web de la caméra.

Avec l'application mobile Reolink : *Paramètres (engrenage) > Plus de fonctionnalités > Paramètres réseau avancés > Paramètres du serveur*. Une fois dans ce menu :
1. Cochez la case **RTSP** pour l'activer (vérifiez que le port indiqué est bien le 554).
2. Cliquez sur Enregistrer (ou Appliquer).

<!-- à compléter : la suite des étapes (il n'y en a qu'une dans le texte), le format de l'URL RTSP d'une Reolink, et celui d'une TP-Link Vigi et de la Lumus Wi-Fi si ils diffèrent -->

## La configuration dans Frigate et go2rtc

Voici un exemple pour une caméra, en deux parties du fichier `config.yml` de Frigate.

**1. Le flux, dans la section `go2rtc` :**

```yaml
go2rtc:
  streams:
    camera1_main:
      - rtsp://{FRIGATE_RTSP_USER}:{FRIGATE_RTSP_PASSWORD}@<IP-de-la-caméra>:554/stream1
```

On donne un nom au flux (ici `camera1_main`), et l'adresse RTSP de la caméra : l'identifiant et le mot de passe, l'adresse IP, le port (554) et le chemin du flux (`stream1`, qui dépend du modèle de caméra). C'est go2rtc qui se connecte à la caméra avec cette adresse, et qui rediffuse ensuite le flux sous ce nom.

Les identifiants ne sont pas écrits en clair dans le fichier : `{FRIGATE_RTSP_USER}` et `{FRIGATE_RTSP_PASSWORD}` sont des variables, définies dans l'environnement de Frigate. Chez moi, elles sont dans un fichier d'environnement, `/etc/frigate.env` :

```
# Frigate substitutes these into config.yml wherever a {FRIGATE_*} placeholder
# appears. Values are UNQUOTED on purpose: systemd's EnvironmentFile strips
# surrounding quotes but Docker Compose's env_file does not, so quotes would end
# up inside the password. None of these values contain a space or '#', so plain
# is safe.
#
# RTSP credentials for the camera.
FRIGATE_RTSP_USER=frigate
FRIGATE_RTSP_PASSWORD=**************
```

Les valeurs sont écrites **sans guillemets** : systemd les enlèverait, mais pas Docker Compose, et les guillemets se retrouveraient alors dans le mot de passe.

> 💡 **Astuce** : sur la caméra, créez un compte dédié aux flux, plutôt que d'utiliser le compte administrateur. Choisissez un mot de passe long, avec des lettres et des chiffres, et **évitez les caractères spéciaux**.

**2. La caméra, dans la section `cameras` :**

```yaml
cameras:
  camera1:
    enabled: true
    ffmpeg:
      inputs:
        - path: rtsp://127.0.0.1:8554/camera1_main
          input_args: preset-rtsp-restream
          roles:
            - record
    live:
      streams:
        Stream 1: camera1_main
```

<!-- à compléter : une phrase d'explication (Frigate lit le flux depuis go2rtc sur 127.0.0.1:8554, et pas directement depuis la caméra : c'est ce qui limite à une connexion par caméra) -->

## L'adresse que voit le télésurveilleur

Frigate rediffuse chaque flux déclaré dans la section `go2rtc`, sous son nom : `rtsp://ADRESSE_DE_FRIGATE:8554/nom_du_flux`. Avec l'exemple ci-dessus, c'est `rtsp://ADRESSE_DE_FRIGATE:8554/camera1_main`. C'est le nom du flux qui compte, pas celui de la caméra.

<!-- à compléter : ce que vous donnez au télésurveilleur (adresse, port, nom des 6 flux) ; la protection de cet accès est traitée à l'épisode 5 -->

## Pièges de sécurité à éviter absolument

Pour que le télésurveilleur voie le direct de vos caméras, le flux rediffusé doit être joignable depuis internet. C'est là que les erreurs sont les plus graves :

1. **Il faut ouvrir le port 8554 sur la box.** C'est le port de la rediffusion RTSP de Frigate : sans une redirection de port (NAT) sur la box, le télésurveilleur n'atteint rien.
2. **Il faut rediriger ce port vers Frigate**, et seulement vers lui : pas vers une caméra. Le but de tout ce montage est justement que les caméras ne soient jamais exposées. <!-- à compléter : comment vous avez réglé la redirection (adresse fixe pour la machine de Frigate ?) -->
3. **Il ne faut pas exposer Frigate sans une authentification sérieuse.** Une interface Frigate ouverte sur internet donne un accès anonyme à vos caméras et à vos enregistrements. C'est le sujet de l'épisode suivant.
4. **Il faut bloquer le port 5000.** <!-- à compléter : pourquoi (c'est le port de l'interface et de l'API de Frigate, sans authentification) et comment vous le bloquez (pare-feu de la box, de Proxmox, de Frigate ?) -->

> ⚠️ Rediriger le 8554 vers Frigate ne suffit pas : vérifiez de l'extérieur de chez vous (depuis le réseau mobile de votre téléphone, par exemple) que le 5000 et les caméras ne sont **pas** joignables.

<!-- à compléter : vos autres pièges, s'il y en a (caméra Wi-Fi qui décroche, H.265, nombre de connexions simultanées, ...) -->

> 💡 Vous avez rencontré un autre piège avec vos caméras ? Dites-le en réponse sous cet article, ça servira à d'autres.
