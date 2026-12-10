"""arabic-rtl-kit: check and fix Arabic right-to-left text issues."""
__version__ = "0.1.1"

from .core import check_text, fix_text  # noqa: F401
from .formats import check_csv, check_docx, check_html  # noqa: F401
