#!/usr/bin/env python
"""Medieval Sources Network – comandi di gestione Django.

Copyright (C) 2026 Alessandro De Troia (ORCID 0009-0004-0661-6516).
Licenza: GNU AGPL v3.0 o successiva.
"""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
