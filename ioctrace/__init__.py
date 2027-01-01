"""IOCTrace - IOC enrichment with an audit trail.

Every value the tool reports is stored as a field that carries the source it
came from, the exact URL that was fetched, and the UTC timestamp of the fetch.
The verdict is a pure function of those fields, so it can be replayed offline
from a saved evidence bundle.
"""

__version__ = "1.1.451"
