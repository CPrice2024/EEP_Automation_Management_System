"""Opt-in staging hold settings, fixed at process import time.

This is not production authentication or a deployment configuration.
"""
import os

STAGING_HOLD = os.environ.get('EEP_STAGE2_HOLD', '') == '1'
STAGING_AUTH_DB = os.environ.get('EEP_STAGE2_AUTH_DB', '').strip()
STAGING_ORIGIN = os.environ.get('EEP_STAGE2_ORIGIN', '').strip()
