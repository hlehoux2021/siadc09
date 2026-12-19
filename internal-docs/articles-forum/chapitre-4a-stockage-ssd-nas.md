# Une Télésurveillance pour mon Jeedom : le stockage des vidéos de Frigate

<!-- Chapitre à poster dans le fil de l'épisode 4 (Frigate, chef d'orchestre). Il détaille la section « Le stockage » de l'article. -->

## L'idée

Le stockage est réparti entre le disque local rapide du mini PC et un serveur de sauvegarde Synology NAS (modèle DS 414) pour l'historisation.

Ordre de grandeur : avec mes 6 caméras, environ 10 Go de flux vidéo par heure.

<!-- à compléter : pourquoi deux niveaux (SSD rapide pour les écritures continues, NAS pour garder plus longtemps) -->

## Deux disques, un seul dossier fusionné visible de Frigate

Frigate enregistre tous ses fichiers sur le même disque, et ne fournit pas de logique d'archivage, on va donc créer 2 disques, un local et un distant sur le NAS, et présenter à Frigate un seul dossier fusionné.

### Le disque local : `/mnt/local-frigate`

On crée un disque local sur le SSD, dédié aux enregistrements de Frigate. C'est un volume LVM « thin » (`pve/frigate-local`) de 70 Go, formaté en ext4 avec l'option `-m 0`, sur le SSD du mini PC. Il reçoit toutes les écritures.

Le dossier sous le point de montage est `chattr +i` : si le volume ne se monte pas, l'écriture échoue au lieu de remplir `pve-root`.

Les commandes, à lancer en root sur `pve`, une à la fois (la taille est à adapter à votre besoin) :

```
lvcreate -V 70G -T pve/data -n frigate-local
mkfs.ext4 -m 0 /dev/pve/frigate-local
mkdir -p /mnt/local-frigate
chattr +i /mnt/local-frigate
```

Puis, éditer `/etc/fstab` en insérant la ligne du volume ext4 :

```
/dev/pve/frigate-local /mnt/local-frigate ext4 defaults,noatime 0 2
```

Enfin, on monte le volume et on vérifie :

```
mount /mnt/local-frigate
df -h /mnt/local-frigate
```

### Le disque distant : `/mnt/frigate-nas`

C'est un partage NFSv4 du NAS Synology (`/volume4/frigate`), monté sur `pve`. Il sert d'archive : le script y déplace ce qui a plus de 4 h.

#### Côté Synology (DSM)

<!-- à vérifier : les noms de menus ci-dessous sont à confirmer sur votre DSM (7.1 d'après vos notes) ; le DS 414 est-il bien en DSM 7.1 ? -->

1. **Créer un volume dédié** (`volume4`) dans le *Gestionnaire de stockage*, à taille fixe (par exemple 250 Go), séparé : si le stockage vidéo se remplit, il ne prive pas les sauvegardes.
2. **Activer le service NFS** : *Panneau de configuration > Services de fichiers > NFS*, cocher « Activer le service NFS » et choisir **NFSv4**.
3. **Créer le dossier partagé** `frigate` sur ce volume : *Panneau de configuration > Dossier partagé > Créer*. <!-- à compléter : options cochées (corbeille, chiffrement, etc.) -->
4. **Ajouter une règle NFS** pour ce dossier : *Dossier partagé > Modifier > Autorisations NFS > Créer*. Le partage est exporté en NFSv4 vers l'adresse IP de votre machine Proxmox seulement, et la règle ramène tous les utilisateurs à une seule identité (« Mapper tous les utilisateurs sur admin »). <!-- à compléter : droits (lecture/écriture), sécurité, asynchrone, ports non privilégiés -->
5. **Régler le pare-feu de DSM** (*Panneau de configuration > Sécurité > Pare-feu*) : autoriser le port TCP 2049 depuis votre machine Proxmox, et refuser les ports de NFSv3 (111, 662, 892, 4045), car DSM 7.1 ne sait pas désactiver NFSv3.

> ⚠️ Après toute modification d'une règle NFS sur DSM, il faut un `exportfs -ra` côté NAS.

#### Côté Proxmox : le montage

En root dans la console :

```
mkdir -p /mnt/frigate-nas
```

Puis, dans `/etc/fstab`, la ligne du partage NFS (remplacez `<IP-du-NAS>` par l'adresse de votre NAS) :

```
<IP-du-NAS>:/volume4/frigate /mnt/frigate-nas nfs4 rw,relatime,vers=4.0,rsize=131072,wsize=131072,hard,proto=tcp,timeo=600,_netdev,nofail,x-systemd.automount,x-systemd.mount-timeout=30 0 0
```

Quelques options à noter :
- `_netdev` : le montage attend que le réseau soit disponible ;
- `nofail` : le démarrage de `pve` ne bloque pas si le NAS est absent ;
- `x-systemd.automount` : le partage est monté à la première utilisation, et `x-systemd.mount-timeout=30` limite l'attente à 30 secondes ;
- `hard` : si le NAS ne répond plus, les opérations attendent son retour au lieu d'échouer.

Enfin, on monte le partage et on vérifie :

```
mount /mnt/frigate-nas
df -h /mnt/frigate-nas
```

## La fusion avec mergerfs

On crée un dossier `/mnt/frigate-pool`, un montage **mergerfs** sur votre machine Proxmox. Il présente comme un seul dossier deux disques réels, que Frigate ne distingue pas. Frigate le voit en `/media/frigate`, via `mp0: /mnt/frigate-pool,mp=/media/frigate` dans la config du conteneur.

> ℹ️ **C'est quoi mergerfs ?** [mergerfs](https://trapexit.github.io/mergerfs/) est un système de fichiers « d'union » : il regroupe plusieurs dossiers ou disques (appelés des *branches*) et les présente comme un seul dossier. Le programme qui écrit dans ce dossier ne voit pas les disques derrière, c'est mergerfs qui décide sur quelle branche chaque fichier est créé, lu ou supprimé, selon des règles qu'on lui donne.
>
> **Installation** (en root sur votre machine Proxmox) :
> ```
> apt install mergerfs
> ```
> Le montage se décrit ensuite en une ligne dans `/etc/fstab` : la liste des branches, le dossier de destination, le type `mergerfs`, et les options.

Les deux branches du pool sont donc `/mnt/local-frigate` et `/mnt/frigate-nas`.

## Les options mergerfs (ligne `fstab`)

Les fichiers de Frigate sont toujours créés sur le disque local, puis régulièrement transférés vers le NAS par un script d'archivage.

- `/mnt/frigate-nas=NC` : la branche NAS est retirée des créations. Frigate peut lire, supprimer et renommer dessus, mais jamais créer de nouveau fichier ou dossier. Sinon son uid, inconnu du NAS, créerait des dossiers illisibles pour le script d'archivage.
- `category.create=ff` : le premier disque qui accepte la création gagne. Avec `NC` sur le NAS, c'est donc toujours le local.
- `minfreespace=10G` : sous 10 Go libres, une branche est écartée des créations. Sans autre branche, tout nouveau chemin échoue en `EROFS`.
- `moveonenospc=true` : filtré de la même façon, une écriture ne glisse jamais vers le NAS.

Voici la ligne complète, à insérer dans `/etc/fstab`, après celles du volume local et du NAS :

```
/mnt/local-frigate:/mnt/frigate-nas=NC /mnt/frigate-pool mergerfs defaults,category.create=ff,moveonenospc=true,minfreespace=10G,fsname=frigate-pool,x-systemd.requires-mounts-for=/mnt/local-frigate 0 0
```

Deux options de plus :
- `fsname=frigate-pool` : le nom sous lequel le pool apparaît dans `df` ;
- `x-systemd.requires-mounts-for=/mnt/local-frigate` : le pool n'est monté qu'une fois le volume local monté.

## Comment les vidéos passent du SSD au NAS

Le script d'archivage, `frigate-archive.sh`, contourne le pool : il lit la branche locale et écrit sur la branche NFS. Il tourne sur votre machine Proxmox, en root, toutes les heures, et déplace vers le NAS les enregistrements de plus de 4 h.

### Le script `frigate-archive.sh`

[details="Le script frigate-archive.sh"]

```bash
#!/bin/bash
# Move Frigate recordings older than AGE_MIN off pve's local volume onto the
# Synology NFS share. Runs on the *host* (pve), as root, hourly
# (cron.d-frigate-archive); deployed to /usr/local/sbin/frigate-archive.sh.
#

set -uo pipefail

SRC=/mnt/local-frigate
MNT=/mnt/frigate-nas            # the mount point itself, already the frigate share
DST=$MNT
AGE_MIN=240
LOG=/var/log/frigate-archive.log

exec >>"$LOG" 2>&1
log() { printf '%s %s\n' "$(date -Is)" "$*"; }

# One run at a time: a run that outlasts the cron interval must not be doubled,
# the two rsync would fight over --remove-source-files.
exec 9>/var/lock/frigate-archive.lock
flock -n 9 || { log "already running, skipping"; exit 0; }

# The guard that matters: if the NFS share is not mounted, /mnt/frigate-nas is
# an empty directory on the local disk. rsync would happily "archive" into it and
# fill up the very disk this script exists to drain.
mountpoint -q "$MNT" || { log "FATAL $MNT is not mounted, aborting"; exit 1; }
[ -d "$DST" ] || { log "FATAL $DST does not exist, aborting"; exit 1; }

cd "$SRC" || { log "FATAL cannot cd to $SRC"; exit 1; }

LIST=$(mktemp)
trap 'rm -f "$LIST"' EXIT

find recordings -mmin +$AGE_MIN -type f > "$LIST"
n=$(wc -l < "$LIST")
log "$n files older than $((AGE_MIN / 60))h to archive"
[ "$n" -eq 0 ] && exit 0

# --files-from already preserves the tree, so no -R.
# -rlptD rather than -a: -a implies -o/-g, and the Synology share rejects the
# chgrp with "Invalid argument (22)" on every file (rsync then exits 23).
# --omit-dir-times: the squashed identity does not own recordings/ on the NAS;
# setting its mtime fails and every run exits 23.
rsync -rlptD --no-o --no-g --omit-dir-times --remove-source-files --chmod=D777 \
      --files-from="$LIST" . "$DST/"
rc=$?
# 23 and 24 are partial successes and do not stop the run: one unreadable segment
# must not skip the cleanup below. They are logged loudly instead.
case $rc in
    0)  log "rsync ok" ;;
    23) log "WARN rsync exited 23, some files were not transferred" ;;
    24) log "rsync ok, some sources vanished (Frigate purged them meanwhile)" ;;
    *)  log "FATAL rsync exited $rc"; exit "$rc" ;;
esac

# --chmod=D777 only covers directories rsync creates in this run; an existing 755
# one breaks record.cleanup's unlink ("`record.cleanup` and a `755`
# directory on the NAS"). So chmod 777 every directory this run touched, from
# recordings/ down to the file's own directory.
sed 's#/[^/]*$##' "$LIST" | sort -u | while IFS= read -r d; do
    p="$DST"
    for part in ${d//\// }; do
        p="$p/$part"
        chmod 777 "$p" 2>/dev/null
    done
done

# -mindepth 1 so that recordings/ itself survives a fully drained tree: Frigate
# does not reliably recreate it, and writes then fail.
find recordings -mindepth 1 -type d -empty -delete

# $SRC is a thin LV in pve/data, mounted without `discard`: blocks freed by
# --remove-source-files stay allocated in the pool until trimmed, and a full pool
# fails writes in every container on it. So trim in batch here, not online discard
# on every unlink. Before concluding "pool full", read
# `lvs -o lv_name,data_percent pve`.
log "fstrim: $(fstrim -v "$SRC" 2>&1)"

log "local disk: $(df -h --output=pcent "$SRC" | tail -1 | tr -d ' ') used, $(df -h --output=avail "$SRC" | tail -1 | tr -d ' ') free"
```

[/details]

### Le déclenchement : une tâche cron

Le fichier `/etc/cron.d/frigate-archive` lance le script toutes les heures :

[details="Le fichier cron /etc/cron.d/frigate-archive"]

```
# Deployed to /etc/cron.d/frigate-archive on the Proxmox host (pve).
# Needs a trailing newline and mode 644 (no execute bit), or cron ignores the file.
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
17 * * * * root /usr/local/sbin/frigate-archive.sh
```

[/details]

### Installation

```
install -m 755 frigate-archive.sh /usr/local/sbin/frigate-archive.sh
install -m 644 cron.d-frigate-archive /etc/cron.d/frigate-archive
/usr/local/sbin/frigate-archive.sh && tail /var/log/frigate-archive.log
```

La dernière commande lance le script une première fois et affiche la fin de son journal.
