from pathlib import Path


# File extensions that are useful for repository code intelligence.
ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".cpp",
    ".cc",
    ".cxx",
    ".c",
    ".h",
    ".hpp",
    ".cs",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".swift",
    ".kt",
    ".kts",
    ".scala",
    ".sql",
    ".sh",
    ".bash",
    ".yaml",
    ".yml",
    ".json",
    ".toml",
    ".xml",
    ".html",
    ".css",
    ".scss",
    ".md",
}


# Directories that usually contain generated,
# dependency, build, cache, or binary content.
IGNORED_DIRECTORIES = {
    ".git",
    ".github",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    "target",
    "coverage",
    ".next",
    ".nuxt",
    "vendor",
}


# Files that should not be indexed even if
# their extension is otherwise allowed.
IGNORED_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.development",
}


# Maximum file size that we will send for indexing.
# 500 KB keeps repository indexing manageable.
MAX_FILE_SIZE = 500 * 1024


def should_index_file(
    path: str,
    size: int | None = None,
) -> bool:
    """
    Decide whether a repository file should be indexed.

    Args:
        path: Repository-relative file path.
        size: File size in bytes, if available.

    Returns:
        True if the file should be indexed.
        False otherwise.
    """

    if not path:
        return False

    file_path = Path(path)

    # Reject files without a useful extension.
    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False

    # Reject known sensitive/configuration files.
    if file_path.name in IGNORED_FILENAMES:
        return False

    # Reject files inside ignored directories.
    path_parts = set(file_path.parts)

    if path_parts.intersection(IGNORED_DIRECTORIES):
        return False

    # Reject oversized files.
    if size is not None and size > MAX_FILE_SIZE:
        return False

    return True