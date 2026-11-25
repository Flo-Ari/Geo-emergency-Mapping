"""Compatibility entry point; preserve existing secrets and configuration."""
from manage import main

if __name__ == '__main__':
    raise SystemExit(main(['init']))
