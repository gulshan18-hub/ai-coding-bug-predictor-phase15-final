"""Static code analysis for Python source files.

Computes the complexity/structure metrics from spec section 7A using the
standard library `ast` module plus Radon. Every function here is pure —
source text in, a metrics object out, no filesystem or network access —
which is what makes it independently testable in Phase 3, well before the
ingestion/API layers exist.
"""
import ast
import re
from dataclasses import dataclass, field

from radon.complexity import cc_visit
from radon.raw import analyze as radon_raw_analyze
from radon.visitors import Function as RadonFunction

_TODO_PATTERN = re.compile(r"#.*\b(?:TODO|FIXME)\b", re.IGNORECASE)


@dataclass
class FunctionInfo:
    """Per-function detail, kept for later phases (function-level features,
    the File Details view) even though today's output is file-level."""

    name: str
    lineno: int
    end_lineno: int
    length: int
    complexity: int


@dataclass
class CodeMetrics:
    """File-level static analysis result — mirrors the `code_metrics` table
    from the Phase 1 schema."""

    path: str
    loc: int = 0
    sloc: int = 0
    comment_loc: int = 0
    blank_loc: int = 0
    num_functions: int = 0
    num_classes: int = 0
    avg_function_length: float = 0.0
    max_function_length: int = 0
    max_nesting_depth: int = 0
    num_imports: int = 0
    num_dependencies: int = 0
    num_exception_handlers: int = 0
    todo_count: int = 0
    cyclomatic_complexity: int = 0
    max_function_complexity: int = 0
    functions: list[FunctionInfo] = field(default_factory=list)
    parse_error: str | None = None


class _NestingVisitor(ast.NodeVisitor):
    """Tracks the deepest level of control-flow nesting in a file.

    Counts if/for/while/try/with (and their async variants). Function and
    class boundaries are *not* counted — this measures how tangled the
    control flow is, not how many functions are defined.
    """

    def __init__(self) -> None:
        self.max_depth = 0
        self._depth = 0

    def _enter_block(self, node: ast.AST) -> None:
        self._depth += 1
        self.max_depth = max(self.max_depth, self._depth)
        self.generic_visit(node)
        self._depth -= 1

    visit_If = _enter_block
    visit_For = _enter_block
    visit_AsyncFor = _enter_block
    visit_While = _enter_block
    visit_Try = _enter_block
    visit_With = _enter_block
    visit_AsyncWith = _enter_block


def _count_raw_lines(source: str) -> tuple[int, int, int, int]:
    """Fallback line counter for source Radon's tokenizer can't handle.

    Returns (loc, sloc, comment_loc, blank_loc). Cruder than Radon — a line
    ending in a trailing comment counts as commented rather than source —
    but it never raises, which is the point.
    """
    lines = source.splitlines()
    loc = len(lines)
    blank_loc = sum(1 for line in lines if not line.strip())
    comment_loc = sum(1 for line in lines if line.strip().startswith("#"))
    sloc = max(loc - blank_loc - comment_loc, 0)
    return loc, sloc, comment_loc, blank_loc


def _extract_dependency_names(tree: ast.Module) -> set[str]:
    """Unique module names this file imports — distinct from num_imports,
    which counts statements. `import os` and `import os.path` both depend
    on just "os"; this counts that as one dependency, not two.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module.split(".")[0])
            else:
                names.add("." * node.level)  # bare `from . import x`
    return names


def analyze_file(path: str, source: str) -> CodeMetrics:
    """Compute static metrics for one Python file's source text.

    Never raises on bad input: a syntax error or tokenizer failure is
    recorded in `parse_error` and the rest of the result degrades to safe
    defaults, rather than the caller having to wrap every file in a
    try/except (spec section 23 explicitly wants malformed files handled).
    """
    todo_count = len(_TODO_PATTERN.findall(source))

    try:
        raw = radon_raw_analyze(source)
        loc, sloc, comment_loc, blank_loc = raw.loc, raw.sloc, raw.comments, raw.blank
    except Exception:
        loc, sloc, comment_loc, blank_loc = _count_raw_lines(source)

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return CodeMetrics(
            path=path,
            loc=loc, sloc=sloc, comment_loc=comment_loc, blank_loc=blank_loc,
            todo_count=todo_count,
            parse_error=f"{type(exc).__name__}: {exc.msg} (line {exc.lineno})",
        )

    num_functions = sum(
        1 for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    )
    num_classes = sum(1 for node in ast.walk(tree) if isinstance(node, ast.ClassDef))
    num_imports = sum(
        1 for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
    )
    num_dependencies = len(_extract_dependency_names(tree))
    num_exception_handlers = sum(
        1 for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler)
    )

    nesting = _NestingVisitor()
    nesting.visit(tree)

    functions: list[FunctionInfo] = []
    try:
        for block in cc_visit(source):
            if isinstance(block, RadonFunction):
                functions.append(FunctionInfo(
                    name=block.name,
                    lineno=block.lineno,
                    end_lineno=block.endline,
                    length=block.endline - block.lineno + 1,
                    complexity=block.complexity,
                ))
    except Exception:
        pass  # ast.parse above already succeeded; a cc_visit failure here
              # is unexpected, but we still return the metrics we do have.

    lengths = [f.length for f in functions]
    complexities = [f.complexity for f in functions]

    return CodeMetrics(
        path=path,
        loc=loc, sloc=sloc, comment_loc=comment_loc, blank_loc=blank_loc,
        num_functions=num_functions,
        num_classes=num_classes,
        avg_function_length=round(sum(lengths) / len(lengths), 1) if lengths else 0.0,
        max_function_length=max(lengths) if lengths else 0,
        max_nesting_depth=nesting.max_depth,
        num_imports=num_imports,
        num_dependencies=num_dependencies,
        num_exception_handlers=num_exception_handlers,
        todo_count=todo_count,
        cyclomatic_complexity=sum(complexities),
        max_function_complexity=max(complexities) if complexities else 0,
        functions=functions,
        parse_error=None,
    )
