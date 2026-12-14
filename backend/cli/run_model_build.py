"""Internal API-reserved CPU build supervisor, explicit parent handoff required."""
from pathlib import Path
import argparse

from backend.services.model_build_runtime import run_reserved
from render_engine.jobs.operation_logging import inherited_context, default_sink


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', required=True, type=Path)
    args = parser.parse_args()
    with inherited_context(default_sink()):
        run_reserved(args.job)


if __name__ == '__main__':
    main()
