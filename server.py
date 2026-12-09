#!/usr/bin/env python3
"""atelier — thin entrypoint. Transport lives in services/http/server.py."""

from services.http.server import main

if __name__ == "__main__":
    main()
