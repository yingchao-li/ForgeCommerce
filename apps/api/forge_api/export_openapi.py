"""Write the OpenAPI document to a file: python -m forge_api.export_openapi <path>. Used by packages/api-contracts."""
import json
import sys

from forge_api.main import create_app


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "-"
    doc = json.dumps(create_app().openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if target == "-":
        sys.stdout.write(doc)
    else:
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(doc)


if __name__ == "__main__":
    main()
