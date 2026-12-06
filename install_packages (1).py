"""
install_packages.py
RUN THIS FILE ONCE (press the Run button in VS Code).
It installs the two libraries the application needs:
  - PyQt6            (the graphical user interface)
  - psycopg2-binary  (the connection between Python and PostgreSQL)
"""

import subprocess
import sys

PACKAGES = ["PyQt6", "psycopg2-binary"]

print("Installing:", ", ".join(PACKAGES))
print("Please wait, this can take 1-3 minutes...\n")
result = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", *PACKAGES])

if result.returncode == 0:
    print("\nDONE. Both libraries are installed.")
    print("Next: open db_config.ini, type your PostgreSQL password, save, then run main.py")
else:
    print("\nSomething went wrong. Check your internet connection and run this file again.")
