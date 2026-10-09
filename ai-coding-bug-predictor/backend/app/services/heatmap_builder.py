"""Builds a directory-tree structure from a flat list of analyzed files,
for spec section 14's risk heatmap. Pure path-string logic — no
filesystem access, no external dependencies.
"""
from dataclasses import dataclass, field


@dataclass
class HeatmapNode:
    name: str
    path: str
    is_file: bool
    file_id: str | None = None
    risk_label: str | None = None
    children: list["HeatmapNode"] = field(default_factory=list)


def build_heatmap(file_entries: list[tuple[str, str, str]]) -> HeatmapNode:
    """`file_entries`: (relative_path, file_id, risk_label) tuples, where
    relative_path uses '/' separators (matching repository_parser's
    output on the Linux deployment target). Returns a single root node
    (name="") whose children are the top-level files/directories.
    Directory nodes carry no risk_label of their own — see analysis.py's
    schema docstring for why that's a deliberate choice, not an omission.
    """
    root = HeatmapNode(name="", path="", is_file=False)
    nodes_by_path: dict[str, HeatmapNode] = {"": root}

    for relative_path, file_id, risk_label in file_entries:
        parts = relative_path.split("/")
        current_path = ""
        for i, part in enumerate(parts):
            parent_path = current_path
            current_path = f"{current_path}/{part}" if current_path else part
            is_last_part = i == len(parts) - 1

            if current_path not in nodes_by_path:
                node = HeatmapNode(
                    name=part,
                    path=current_path,
                    is_file=is_last_part,
                    file_id=file_id if is_last_part else None,
                    risk_label=risk_label if is_last_part else None,
                )
                nodes_by_path[current_path] = node
                nodes_by_path[parent_path].children.append(node)

    return root
