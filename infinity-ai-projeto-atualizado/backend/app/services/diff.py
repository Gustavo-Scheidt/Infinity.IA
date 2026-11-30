"""Diff por hash entre duas versões."""


def compute_diff(previous: dict[str, str], current: dict[str, str]) -> dict:
    """previous/current: {path: sha256}. Retorna mudanças por arquivo e estatísticas."""
    changes: dict[str, str] = {}
    for path, digest in current.items():
        if path not in previous:
            changes[path] = "added"
        elif previous[path] != digest:
            changes[path] = "modified"
        else:
            changes[path] = "unchanged"
    removed = sorted(set(previous) - set(current))
    stats = {
        "added": sum(1 for c in changes.values() if c == "added"),
        "modified": sum(1 for c in changes.values() if c == "modified"),
        "unchanged": sum(1 for c in changes.values() if c == "unchanged"),
        "removed": len(removed),
        "removed_files": removed,
    }
    return {"changes": changes, "stats": stats}
