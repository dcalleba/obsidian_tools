import os
import sys
import argparse
import json
import fnmatch
import glob
import paramiko
import stat
import yaml
from pathlib import Path
from datetime import datetime
from typing import Any, cast
from dotenv import load_dotenv
from loguru import logger
from shared.env_loader import env_verif, load_user_env
from shared.sentry_init import capture_exception as capture_sentry_exception
from shared.sentry_init import init_sentry

load_dotenv()
load_user_env()
env_verif()
init_sentry(service_name="smart_sftp")


def _get_project_root_from_env() -> Path:
    raw_root = (os.getenv("ROOT") or "").strip()
    if not raw_root:
        raise RuntimeError("ROOT manquant après chargement .env/.env.user/.env.<profil>.")

    root_path = Path(raw_root).expanduser().resolve()
    if not root_path.exists():
        raise RuntimeError(f"ROOT inexistant: {root_path}")
    return root_path

# -------------------------------------------------------------------------
# CONFIGURATION LOGGING
# -------------------------------------------------------------------------
LOG_FILE = _get_project_root_from_env() / "LOGS" / "smart_sftp.log"

logger.remove()
logger.add(
    LOG_FILE,
    format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
    rotation="5 MB",
    retention="1 month",
    level="INFO"
)

def log(msg: str) -> None:
    """Log stdout pour NicePipe/UI."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [SFTP] {msg}")

def log_copy(msg: str) -> None:
    """
    Même philosophie que smart_sync.py :
    - stdout => visible dans NicePipe
    - loguru => écrit dans LOGS/smart_sftp.log
    """
    log(msg)
    logger.info(msg)

def connect_sftp(host, port, user, key_path=None, password=None):
    """Établit la connexion SFTP via Paramiko."""
    transport = paramiko.Transport((host, int(port)))
    transport.set_keepalive(30)  # Keepalive toutes les 30s pour éviter timeout
    try:
        if key_path:
            key = paramiko.RSAKey.from_private_key_file(key_path)
            transport.connect(username=user, pkey=key)
        elif password:
            transport.connect(username=user, password=password)
        else:
            transport.connect(username=user)

        sftp = paramiko.SFTPClient.from_transport(transport)
        return sftp, transport
    except Exception as e:
        capture_sentry_exception(e, action="connect_sftp", host=host, port=port, user=user)
        print(f"Erreur connexion: {e}", file=sys.stderr)
        sys.exit(1)


class TimestampCache:
    """Cache JSON des timestamps pour préservation cross-session."""

    def __init__(self, local_dir: Path):
        self.local_dir = Path(local_dir)
        self.cache_file = self.local_dir / ".sftp_timestamps.json"
        self.data: dict = {}
        self.load()

    def load(self):
        """Charge le cache depuis le fichier JSON."""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception as e:
                logger.warning(f"Impossible de charger le cache timestamps: {e}")
                self.data = {}
        else:
            self.data = {}

    def save(self):
        """Sauvegarde le cache dans le fichier JSON."""
        try:
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            logger.warning(f"Impossible de sauvegarder le cache timestamps: {e}")

    def get(self, rel_path: str) -> dict | None:
        """Récupère les métadonnées d'un fichier depuis le cache."""
        return self.data.get(rel_path)

    def set(self, rel_path: str, mtime: float, size: int):
        """Enregistre les métadonnées d'un fichier dans le cache."""
        self.data[rel_path] = {"mtime": mtime, "size": size}

    def is_synced(self, rel_path: str, local_mtime: float, local_size: int) -> bool:
        """Vérifie si le fichier est synchronisé selon le cache."""
        cached = self.data.get(rel_path)
        if not cached:
            return False
        return cached["mtime"] == local_mtime and cached["size"] == local_size


def _should_exclude(file_path: str, exclude_patterns: list[str] | None) -> bool:
    """Vérifie si un fichier ou son dossier parent correspond à un pattern d'exclusion."""
    if not exclude_patterns:
        return False
    path = Path(file_path)
    file_name = path.name
    # Vérifier le nom du fichier
    for pattern in exclude_patterns:
        if fnmatch.fnmatch(file_name, pattern):
            log_copy(f"EXCLUSION (file): '{file_name}' match '{pattern}'")
            return True
    # Vérifier les noms des dossiers parents dans le chemin relatif
    path_parts = path.parts
    for part in path_parts[:-1]:  # Tous les dossiers sauf le fichier
        for pattern in exclude_patterns:
            if fnmatch.fnmatch(part, pattern):
                log_copy(f"EXCLUSION (dir): '{part}' in path '{file_path}' match '{pattern}'")
                return True
    return False


def _should_include(file_name: str, include_pattern: str | None) -> bool:
    """Vérifie si un fichier correspond au pattern d'inclusion (wildcard)."""
    if not include_pattern:
        return True  # Pas de pattern = tout inclure
    return fnmatch.fnmatch(file_name, include_pattern)


class EnvVarNotSetError(RuntimeError):
    pass


class SmartSftpLoader(yaml.SafeLoader):
    pass


def _yaml_env_constructor(loader, node):
    var_name = loader.construct_scalar(node).strip()
    candidates = [v.strip() for v in var_name.split("|") if v.strip()]
    for candidate in candidates:
        value = os.getenv(candidate)
        if value is not None and value != "":
            return value
    # Ne pas faire échouer le parsing YAML global : certains profils peuvent ne pas
    # utiliser cette variable. La tâche sera ignorée au moment de l'exécution si nécessaire.
    return f"__MISSING_ENV__:{var_name}"


SmartSftpLoader.add_constructor("!env", _yaml_env_constructor)


def load_config(config_path: str):
    if not os.path.exists(config_path):
        print(f"Erreur : Fichier de configuration introuvable : {config_path}")
        sys.exit(1)

    with open(config_path, 'r', encoding='utf-8') as f:
        try:
            return yaml.load(f, Loader=SmartSftpLoader)
        except yaml.YAMLError as exc:
            print(f"Erreur de syntaxe YAML : {exc}")
            sys.exit(1)


def _missing_env_vars_in_value(v):
    missing = []
    if isinstance(v, str) and v.startswith("__MISSING_ENV__:"):
        missing.append(v.split(":", 1)[1])
    return missing


def _validate_task_env(task: dict) -> list[str]:
    missing = []
    for k in (
        "host",
        "user",
        "key",
        "password",
        "local_file",
        "remote_file",
        "local_dir",
        "remote_dir",
    ):
        missing.extend(_missing_env_vars_in_value(task.get(k)))
    return sorted(set(missing))


def _merge_connection_and_job(connection: dict, job: dict) -> dict:
    merged = {}
    if connection:
        merged.update(connection)
    if job:
        merged.update(job)
    return merged


def _resolve_profile_tasks(data: dict, profile_name: str) -> list[dict] | None:
    """Supporte 2 formats:
    - Legacy : data[profile_name] = [ {task}, ... ]
    - Option B : data['profiles'][profile_name] = [ {connection: x, job: y, ...overrides}, ... ]
      avec data['connections'] et data['jobs'].
    """
    if not isinstance(data, dict):
        return None

    # Option B
    profiles_raw = data.get("profiles")
    profiles = cast(dict[str, Any], profiles_raw) if isinstance(profiles_raw, dict) else None
    if profiles and profile_name in profiles:
        entries = profiles.get(profile_name) or []
        if not isinstance(entries, list):
            raise TypeError(f"profiles.{profile_name} doit être une liste")

        connections_raw = data.get("connections")
        connections = (
            cast(dict[str, Any], connections_raw)
            if isinstance(connections_raw, dict)
            else {}
        )
        jobs_raw = data.get("jobs")
        jobs = cast(dict[str, Any], jobs_raw) if isinstance(jobs_raw, dict) else {}

        resolved = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise TypeError(f"profiles.{profile_name} contient une entrée non-dict")
            entry = cast(dict[str, Any], entry)

            conn_name = entry.get("connection")
            job_name = entry.get("job")
            if not conn_name or not job_name:
                raise ValueError(
                    f"profiles.{profile_name} entrée invalide: 'connection' et 'job' requis"
                )

            connection = connections.get(conn_name)
            if connection is None:
                raise KeyError(
                    f"Connexion inconnue: {conn_name} (profiles.{profile_name})"
                )
            job = jobs.get(job_name)
            if job is None:
                raise KeyError(f"Job inconnu: {job_name} (profiles.{profile_name})")

            overrides = {k: v for k, v in entry.items() if k not in {"connection", "job"}}
            task = _merge_connection_and_job(connection, job)
            task.update(overrides)
            resolved.append(task)

        return resolved

    # Legacy
    if profile_name in data:
        tasks = data.get(profile_name)
        if isinstance(tasks, list):
            return tasks

    return None


def _normalize_local_path(p: str) -> str:
    return os.path.normpath(os.path.expanduser(p))


def _normalize_remote_path(p: str) -> str:
    return str(p).replace("\\", "/")


def _is_truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on", "y"}


def _force_download_enabled(task: dict | None = None) -> bool:
    if task and "force_download" in task:
        return _is_truthy(task.get("force_download"))
    return _is_truthy(os.getenv("SMART_SFTP_FORCE_DOWNLOAD"))

# -------------------------------------------------------------------------
# LOGIQUE METIER
# -------------------------------------------------------------------------
def _mtime_close_enough(a: float | int, b: float | int, tolerance_seconds: float = 2.0) -> bool:
    try:
        return abs(float(a) - float(b)) <= float(tolerance_seconds)
    except Exception:
        return False


def is_remote_file_synced(sftp, local_path, remote_path, mtime_tolerance_seconds: float = 2.0) -> bool:
    """Retourne True si le fichier distant est considéré à jour par rapport au local.

    Règle:
    - même taille
    - remote_mtime >= local_mtime (à tolérance près)
    """
    try:
        remote_stat = sftp.stat(remote_path)
        local_stat = os.stat(local_path)

        if remote_stat.st_size != local_stat.st_size:
            return False

        if _mtime_close_enough(remote_stat.st_mtime, local_stat.st_mtime, mtime_tolerance_seconds):
            return True

        return float(remote_stat.st_mtime) >= float(local_stat.st_mtime)
    except FileNotFoundError:
        return False


def is_local_file_synced(local_path, remote_stat, mtime_tolerance_seconds: float = 2.0) -> bool:
    """Retourne True si le fichier local est considéré à jour par rapport au distant."""
    if not os.path.exists(local_path):
        return False

    local_stat = os.stat(local_path)
    if int(local_stat.st_size) != int(remote_stat.st_size):
        return False

    if _mtime_close_enough(local_stat.st_mtime, remote_stat.st_mtime, mtime_tolerance_seconds):
        return True

    return float(local_stat.st_mtime) >= float(remote_stat.st_mtime)

def ensure_remote_dir(sftp, remote_directory):
    remote_directory = _normalize_remote_path(remote_directory).rstrip("/")
    is_abs = remote_directory.startswith("/")

    dirs = [d for d in remote_directory.split("/") if d]
    path = "/" if is_abs else ""

    for d in dirs:
        if path in ("", "/"):
            path = f"{path}{d}" if is_abs else d
        else:
            path = f"{path}/{d}"

        try:
            sftp.stat(path)
        except FileNotFoundError:
            sftp.mkdir(path)


def _remote_dirname(remote_path: str) -> str:
    remote_path = _normalize_remote_path(remote_path)
    if "/" not in remote_path:
        return ""
    return remote_path.rsplit("/", 1)[0]


def _is_dotenv_file(remote_file: str) -> bool:
    """Vérifie si le fichier est un .env* (commence par '.env')."""
    name = Path(remote_file).name
    return name.startswith(".env")


def _upload_file_smart(sftp, local_file: str, remote_file: str) -> None:
    """Upload intelligent: pour les .env*, supprime d'abord le fichier distant
    pour contourner le verrou Windows; pour les autres fichiers, upload normal.
    """
    if _is_dotenv_file(remote_file):
        try:
            sftp.stat(remote_file)
            sftp.remove(remote_file)
            logger.debug(f"Fichier .env supprimé avant upload: {remote_file}")
        except FileNotFoundError:
            pass
    sftp.put(local_file, remote_file)


def upload_file(sftp, local_file: str, remote_file: str, report_lines):
    stats = {"transferred": 0, "skipped": 0, "errors": 0}
    local_file = _normalize_local_path(local_file)
    remote_file = _normalize_remote_path(remote_file)

    if not os.path.isfile(local_file):
        raise FileNotFoundError(f"Fichier local introuvable : {local_file}")

    remote_parent = _remote_dirname(remote_file)
    if remote_parent:
        ensure_remote_dir(sftp, remote_parent)

    try:
        if is_remote_file_synced(sftp, local_file, remote_file):
            stats["skipped"] += 1
        else:
            _upload_file_smart(sftp, str(local_file), remote_file)
            st = os.stat(local_file)
            sftp.utime(remote_file, (st.st_atime, st.st_mtime))
            msg = f"✅ UPLOADED: {remote_file}"
            log_copy(msg)
            report_lines.append(msg)
            stats["transferred"] += 1
    except Exception as e:
        err_msg = f"❌ ERREUR upload {local_file}: {e}"
        log(err_msg)
        logger.error(err_msg)
        report_lines.append(err_msg)
        stats["errors"] += 1

    return stats


def _download_with_locked_file_fallback(
    sftp,
    remote_path: str,
    local_path: str,
    st_atime: float,
    st_mtime: float,
) -> str | None:
    """Télécharge vers local_path; si fichier verrouillé (ou .env*), fallback vers <nom>.incoming.

    Retourne:
    - None si écrit directement dans local_path
    - le chemin fallback si écrit dans .incoming
    """
    local_p = Path(local_path)

    # Pour les fichiers .env*, utiliser directement le fallback (évite PermissionError Windows)
    if _is_dotenv_file(local_path):
        fallback = str(local_p.with_name(f"{local_p.name}.incoming"))
        try:
            sftp.get(remote_path, fallback)
            os.utime(fallback, (st_atime, st_mtime))
            logger.debug(f"Fichier .env téléchargé en fallback: {fallback}")
            return fallback
        except Exception as fallback_exc:
            raise RuntimeError(
                f"Échec download .env {remote_path} vers fallback {fallback}: {fallback_exc}"
            ) from fallback_exc

    try:
        sftp.get(remote_path, local_path)
        os.utime(local_path, (st_atime, st_mtime))
        return None
    except PermissionError as exc:
        fallback = str(local_p.with_name(f"{local_p.name}.incoming"))
        try:
            sftp.get(remote_path, fallback)
            os.utime(fallback, (st_atime, st_mtime))
            logger.warning(
                f"Fichier local verrouillé ({local_path}) -> fallback incoming utilisé: {fallback}"
            )
            return fallback
        except Exception as fallback_exc:
            raise RuntimeError(
                f"Permission denied sur {local_path}, et fallback {fallback} en échec: {fallback_exc}"
            ) from exc


def download_file(sftp, remote_file: str, local_file: str, report_lines, *, force_download: bool = False):
    stats = {"transferred": 0, "skipped": 0, "errors": 0}
    remote_file = _normalize_remote_path(remote_file)
    local_file = _normalize_local_path(local_file)

    # Si local_file est un répertoire, ajouter le nom du fichier distant
    local_path = Path(local_file)
    if local_file.endswith(('/', '\\')) or local_path.is_dir():
        remote_filename = Path(remote_file).name
        local_file = str(local_path / remote_filename)
        log(f"📁 Destination répertoire détectée, fichier: {remote_filename}")

    local_parent = str(Path(local_file).parent)
    os.makedirs(local_parent, exist_ok=True)

    try:
        remote_stat = sftp.stat(remote_file)
        if (not force_download) and is_local_file_synced(local_file, remote_stat):
            stats["skipped"] += 1
        else:
            fallback_target = _download_with_locked_file_fallback(
                sftp,
                remote_file,
                str(local_file),
                remote_stat.st_atime,
                remote_stat.st_mtime,
            )
            if fallback_target is None:
                msg = f"✅ DOWNLOADED: {remote_file}"
            else:
                msg = f"⚠️ DOWNLOADED (LOCKED->INCOMING): {remote_file} -> {fallback_target}"
            log_copy(msg)
            report_lines.append(msg)
            stats["transferred"] += 1
    except Exception as e:
        err_msg = f"❌ ERREUR download {remote_file}: {e}"
        log(err_msg)
        logger.error(err_msg)
        report_lines.append(err_msg)
        stats["errors"] += 1

    return stats


def run_profile(profile_name: str, config_file: str = "config/smart_sftp.yaml"):
    data = load_config(config_file)

    tasks = _resolve_profile_tasks(data, profile_name)
    if tasks is None:
        available = []
        if isinstance(data, dict):
            available.extend([k for k in data.keys() if k not in {"connections", "jobs", "profiles"}])
            if isinstance(data.get("profiles"), dict):
                available.extend(list(data["profiles"].keys()))
        print(f"Erreur : Le profil '{profile_name}' n'existe pas dans {config_file}")
        print(f"Profils disponibles : {sorted(set(available))}")
        return
    msg_start = f"=== Démarrage du profil : {profile_name.upper()} ({len(tasks)} tâches) ==="
    print(msg_start)
    logger.info(msg_start)

    for i, task in enumerate(tasks, 1):
        direction = task.get("direction", "upload")

        host = task.get("host")
        port = task.get("port", 22)
        user = task.get("user")
        key = task.get("key")
        password = task.get("password")

        local_file = task.get("local_file")
        remote_file = task.get("remote_file")
        local_dir = task.get("local_dir")
        remote_dir = task.get("remote_dir")

        msg_task = f"\n[{i}/{len(tasks)}] SFTP {direction.upper()} host={host}:{port}"
        print(msg_task)
        logger.info(msg_task)

        missing_env = _validate_task_env(task)
        if missing_env:
            continue

        if not host or not user:
            msg_err = " [CRITIQUE] host/user manquants"
            print(msg_err)
            logger.error(msg_err)
            continue

        report_lines = []

        # Timestamp cache option from task config
        use_timestamp_cache = _is_truthy(task.get("timestamp_cache"))
        timestamp_cache = None
        if use_timestamp_cache and local_dir:
            timestamp_cache = TimestampCache(Path(local_dir))
            log(f"📋 Timestamp cache activé: {timestamp_cache.cache_file}")

        # Exclusions from task config
        exclude = task.get("exclude")
        if exclude:
            log(f"🚫 Exclusions: {exclude}")

        sftp, transport = connect_sftp(host, port, user, key, password)
        try:
            if local_file or remote_file:
                if not local_file or not remote_file:
                    raise ValueError("local_file et remote_file doivent être définis ensemble")

                force_download = direction == "download" and _force_download_enabled(task)
                if force_download:
                    msg_force = " [INFO] mode force download actif (bypass skip size/mtime)"
                    print(msg_force)
                    logger.info(msg_force)

                if direction == "upload":
                    upload_file(sftp, local_file, remote_file, report_lines)
                elif direction == "download":
                    download_file(
                        sftp,
                        remote_file,
                        local_file,
                        report_lines,
                        force_download=force_download,
                    )
                else:
                    raise ValueError(f"direction invalide: {direction}")
            else:
                if not local_dir or not remote_dir:
                    raise ValueError("local_dir et remote_dir doivent être définis ensemble")

                local_dir = _normalize_local_path(local_dir)
                remote_dir = _normalize_remote_path(remote_dir)

                force_download = direction == "download" and _force_download_enabled(task)
                if force_download:
                    msg_force = " [INFO] mode force download actif (bypass skip size/mtime)"
                    print(msg_force)
                    logger.info(msg_force)

                if direction == "upload":
                    if not os.path.exists(local_dir):
                        raise FileNotFoundError(f"Dossier local introuvable : {local_dir}")
                    pattern = task.get("pattern")
                    upload_recursive(sftp, local_dir, remote_dir, report_lines, timestamp_cache=timestamp_cache, exclude=exclude, pattern=pattern, host=host, port=port, user=user, key=key, password=password)
                elif direction == "download":
                    pattern = task.get("pattern")
                    download_recursive(
                        sftp,
                        remote_dir,
                        local_dir,
                        report_lines,
                        force_download=force_download,
                        timestamp_cache=timestamp_cache,
                        pattern=pattern,
                    )
                else:
                    raise ValueError(f"direction invalide: {direction}")

            msg_ok = " ✓ Terminé"
            print(msg_ok)
            logger.info(msg_ok)
        except Exception as e:
            msg_err = f" [CRITIQUE] Echec de la tâche : {e}"
            print(msg_err)
            logger.error(msg_err)
        finally:
            try:
                sftp.close()
            except Exception:
                pass
            try:
                transport.close()
            except Exception:
                pass

    msg_end = f"\n=== Profil {profile_name} terminé ==="
    print(msg_end)
    logger.info(msg_end)

# --- UPLOAD ---
def _upload_single_file_with_retry(sftp, local_file_path, remote_file_path, host, port, user, key, password, max_retries=3):
    """Upload un fichier avec reconnexion automatique si la socket est fermée."""
    for attempt in range(max_retries):
        try:
            _upload_file_smart(sftp, str(local_file_path), remote_file_path)
            return sftp  # Retourne le sftp (potentiellement reconnecté)
        except (paramiko.SSHException, OSError) as e:
            if "Socket is closed" in str(e) or "closed" in str(e).lower():
                if attempt < max_retries - 1:
                    logger.warning(f"Connexion perdue, tentative de reconnexion ({attempt + 1}/{max_retries})...")
                    try:
                        sftp.close()
                    except:
                        pass
                    try:
                        sftp, transport = connect_sftp(host, port, user, key, password)
                        # Réessayer l'upload avec la nouvelle connexion
                        _upload_file_smart(sftp, str(local_file_path), remote_file_path)
                        return sftp  # Retourne la nouvelle connexion
                    except Exception as reconnect_err:
                        logger.error(f"Échec reconnexion: {reconnect_err}")
                        raise
                else:
                    raise
            else:
                raise
    return sftp
def upload_recursive(sftp, local_dir, remote_dir, report_lines, *, timestamp_cache: TimestampCache | None = None, exclude: list[str] | None = None, pattern: str | None = None, host=None, port=None, user=None, key=None, password=None):
    stats = {"transferred": 0, "skipped": 0, "errors": 0}
    local_dir = Path(local_dir)
    remote_base = remote_dir.rstrip('/')

    # Log pattern si défini
    if pattern:
        log(f"🔍 Pattern wildcard: {pattern}")

    # On garde une trace des paires (dossier_local, dossier_distant) pour fixer les dates à la fin
    dirs_to_fix_timestamps = []

    for root, dirs, files in os.walk(local_dir):
        # Exclure les sous-dossiers (pruning) - modifier dirs en place
        if exclude:
            original_dirs = list(dirs)
            dirs[:] = [
                d for d in dirs
                if not _should_exclude(str(Path(root).relative_to(local_dir) / d), exclude)
            ]
            for excluded_dir in set(original_dirs) - set(dirs):
                log_copy(f"EXCLUSION (prune): dossier '{excluded_dir}' dans {root}")

        rel_path = Path(root).relative_to(local_dir)
        remote_root = f"{remote_base}/{rel_path}".replace("\\", "/").rstrip('/')

        # Création dossier distant si besoin
        if str(rel_path) != ".":
            ensure_remote_dir(sftp, remote_root)
        else:
            ensure_remote_dir(sftp, remote_base)

        # On mémorise ce dossier pour plus tard (fix timestamps)
        dirs_to_fix_timestamps.append((Path(root), remote_root))

        logger.debug(f"Scanning {root}: {len(files)} fichier(s) trouvé(s)")

        # Traitement des fichiers
        for file in files:
            local_file_path = Path(root) / file
            remote_file_path = f"{remote_root}/{file}"

            # Vérifier les exclusions (utiliser le chemin relatif)
            rel_file_path_for_exclude = str(Path(root).relative_to(local_dir) / file).replace("\\", "/")
            if _should_exclude(rel_file_path_for_exclude, exclude):
                logger.debug(f"Fichier exclu: {rel_file_path_for_exclude}")
                continue

            # Vérifier le pattern wildcard (appliqué après exclusions)
            if not _should_include(file, pattern):
                logger.debug(f"Fichier ignoré (pattern): {file}")
                continue

            # Vérifier que le fichier existe toujours (protection contre race condition)
            if not local_file_path.exists():
                logger.debug(f"Fichier ignoré (n'existe plus): {local_file_path}")
                continue

            try:
                st = os.stat(local_file_path)
                rel_file_path = str(local_file_path.relative_to(local_dir)).replace("\\", "/")

                # Check if file exists on remote first
                remote_exists = True
                try:
                    sftp.stat(remote_file_path)
                except FileNotFoundError:
                    remote_exists = False

                # Check timestamp cache only if remote exists
                use_cache = False
                if remote_exists and timestamp_cache:
                    use_cache = timestamp_cache.is_synced(rel_file_path, st.st_mtime, st.st_size)

                if use_cache:
                    logger.debug(f"Fichier skippé (cache): {rel_file_path}")
                    stats["skipped"] += 1
                elif remote_exists and is_remote_file_synced(sftp, local_file_path, remote_file_path):
                    logger.debug(f"Fichier skippé (remote sync): {rel_file_path}")
                    stats["skipped"] += 1
                else:
                    # Transfert (intelligent: gère les .env* verrouillés sous Windows)
                    # Avec reconnexion automatique si la socket est fermée
                    sftp = _upload_single_file_with_retry(
                        sftp, local_file_path, remote_file_path,
                        host, port, user, key, password
                    )

                    # Sauvegarder dans le cache JSON
                    if timestamp_cache:
                        timestamp_cache.set(rel_file_path, st.st_mtime, st.st_size)

                    # Essayer de préserver sur le serveur (mais ignorer l'échec)
                    try:
                        sftp.utime(remote_file_path, (st.st_atime, st.st_mtime))
                        # Vérifier si la date a été appliquée
                        try:
                            remote_stat = sftp.stat(remote_file_path)
                            log(f"  📅 Fichier date: local={st.st_mtime}, remote={remote_stat.st_mtime}")
                            if abs(remote_stat.st_mtime - st.st_mtime) > 2:
                                log(f"  ⚠️ Date fichier incohérente!")
                        except Exception as e:
                            log(f"  ⚠️ Impossible de vérifier date fichier: {e}")
                    except Exception as e:
                        log(f"  ⚠️ utime échoué pour {remote_file_path}: {e}")

                    msg = f"✅ UPLOADED: {remote_file_path}"
                    log_copy(msg)
                    report_lines.append(msg)
                    stats["transferred"] += 1

            except FileNotFoundError:
                # Race condition: fichier supprimé entre os.walk() et os.stat()
                logger.debug(f"Fichier ignoré (supprimé pendant le scan): {local_file_path}")
                continue
            except Exception as e:
                err_msg = f"❌ ERREUR upload {file}: {e}"
                log(err_msg)
                logger.error(err_msg)
                report_lines.append(err_msg)
                stats["errors"] += 1

    # Sauvegarder le cache JSON après tous les uploads
    if timestamp_cache:
        timestamp_cache.save()
        log(f"💾 Cache timestamps sauvegardé: {timestamp_cache.cache_file}")

    # --- PHASE 2 : Rétablissement des dates des dossiers distants ---
    dirs_to_fix_timestamps.sort(key=lambda x: len(str(x[0])), reverse=True)

    log(f"🔧 Correction des dates de {len(dirs_to_fix_timestamps)} dossiers distants...")
    success_count = 0
    for local_p, remote_p in dirs_to_fix_timestamps:
        try:
            st = os.stat(local_p)
            log(f"  → Dossier local: {local_p} mtime={st.st_mtime}")
            log(f"  → Dossier distant: {remote_p}")
            sftp.utime(remote_p, (st.st_atime, st.st_mtime))
            # Vérifier que la date a été appliquée
            try:
                remote_stat = sftp.stat(remote_p)
                log(f"  ✅ Date appliquée: remote mtime={remote_stat.st_mtime} (attendu: {st.st_mtime})")
                if abs(remote_stat.st_mtime - st.st_mtime) < 2:
                    success_count += 1
                else:
                    log(f"  ⚠️ Date incohérente après application!")
            except Exception as verify_err:
                log(f"  ⚠️ Impossible de vérifier la date: {verify_err}")
                success_count += 1  # On compte quand même car pas d'erreur
        except Exception as e:
            log(f"  ❌ Impossible de dater le dossier distant {remote_p}: {e}")
    log(f"📅 Dates dossiers: {success_count}/{len(dirs_to_fix_timestamps)} corrigées")

    return stats

# --- DOWNLOAD ---
def download_recursive(
    sftp,
    remote_dir,
    local_dir,
    report_lines,
    stats=None,
    *,
    force_download: bool = False,
    timestamp_cache: TimestampCache | None = None,
    pattern: str | None = None,
):
    if stats is None:
        stats = {"transferred": 0, "skipped": 0, "errors": 0}

    remote_dir = remote_dir.rstrip('/')
    local_dir = Path(local_dir)
    local_dir.mkdir(parents=True, exist_ok=True)

    # Log pattern si défini
    if pattern:
        log(f"🔍 Pattern wildcard: {pattern}")

    try:
        # --- PHASE 0 : Télécharger le cache en premier si présent ---
        cache_file_name = ".sftp_timestamps.json"
        remote_cache_path = f"{remote_dir}/{cache_file_name}"
        local_cache_path = local_dir / cache_file_name

        try:
            sftp.stat(remote_cache_path)
            # Le cache existe sur le serveur, le télécharger en premier
            _download_with_locked_file_fallback(
                sftp,
                remote_cache_path,
                str(local_cache_path),
                0, 0  # dates dummy, on les corrigera après
            )
            log(f"📋 Cache téléchargé: {local_cache_path}")
            # Recharger le cache si on a un timestamp_cache
            if timestamp_cache and local_cache_path.exists():
                try:
                    with open(local_cache_path, 'r') as f:
                        timestamp_cache.data = json.load(f)
                    log(f"📋 Cache rechargé: {len(timestamp_cache.data)} entrées")
                except Exception as e:
                    log(f"⚠️ Impossible de recharger le cache: {e}")
        except FileNotFoundError:
            pass  # Pas de cache sur le serveur

        for item in sftp.listdir_attr(remote_dir):
            remote_path = f"{remote_dir}/{item.filename}"
            local_path = local_dir / item.filename

            # Skip le fichier cache (déjà téléchargé en PHASE 0)
            if item.filename == ".sftp_timestamps.json":
                continue

            if stat.S_ISDIR(item.st_mode):
                download_recursive(
                    sftp,
                    remote_path,
                    local_path,
                    report_lines,
                    stats,
                    force_download=force_download,
                    timestamp_cache=timestamp_cache,
                    pattern=pattern,
                )
            else:
                # Vérifier le pattern wildcard (appliqué avant download)
                if not _should_include(item.filename, pattern):
                    logger.debug(f"Fichier ignoré (pattern): {item.filename}")
                    continue

                try:
                    rel_file_path = str(local_path.relative_to(timestamp_cache.local_dir if timestamp_cache else local_dir)).replace("\\", "/")
                    log(f"  🔍 CLEF CHERCHEE: '{rel_file_path}'")

                    # Check timestamp cache first if available
                    use_cache = False
                    if timestamp_cache:
                        cached = timestamp_cache.get(rel_file_path)
                        if cached and os.path.exists(local_path):
                            local_stat = os.stat(local_path)
                            if cached["mtime"] == local_stat.st_mtime and cached["size"] == local_stat.st_size:
                                use_cache = True

                    if (not force_download) and (use_cache or is_local_file_synced(local_path, item)):
                        stats["skipped"] += 1
                    else:
                        # Transfert
                        fallback_target = _download_with_locked_file_fallback(
                            sftp,
                            remote_path,
                            str(local_path),
                            item.st_atime,
                            item.st_mtime,
                        )

                        # Restaurer le timestamp depuis le cache si disponible
                        if timestamp_cache:
                            cached = timestamp_cache.get(rel_file_path)
                            if cached:
                                if os.path.exists(local_path):
                                    try:
                                        os.utime(str(local_path), (cached["mtime"], cached["mtime"]))
                                        log_copy(f"📅 RESTORED: {rel_file_path} mtime={cached['mtime']}")
                                    except Exception as e:
                                        log_copy(f"⚠️ ERREUR restore timestamp: {rel_file_path}: {e}")
                                else:
                                    log_copy(f"⚠️ Fichier inexistant pour restore: {local_path}")
                            else:
                                log_copy(f"⚠️ PAS DE CACHE: {rel_file_path}")

                        if fallback_target is None:
                            msg = f"✅ DOWNLOADED: {remote_path}"
                        else:
                            msg = (
                                f"⚠️ DOWNLOADED (LOCKED->INCOMING): "
                                f"{remote_path} -> {fallback_target}"
                            )
                        log_copy(msg)
                        report_lines.append(msg)
                        stats["transferred"] += 1

                except Exception as e:
                    err_msg = f"❌ ERREUR download {item.filename}: {e}"
                    log(err_msg)
                    logger.error(err_msg)
                    report_lines.append(err_msg)
                    stats["errors"] += 1

        # --- APRES traitement du contenu : dater le dossier local ---
        try:
            remote_dir_stat = sftp.stat(remote_dir)
            os.utime(local_dir, (remote_dir_stat.st_atime, remote_dir_stat.st_mtime))
        except Exception as e:
            logger.warning(f"Impossible de dater le dossier local {local_dir}: {e}")

    except Exception as e:
        err_msg = f"❌ ERREUR lecture dossier {remote_dir}: {e}"
        log(err_msg)
        logger.error(err_msg)
        stats["errors"] += 1

    return stats

# -------------------------------------------------------------------------
# MAIN
# -------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Module Smart SFTP pour NicePipe")
    parser.add_argument("profile", nargs="?", help="Nom du profil YAML à exécuter")
    parser.add_argument("--config", default="config/smart_sftp.yaml", help="Chemin du fichier YAML (défaut: config/smart_sftp.yaml)")
    parser.add_argument("--host")
    parser.add_argument("--port", default=22, type=int)
    parser.add_argument("--user")
    parser.add_argument("--key", help="Chemin clé privée SSH")
    parser.add_argument("--password", help="Mot de passe SSH")
    parser.add_argument("--local")
    parser.add_argument("--remote")
    parser.add_argument("--direction", choices=['upload', 'download'], default='upload')
    parser.add_argument("--pattern", help="Pattern wildcard pour filtrer les fichiers (ex: *.md, report_*.pdf)")
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Force le download (ignore la logique de skip size/mtime).",
    )
    args = parser.parse_args()
    password = args.password or os.getenv("SMART_SFTP_PASSWORD") or os.getenv("SFTP_PASSWORD")

    if args.profile:
        run_profile(args.profile, args.config)
        return

    missing = []
    if not args.host:
        missing.append("--host")
    if not args.user:
        missing.append("--user")
    if not args.local:
        missing.append("--local")
    if not args.remote:
        missing.append("--remote")
    if missing:
        parser.error("Arguments manquants: " + ", ".join(missing))

    log_copy(f"--- START smart_sftp | {args.direction.upper()} | host={args.host}:{args.port} ---")

    sftp, transport = connect_sftp(args.host, args.port, args.user, args.key, password)

    final_stats = {"transferred": 0, "skipped": 0, "errors": 0}
    report_lines = []

    try:
        if args.direction == 'upload':
            if not os.path.exists(args.local):
                raise FileNotFoundError(f"Dossier local introuvable : {args.local}")
            final_stats = upload_recursive(sftp, args.local, args.remote, report_lines, pattern=args.pattern, host=args.host, port=args.port, user=args.user, key=args.key, password=password)

        elif args.direction == 'download':
            final_stats = download_recursive(
                sftp,
                args.remote,
                args.local,
                report_lines,
                force_download=args.force_download,
                pattern=args.pattern,
            )

    finally:
        try:
            sftp.close()
        except Exception:
            pass
        try:
            transport.close()
        except Exception:
            pass

    if report_lines:
        report_text = "\n".join(report_lines)
    else:
        report_text = "Aucun nouveau fichier transféré."

    data_payload = {
        "sftp_last_run": datetime.now().isoformat(),
        "sftp_transferred": final_stats.get("transferred", 0),
        "sftp_skipped": final_stats.get("skipped", 0),
        "sftp_errors": final_stats.get("errors", 0),
        "sftp_report": report_text,
    }

    print(f"::DATA:: {json.dumps(data_payload)}")
    log_copy(f"--- END smart_sftp | transferred={data_payload['sftp_transferred']} skipped={data_payload['sftp_skipped']} errors={data_payload['sftp_errors']} ---")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        capture_sentry_exception(exc, module="smart_sftp")
        raise
