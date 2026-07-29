from rich.logging import RichHandler
from rich.traceback import install
import logging

# One line: tracebacks now show local variables, syntax highlighting,
# and the exact line that failed - without changing any other code
install(show_locals=True)

logging.basicConfig(
    level=logging.DEBUG,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True, markup=True)]
)

log = logging.getLogger("myapp")
log.info("Processing [bold]%d[/bold] records", 1500)
log.warning("Cache miss rate above threshold: [red]%.1f%%[/red]", 23.4)
