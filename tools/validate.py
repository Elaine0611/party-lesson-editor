"""Validate the standalone skill package with the Python standard library."""
import json
import re
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    skill = root / "party-lesson-editor"
    errors = []
    if (root / "skills").exists():
        errors.append("Unexpected nested skills directory")
    body = (skill / "SKILL.md").read_text(encoding="utf-8")
    if not re.match(r"\A---\nname: party-lesson-editor\ndescription: .+\nlicense: .+\n---\n", body):
        errors.append("Invalid frontmatter")
    for path in [root / "README.md", skill / "SKILL.md", *(skill / "references").rglob("*.md")]:
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" not in target and not target.startswith("#"):
                if not (path.parent / target.split("#")[0]).exists():
                    errors.append(f"Broken reference: {path.relative_to(root)} -> {target}")
    catalog = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    plugins = catalog["plugins"]
    if len(plugins) != 1 or plugins[0]["skills"] != ["./party-lesson-editor"]:
        errors.append("Marketplace must contain only party-lesson-editor")
    for error in errors:
        print(error)
    print(f"Validation {'failed' if errors else 'passed'}: {len(errors)} error(s)")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
