"""A village's Terraform state as `terraform state pull` prints it (JSON): the instances it holds, read as `verso
r1-migrate` reads them — what `verso r1-move` and `verso folds-repin --person` never move a key into."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from verso.core.targets.geni import address

__all__ = ["held", "read"]


def held(state: Mapping[str, Any]) -> set[str]:
    """Every instance of a managed resource of the root module the state holds, as HCL writes its address
    (`geni_profile.p["<key>"]`, a label); a data source's, a module's, what is no address, none."""
    out: set[str] = set()
    for resource in state.get("resources") or []:
        if resource.get("mode") == "data" or resource.get("module"):
            continue
        for instance in resource.get("instances") or []:
            try:
                a = address.from_state(resource, instance)
                out.add(f"{a.rtype}.{a.label}" if a.key is None else f"{a.rtype}.{a.label}[{address.hcl_string(a.key)}]")
            except ValueError:
                continue
    return out


def read(path: Path) -> set[str]:
    """`held` of the state file at `path`; OSError or ValueError where it cannot be read."""
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict):
        raise ValueError("not a state")
    return held(state)
