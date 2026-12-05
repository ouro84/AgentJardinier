"""Module entrypoint: ``python -m agentjardinier`` (the Dockerfile CMD).

``python -m agentjardinier export-evaluation`` writes the frozen evaluation
export instead of starting the service (ADR 0011, #23).
"""

import sys

if sys.argv[1:] == ["export-evaluation"]:
    from agentjardinier.export import cli

    sys.exit(cli())

from agentjardinier.main import main

main()
