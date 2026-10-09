"""Tests for app.services.heatmap_builder — pure Python, no external deps."""
from app.services.heatmap_builder import build_heatmap


def test_builds_nested_directory_structure():
    files = [
        ("src/auth/login.py", "id1", "HIGH"),
        ("src/auth/token.py", "id2", "HIGH"),
        ("src/auth/utils.py", "id3", "LOW"),
        ("src/payment/payment.py", "id4", "HIGH"),
        ("src/payment/invoice.py", "id5", "MEDIUM"),
    ]
    tree = build_heatmap(files)

    assert [c.name for c in tree.children] == ["src"]
    src = tree.children[0]
    assert {c.name for c in src.children} == {"auth", "payment"}

    auth = next(c for c in src.children if c.name == "auth")
    login = next(c for c in auth.children if c.name == "login.py")
    assert login.is_file and login.file_id == "id1" and login.risk_label == "HIGH"
    assert login.path == "src/auth/login.py"


def test_directory_nodes_never_carry_their_own_risk_label():
    tree = build_heatmap([("a/b/c.py", "id1", "HIGH")])

    def walk(node):
        if not node.is_file:
            assert node.risk_label is None
        for child in node.children:
            walk(child)

    walk(tree)


def test_top_level_file_with_no_directory():
    tree = build_heatmap([("README.md", "id1", "LOW")])
    assert len(tree.children) == 1
    assert tree.children[0].is_file


def test_empty_file_list_returns_empty_tree():
    tree = build_heatmap([])
    assert tree.children == []
