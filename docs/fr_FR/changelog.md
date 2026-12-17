# Changelog plugin Télésurveillance SIA DC-09


# Version 1.0.2 (beta)

- **Test cyclique plus réactif** : si le test cyclique n'obtient aucune réponse de la centrale (délai dépassé, erreur réseau, connexion coupée), le démon réessaie après 60 s au lieu d'attendre tout l'intervalle configuré.
- **Messages de supervision plus clairs** : « échec » et « essai N/3 » remplacent « timeout » et « strike » dans le log et les notifications ; les échecs du test cyclique indiquent le nouvel essai dans 60 s.
- **Notifications** : un échec du test cyclique vous prévient à chaque essai manqué (jusqu'à 3), même après un échec de supervision.
- Aucune migration ; redémarrez le démon après la mise à jour et vérifiez dans le log la ligne `Démon SIA DC-09 version 1.0.2`.

# Version 1.0.1 (beta)

- **Log du démon plus lisible** : messages en français, une ligne à chaque changement d'état de la supervision, avertissements et erreurs mieux distingués.
- **Numéro de compte masqué** dans le log du démon (remplacé par des étoiles), pour pouvoir partager un log sans l'exposer.
- Aucun changement de fonctionnement : pas de migration ; redémarrez le démon après la mise à jour et vérifiez dans le log la ligne `Démon SIA DC-09 version 1.0.1`.

# Version 1.0.0 (stable)

Première version stable : mêmes fonctions que la 0.2.0 (beta), sans changement de fonctionnement.

- Transmission des alarmes d'intrusion (BA), armement, désarmement et réinitialisation vers une centrale de télésurveillance, protocole SIA DC-09-2021 en TCP ou UDP ; supervision et test cyclique.
- Levée de doute photo / vidéo avec Frigate (optionnelle).
- Fonctionnement validé en conditions réelles : **TCP sans chiffrement**. Le chiffrement AES et l'UDP ne sont pas encore validés avec un récepteur réel : voir les [limitations connues](index.md#limitations-connues).
- Aucune migration ; redémarrez le démon après la mise à jour et vérifiez dans le log la ligne `Démon SIA DC-09 version 1.0.0`.

# Version 0.2.0 (beta)

- **Levée de doute Frigate simplifiée** : au premier capteur, le plugin crée un seul événement manuel `alarm` de 20 s ; il est la seule source de la photo, de la série de photos et de la vidéo. Plus de recherche d'événement réel ni de classement `person` / autre.
- Une file d'événements par zone : chaque alarme (BA, FA, PA) prend le plus ancien événement de sa zone (120 s au plus) ; seul le désarmement vide les files.
- **Prérequis Frigate** : enregistrement continu (1 à 2 minutes de conservation), `pre_capture` à 10 s (sinon un avertissement est écrit dans le log), délai de déclenchement de l'alarme d'au moins 30 s. Voir [frigate.md](frigate.md).
- **Assistant, étape 3** : un panneau repliable **Caméras détectées** liste les caméras du plugin Frigate avec leur disponibilité et la raison d'une indisponibilité (nom Frigate absent, URL ou port du plugin Frigate non configuré). Seules les caméras disponibles sont proposées dans le tableau des zones. Une caméra récente, sans aucun événement Frigate, n'est plus écartée.
- Aucune migration ; redémarrez le démon après la mise à jour.

# Version 0.1.2 (beta)

- Icône du plugin ajustée sur le gabarit Jeedom (vignette 309x309, bandeau inférieur transparent).
- Aucun changement de fonctionnement : pas de migration, le démon n'a pas besoin d'être reconfiguré.

# Version 0.1.1 (beta)

- Nouvelle icône du plugin, conforme aux recommandations Jeedom (sans texte sous l'image).
- Nettoyage du dépot sur le market pour exclure les fichiers de dev et de doc interne au projet.
- Aucun changement de fonctionnement : pas de migration, le démon n'a pas besoin d'être reconfiguré.

# Version de test alpha — (non publiée)

Version de pré-diffusion, destinée aux premiers testeurs. Ce n'est pas une version publiée : elle n'est disponible ni sur le Market ni comme release GitHub, et son contenu peut encore changer. Pas de version antérieure : il n'y a rien à migrer.

**Transmission des alarmes**

- Transmission des alarmes du plugin Alarme vers une centrale de télésurveillance, protocole **SIA DC-09-2021**, en **TCP ou UDP** : alarme d'intrusion (BA) avec le numéro de zone. Le plugin ne gère que l'intrusion.
- Armement (CL), désarmement (BC + OP) et réinitialisation (BC), adressés par numéro d'utilisateur SIA.
- Une trame refusée par la centrale (NAK) est renvoyée immédiatement avec un horodatage mis à jour.
- Trames conformes à l'annexe B de DC-09 et à DC-03 (préfixe `N`, partition `ri1`) : reconnues par un centre de télésurveillance exigeant, qui affichait auparavant « CODE INCONNU » pour l'armement et le désarmement.
- **Chiffrement AES** conforme à DC-09-2021 (§ 5.4) pour la supervision et les alarmes, clé de 128, 192 ou 256 bits saisie en hexadécimal. Une clé absente ou invalide bloque tout envoi (jamais d'envoi en clair). Pas encore validé avec un vrai récepteur.

**Assistant de configuration**

- **Assistant de configuration en 3 étapes** : Centrale, Test, Zones et alertes. Le test est lancé à la demande, avec un résultat par test ; « Suivant » n'apparaît qu'après succès (sinon « Ignorer »), et « Modifier la centrale » ramène à l'étape 1. Les options avancées se trouvent à l'étape 2.
- **Supervision configurable** (aucune, SIA-DCS ou NULL) avec sa période, **test cyclique (RP)** avec sa période, reconnaissance des réponses DUH de la centrale.
- Reconnexion TCP automatique en cas de coupure. Pas de connexion TCP permanente.

**Alarme Jeedom**

- **Câblage automatique du plugin Alarme** : boutons « Lier » et « Délier », commandes Armement, Désarmement, Réinitialisation et Alarme intrusion, Prefetch Frigate.
- **Alertes** à trois niveaux (T1, T2, T3) vers une commande de notification, le centre de messages ou un scénario ; surveillance du démon toutes les 5 minutes (« Démon bloqué »).
- **Widget** Télésurveillance (supervision et dernier événement) et **onglet Diagnostic** : dernières erreurs et inspecteur de protocole.

**Levée de doute photo / vidéo (Frigate, optionnel)**

- Capture forcée au déclenchement ; photo, vidéo, ou les deux, jointes à l'alarme. L'alarme n'attend jamais le média.
- **Par adresse (URL)** : lien de format U (URL Multimedia Direct) ou V (Video Verification Link), une extension commune ou une par lien.
- **Par dépôt FTP/FTPS** : serveur FTPS (certificat reconnu ou auto-signé épinglé par son empreinte), FTP sans TLS en option avec avertissement, test de connexion FTPS, fichiers nommés `compte_zone_horodatage_image`, rafale de 30 photos (1 par seconde pendant 30 s) extraites des enregistrements de l'événement Frigate à l'alarme, nommées avec l'heure de début de l'événement. Indépendant de la trame : l'échec d'un dépôt n'empêche jamais l'alarme de partir. Voir la page [Dépôt FTP/FTPS](media-ftps.md).

**Documentation**

- Documentation utilisateur en français, avec un résumé en anglais ; interface en français.

Limitations connues de cette version de test : voir la [documentation](index.md#limitations-connues), notamment : **chiffrement AES pas encore validé avec un vrai récepteur**, UDP testé uniquement avec un simulateur, un seul récepteur (pas de récepteur de secours).
