"""Static limits and the default control-journal collection."""

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
DEFAULT_RESULTS = 5
MAX_RESULTS = 20
MAX_QUERY_CHARS = 500
MAX_ABSTRACT_CHARS = 1200
MAX_ABSTRACT_WORDS = 4000
MAX_RESPONSE_BYTES = 1_000_000
MAX_CONFIG_BYTES = 64 * 1024
REQUEST_TIMEOUT_SECONDS = 15

DEFAULT_PUBLICATION_TYPE = "journal"
DEFAULT_LANGUAGE = "en"
VALID_SORTS = ("relevance", "citations", "date")
VALID_PUBLICATION_TYPES = (
    "journal",
    "conference",
    "repository",
    "book-series",
    "platform",
)

# Control theory core journals, shared with Folium's paper_search tool.
CONTROL_JOURNALS = {
    "automatica": "S51360982",
    "ieee_tac": "S184954342",
    "systems_control_letters": "S56603566",
    "ieee_tsmc": "S76152103",
    "ieee_cybernetics": "S4210191041",
    "ieee_tase": "S34881539",
    "ieee_tnnls": "S4210175523",
    "ieee_fuzzy": "S134177497",
    "ieee_tie": "S58031724",
    "ieee_tcst": "S133363738",
    "ieee_aes": "S193624734",
    "ieee_tvt": "S10936095",
    "ieee_tcns": "S2502544478",
    "ieee_tii": "S184777250",
    "ieee_tits": "S144771191",
    "ieee_cas2": "S93916849",
    "ieee_tnse": "S2484352698",
    "ieee_cas1": "S116977442",
    "ieee_tiv": "S4210199657",
    "ieee_tsmca": "S4210201610",
    "nonlinear_dynamics": "S138681734",
    "franklin_institute": "S183498172",
    "neurocomputing": "S45693802",
    "isa_transactions": "S155844508",
    "ieee_csm": "S4210208367",
    "siam_sicon": "S897311980",
    "annual_reviews_control": "S54761077",
}
