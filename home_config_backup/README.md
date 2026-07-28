# Home config backup

Copies versionnees de quelques fichiers personnels utiles a ce workspace.

Mettre a jour la sauvegarde:

```bash
./backup_home_config.sh
```

Verifier ce qui serait synchronise sans modifier la copie:

```bash
./backup_home_config.sh --dry-run
```

Contenu sauvegarde:

- `~/.zshrc` vers `home_config_backup/zshrc`
- `~/scripts/` vers `home_config_backup/scripts/`

Exclusions volontaires:

- dossiers `.git/` imbriques
- fichiers `.DS_Store`
- fichiers `*.log`
