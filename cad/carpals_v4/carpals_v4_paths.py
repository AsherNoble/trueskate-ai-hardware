"""Portable paths for construction inputs and external CAD evidence."""
from pathlib import Path
import os
CODE = Path(__file__).resolve().parent
RUN = Path(os.environ.get('FRANKENHAND_EVIDENCE', Path.home()/'TrueSkate-evidence'/'CARPALS-V4-20261029'))
REFERENCE = Path(os.environ.get('FRANKENHAND_REFERENCE', Path.home()/'Projects'/'Robotics & hardware'/'Frankenhand_tmp_backup_2026-10-29'/'orca_carpals'))
ORCA_BASE = Path(os.environ.get('ORCA_V2_BASE', Path.home()/'Projects'/'Robotics & hardware'/'Robotic hands'/'orcahand_hardware'/'orca_v2'/'base'))
