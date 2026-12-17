"""SIA DC-09 Plugin - French User-Facing Messages.

v1.0: Static strings (French only)
TODO v1.1: Migrate to gettext for multi-language support

Module design:
- User-facing log message strings (INFO/WARNING/ERROR levels only)
- Technical DEBUG lines stay inline in code (not here)
- All strings are French for v1.0
- Gettext migration deferred to future version

Rationale:
- Externalizing to messages.py makes all user-visible strings reviewable in one place
- Provides clean foundation if locale support is added later (gettext loader swap)
- Python logs are read in Jeedom's log panel as plain text
- Jeedom's __() i18n system is PHP-only and does not reach into daemon output

Reference: internal-docs/design/logging-design.md § Task 5b.6
"""

from typing import Final

# ===== CRITICAL CONSTANTS =====
# These constants are used throughout the daemon and must be consistent

T3_PREFIX: Final[str] = "CRITIQUE — "
# All T3-tier error messages must prepend this constant (not raw string)
# Test: Every T3 message starts with T3_PREFIX

SIA_NULL_CODE: Final[str] = "NULL"
# Used for supervision NULL frames only. NOT in _EVENT_SIA_CODES.
# Test: SIA_NULL_CODE not in any SM2 messages

DAEMON_VERSION_INFO: Final[str] = "Démon SIA DC-09 version {version}"
# Logged by on_start() (architecture.md § Versioning Strategy → Observability).
# on_start() is idempotent and re-runs on every daemon restart, so this line
# is emitted once per start, not once per process lifetime.

# ===== SM1 STATE INFO LABELS =====
# Supervision state labels for INFO commands (ref: supervision-design.md)

SM1_INITIALIZING_FR: Final[str] = "Connexion en cours d'initialisation"
SM1_HEALTHY_FR: Final[str] = "Connexion OK"
SM1_DEGRADED_1_2_FR: Final[str] = "Connexion dégradée ({}/3)"  # {} = strike counter
SM1_DEGRADED_DUH_FR: Final[str] = "Connexion dégradée · supervision refusée ({}/3)"  # last strike was a DUH
SM1_DEGRADED_3_FR: Final[str] = "Connexion perdue"
SM1_TCP_RECONNECTING_FR: Final[str] = "Tentative de reconnexion en cours"
SM1_NO_NETWORK_FR: Final[str] = "Hors Réseau"
SM1_CONFIG_ERROR_FR: Final[str] = "Clé de chiffrement invalide"  # Story 1-5 AC3

# ===== SM1 STATE TRANSITIONS =====
# Supervision connection/health states. INFO/WARNING/ERROR only, French, "télésurveillance".

# Generic line, only for a transition without a dedicated message ({old}/{new} = French state labels).
SM1_STATE_CHANGE: Final[str] = "Supervision : {old} → {new}"
SM1_STARTING: Final[str] = "Démarrage — connexion à la télésurveillance en cours"
SM1_CONNECTED: Final[str] = "Connexion à la télésurveillance établie"
SM1_RECOVERED: Final[str] = "Supervision rétablie après {prev_strike} échec(s)"
SM1_RP_CONFIRMED: Final[str] = "Test cyclique (RP) confirmé par la télésurveillance"
SM1_SUPERVISION_DISABLED: Final[str] = (
    "Supervision désactivée (format « none ») — aucune trame de supervision envoyée"
)
SM1_TIMEOUT_STARTUP: Final[str] = (
    "Échec supervision au démarrage, essai {strike}/3 — pas de réponse de la télésurveillance, "
    "nouvel essai au prochain cycle"
)
SM1_TIMEOUT_WARNING: Final[str] = (
    "Échec supervision, essai {strike}/3 — pas de réponse de la télésurveillance, "
    "nouvel essai au prochain cycle"
)
SM1_TIMEOUT_STARTUP_NETWORK: Final[str] = (
    "Échec supervision au démarrage, essai {strike}/3 — télésurveillance injoignable "
    "(erreur réseau), nouvel essai au prochain cycle"
)
SM1_TIMEOUT_NETWORK: Final[str] = (
    "Échec supervision, essai {strike}/3 — télésurveillance injoignable "
    "(erreur réseau), nouvel essai au prochain cycle"
)
# {retry_s} = RP_RETRY_DELAY_S: a missed RP is retried after that delay, not at the next cycle.
SM1_RP_TIMEOUT_NETWORK: Final[str] = (
    "Échec du test cyclique (RP), essai {strike}/3 — télésurveillance injoignable "
    "(erreur réseau), nouvel essai dans {retry_s} s"
)
SM1_RP_TIMEOUT: Final[str] = (
    "Échec du test cyclique (RP), essai {strike}/3 — pas de réponse de la télésurveillance, "
    "nouvel essai dans {retry_s} s"
)
SM1_STILL_ABSENT: Final[str] = "Supervision toujours absente — en attente de rétablissement"
SM1_NAK_TIMESTAMP: Final[str] = (
    "Échec supervision, essai {strike}/3 — trame refusée par la télésurveillance (NAK)"
)
SM1_NAK_RESEND: Final[str] = (
    "NAK supervision — renvoi immédiat avec horodatage mis à jour ({attempt}/{max})"
)
SM1_NAK_TS_TOO_FAR: Final[str] = (
    "Horodatage du NAK à plus de 24 h de l'heure UTC locale — ignoré, renvoi avec l'heure UTC courante"
)
SM1_NAK_TS_MISSING: Final[str] = "NAK sans horodatage exploitable — renvoi avec l'heure UTC courante"
SM1_DUH: Final[str] = "DUH de la télésurveillance (essai {strike}/3) — trame reçue mais non traitée, pas de renvoi"
SM1_NAK_BAD: Final[str] = "Réponse invalide de la télésurveillance — NAK non décodable (essai {strike}/3)"
SM1_LOST: Final[str] = T3_PREFIX + "Supervision perdue — 3 tentatives sans réponse (T3 notification envoyée)"
SM1_ENCODE_ERROR: Final[str] = "Trame de supervision non construite : {error}"
SM1_RP_ENCODE_ERROR: Final[str] = "Trame de test cyclique (RP) non construite : {error}"
SM1_TCP_DROP: Final[str] = "Connexion TCP perdue — tentative de reconnexion (depuis état {prev_state})"
SM1_TCP_PROBE_TIMEOUT: Final[str] = "Reconnexion TCP {attempt}/{max} : délai dépassé ({seconds} s)"
SM1_TCP_RECONNECT_FAIL_1: Final[str] = "Reconnexion TCP {attempt}/{max} échouée : {error}"
SM1_TCP_RECONNECTED: Final[str] = "Connexion TCP rétablie — vérification supervision en cours"
SM1_NO_NETWORK: Final[str] = T3_PREFIX + "Réseau injoignable après {n} tentatives — arrêt du démon"
SM1_KEY_REJECTED: Final[str] = (
    "Chiffrement activé mais clé rejetée : {reason} — aucune trame ne sera envoyée"
)

# ===== SM2 ALARM EVENT TRANSITIONS =====
# Alarm event lifecycle states.

SM2_IDLE: Final[str] = "En attente d'événements alarme"
SM2_EVENT_RECEIVED: Final[str] = "Alarme {type} reçue (zone: {zone}) — transmission en cours"
SM2_CONFIRMED: Final[str] = "Confirmation télésurveillance: alarme {type} transmise (zone: {zone})"
SM2_RETRY: Final[str] = "Pas de réponse de la télésurveillance — tentative {attempt}/{max}"
# Story 1-5 AC4 (§ 5.6.1.2): NAK → immediate re-send with an updated timestamp.
SM2_NAK_RETRY: Final[str] = (
    "NAK de la télésurveillance — renvoi immédiat avec horodatage mis à jour (tentative {attempt}/{max})"
)
SM2_TIMESTAMP_HEAL: Final[str] = "Horodatage refusé — correction automatique et renvoi"
# TODO v1.1: SM2_TIMESTAMP_HEAL not used in v1.0 (timestamp auto-heal deferred)
SM2_FAILED: Final[str] = T3_PREFIX + "Alarme {type} non transmise après {max} tentatives (zone: {zone})"
SM2_FAILED_NAK: Final[str] = "Réponse inattendue de la télésurveillance — alarme {type} non transmise (zone: {zone})"
SM2_FAILED_DUH: Final[str] = "DUH de la télésurveillance — alarme {type} refusée, pas de renvoi (zone: {zone})"
SM2_FAILED_NO_NETWORK: Final[str] = T3_PREFIX + "Alarme {type} non transmise — réseau inaccessible (zone: {zone})"
SM2_MEDIA_REFUSED: Final[str] = "Média refusé — alarme transmise sans média : {reason}"
SM2_ENCODE_ERROR: Final[str] = "Trame d'alarme non construite : {error}"

# ===== ERROR NOTIFICATION MESSAGES =====
# T1 (Auto-heal), T2 (User-actionable), T3 (Critical)
# Reference: internal-docs/design/error-handler-design.md

# T1 Auto-heal notifications (no dedicated constants in messages.py)
# Used via SM1_TIMEOUT_WARNING (strike=1) and SM1_NAK_TIMESTAMP
# Message content defined above in SM1 section

# T2 User-actionable notifications
# Story 1-5 AC3: encryption enabled but the key is missing or malformed. Sent
# directly (message_center + notify), since ErrorCode admits no new code. The
# key itself is never interpolated.
ENCRYPTION_KEY_INVALID_TITLE: Final[str] = "SIA DC-09 : clé de chiffrement invalide"
ENCRYPTION_KEY_INVALID: Final[str] = (
    "Chiffrement activé mais la clé AES est absente ou invalide "
    "(attendu : 32, 48 ou 64 caractères hexadécimaux). Aucune trame n'est envoyée."
)
# Epic 18 (18.2): the SIA alarm went out but its verification photo did not reach the
# FTPS server, so the monitoring station has no way to check it. Same direct path as
# above (message_center + notify); the password never appears, the reason is the
# step and server reply only.
FTPS_UPLOAD_FAILED_TITLE: Final[str] = "SIA DC-09 : photo de levée de doute non transmise (FTPS)"
FTPS_UPLOAD_FAILED: Final[str] = (
    "Alarme transmise à la centrale, mais la photo de levée de doute n'a pas été envoyée "
    "au serveur FTPS {host}:{port} (zone: {zone}) — {reason}"
)
FTPS_UPLOAD_FAILED_VIDEO_TITLE: Final[str] = "SIA DC-09 : vidéo de levée de doute non transmise (FTPS)"
FTPS_UPLOAD_FAILED_VIDEO: Final[str] = (
    "Alarme transmise à la centrale, mais la vidéo de levée de doute n'a pas été envoyée "
    "au serveur FTPS {host}:{port} (zone: {zone}) — {reason}"
)
SM2_FAILED_CONFIG: Final[str] = (
    "Alarme {type} non transmise — clé de chiffrement invalide (zone: {zone})"
)

# T3 Critical notifications
# All prepended with T3_PREFIX above (SM1_LOST, SM1_NO_NETWORK, SM2_FAILED, SM2_FAILED_NO_NETWORK)
# Note: SM2_FAILED_NAK is T2 (BAD_CSR_RESPONSE) — no T3_PREFIX

# ===== WIZARD UI MESSAGES =====
# Configuration wizard steps & results - 6 messages

WIZARD_STEP_1_TITLE: Final[str] = "Sélectionner la centrale (CSR)"
WIZARD_STEP_2_TITLE: Final[str] = "Tester la connexion"
WIZARD_STEP_3_TITLE: Final[str] = "Configurer les zones"
WIZARD_STEP_4_TITLE: Final[str] = "Configurer les notifications"
WIZARD_TEST_SUCCESS: Final[str] = "✓ Connexion établie"
WIZARD_TEST_FAILED: Final[str] = "✗ Connexion échouée: {reason}"

# ===== PRESET VALIDATION MESSAGES =====
# (Reserved for future preset validation errors)
# Format: PRESET_ERROR_* constants
# Reference: internal-docs/design/wizard-design.md

# ===== STRING COVERAGE TABLE =====
# From logging-design.md § Message externalization (ADR-15):
#
# | Category | Count | Examples |
# |----------|-------|----------|
# | SM1 state transitions | 13 | SM1_STARTING, SM1_CONNECTED, SM1_TIMEOUT_WARNING, ... |
# | SM2 event transitions | 8 | SM2_IDLE, SM2_EVENT_RECEIVED, SM2_FAILED, ... |
# | T1 auto-heal | 2 | SM1_TIMEOUT_WARNING, SM1_NAK_TIMESTAMP |
# | T2 user-actionable | 1 | (Reserved for config errors) |
# | T3 critical | 5 | SM1_LOST, SM1_NO_NETWORK, SM2_FAILED, SM2_FAILED_NAK, SM2_FAILED_NO_NETWORK |
# | Wizard UI | 6 | WIZARD_STEP_*, WIZARD_TEST_* |
# | Preset validation | 0 | (Reserved for v1.0+) |
#
# TOTAL: 35 message constants + 2 special constants (T3_PREFIX, SIA_NULL_CODE)
#
# All SM1/SM2 transitions from logging-design.md SM1/SM2 tables → COVERED ✓
# All error codes from error-handler-design.md → COVERED ✓
# All wizard steps from wizard-design.md → COVERED ✓

# ===== USAGE EXAMPLE =====
# from resources.siadc09d.messages import SM1_CONNECTED, SM2_CONFIRMED, T3_PREFIX
#
# logging.warning(SM1_TIMEOUT_WARNING.format(strike=self._strike))
# logging.error(SM1_LOST)
# logging.info(SM2_CONFIRMED.format(type=event_type_fr(evt), zone=zone))
