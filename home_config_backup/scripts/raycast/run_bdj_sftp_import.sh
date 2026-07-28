#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Bdj_sftp_import
# @raycast.mode compact

# Optional parameters:
# @raycast.icon 🐍
# @raycast.packageName Python Scripts

# Command to execute
cd /Users/danielcallebaut/pythons/bdj_fac
source .venv/bin/activate
python sftp_importer.py
