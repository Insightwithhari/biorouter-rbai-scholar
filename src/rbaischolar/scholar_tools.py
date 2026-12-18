"""RBAi Scholar's typed tools: five read-only calls to its REST API.

Copyright 2026 The Dream Lab Innovations. Licensed under the Apache License,
Version 2.0. Written for this extension on the Biorouter BRXT adapter kit.

Each tool is registered with the kit's tools.typed_tool as a read. It sends one
POST to a route that adapter.json declares as a read, through the SafeHttpClient
it is handed and inside tools.run_request, so a failure is redacted. Paper
titles, authors and abstracts are text other people wrote, so every paper comes
back through the kit's typed result helper (results.item and items_result).
"""

import re
from typing import Any, Literal, Optional

from pydantic import Field

from rbaischolar._kit import results, tools
from rbaischolar._kit.safe_http import NotConfigured, RequestRefused, UpstreamError

TARGET = "scholar"
SOURCE = "rbai_scholar"
KEY_ENV = "RBAI_SCHOLAR_KEY"
KEY_PAGE = "https://thedreamlabinnovations.com/rbai-scholar#quickstart"
SEARCH_PAGE_END = 200
LIST_PAGE_END = 500
MAX_IDS = 50
MAX_ID_CHARS = 300
NOTHING_SENT = "Nothing was sent, so no search was used."

StudyType = Literal[
    "randomized controlled trial",
    "clinical trial",
    "meta-analysis",
    "systematic review",
    "review",
    "practice guideline",
    "case report",
    "observational study",
]
OaStatus = Literal["diamond", "gold", "green", "hybrid", "bronze", "closed"]

# The fields of a paper that reach the model, beside its title, authors and abstract.
PAPER_FIELDS = (
    "rank",
    "doi",
    "pmid",
    "year",
    "yearType",
    "journal",
    "citations",
    "isOpenAccess",
    "oaStatus",
    "type",
    "language",
    "studyTypes",
    "similarity",
    "textRelevance",
    "relevance",
    "exactTerms",
    "requested",
    "matchedBy",
)
_ID_LABEL = re.compile(r"(?i)(?:pmid|doi):?")

SEARCH_DESCRIPTION = (
    "Search RBAi Scholar's biomedical journal abstracts. In semantic mode, the default, write the question as a "
    "full sentence. Papers are matched by meaning, so the words need not match the paper's words. In keyword mode, "
    "papers must contain the exact terms in their title or abstract. Bare terms are combined with AND, OR joins "
    "alternatives, NOT or -term excludes a term, and quoted words must appear together in that order. A semantic "
    "query with one term in quotation marks is a hybrid search. Only papers that contain that term come back, "
    "ranked by meaning. AND, OR and NOT work only in keyword mode, and neither mode reads parentheses. Semantic "
    "mode always returns its closest papers, even when nothing really matches, so use keyword mode to find out "
    "whether any paper contains a term. Each call that RBAi Scholar answers uses one search of the key's daily "
    "allowance (20 a day on a free key), and so does each further page."
)
PAPERS_DESCRIPTION = (
    "Look up papers in RBAi Scholar by PubMed ID or DOI, 1 to 50 in one call, which uses one search. It accepts "
    "21376230, PMID: 21376230, a PubMed link, or a DOI with or without https://doi.org/. The answer lists each "
    "paper found, in the order asked. notFound lists valid identifiers that are not in RBAi Scholar, and "
    "unrecognized lists entries that are neither a PubMed ID nor a DOI. A paper that is not in RBAi Scholar may "
    "still exist, because RBAi Scholar holds biomedical journal abstracts and not every publication. Check "
    "doi.org or PubMed before you call a reference invented."
)
SIMILAR_DESCRIPTION = (
    "Find the papers closest in meaning to one paper in RBAi Scholar. They are ranked by similarity to that "
    "paper's stored embedding, with small boosts for citations and recency, and the paper itself is left out. It "
    "takes one PubMed ID or DOI and the same filters as scholar_search, and offset plus topK may be at most 200. "
    "A paper that is not in RBAi Scholar, or whose abstract was too short to embed, is refused, and a refused "
    "call uses no search."
)
REFERENCES_DESCRIPTION = (
    "List the papers in RBAi Scholar that one paper cites, from OpenAlex citation links. The papers most similar "
    "to it come first, then papers without a stored embedding, most cited first. total counts the works it cites, "
    "inCorpus says how many of them are in RBAi Scholar, and listed says how many can be paged through. offset "
    "plus topK may be at most 500. When the list is not available, the call is refused and uses no search. With "
    "a PubMed ID, try the paper's DOI."
)
CITING_DESCRIPTION = (
    "List the papers in RBAi Scholar that cite one paper, from OpenAlex citation links. The papers most similar "
    "to it come first, then papers without a stored embedding, most cited first. total is the paper's citation "
    "count, inCorpus says how many citing papers are in RBAi Scholar, and listed says how many can be paged "
    "through, because RBAi Scholar keeps a paper's 500 most cited. offset plus topK may be at most 500. When the "
    "list is not available, the call is refused and uses no search. With a PubMed ID, try the paper's DOI."
)

QUERY_HELP = (
    "In semantic mode, a question written as a full sentence. In keyword mode, exact terms, with AND, OR, NOT, "
    "-term and quoted phrases. A semantic query with one term in quotation marks is a hybrid search."
)
MODE_HELP = "semantic, the default, matches by meaning. keyword matches exact terms in titles and abstracts."
TOP_K_HELP = "How many papers to return, from 1 to 100. Many papers in one call cost the same search as a few."
SEARCH_OFFSET_HELP = (
    "How many ranked papers to skip, for the next page. offset plus topK may be at most 200, and each page uses "
    "one search."
)
LIST_OFFSET_HELP = (
    "How many listed papers to skip, for the next page. offset plus topK may be at most 500, and each page uses "
    "one search."
)
YEAR_FROM_HELP = (
    "Earliest first-published year, inclusive. Years are the year OpenAlex records a paper as first published, "
    "often its online-first date."
)
YEAR_TO_HELP = "Latest first-published year, inclusive."
STUDY_TYPE_HELP = (
    "PubMed study types, and a paper of any listed type matches. A type includes its narrower ones, so clinical "
    "trial also finds randomized controlled trials and review also finds systematic reviews. Only papers with a "
    "PubMed ID have study types."
)
OPEN_ACCESS_HELP = "true keeps only open-access papers."
OA_STATUS_HELP = "Keep only papers with this open-access status, as OpenAlex records it."
MIN_CITATIONS_HELP = "Keep only papers cited at least this many times."
JOURNAL_HELP = "Words of the journal's name, matched as whole words in any case."
AUTHOR_HELP = "Words of an author's name, matched as whole words in any case."
TITLE_HELP = "Words that must appear in the title, matched as whole words in any case."
LANGUAGE_HELP = "A language code, such as en."
PAPER_ID_HELP = "One PubMed ID, such as 21376230, or one DOI, such as 10.1016/j.cell.2011.02.013."
IDS_HELP = "PubMed IDs or DOIs, 1 to 50. One call uses one search, however many identifiers it holds."


# -- request bodies ---------------------------------------------------------------------------


def text(value: Any) -> Optional[str]:
    """The value without surrounding space when it is text with something in it, else None."""

    return value.strip() if isinstance(value, str) and value.strip() else None


def required_text(value: str, name: str) -> str:
    cleaned = " ".join(value.split()) if isinstance(value, str) else ""
    if not cleaned:
        raise RequestRefused(f"{name} is empty. {NOTHING_SENT}")
    return cleaned


def paging(top_k: int, offset: int, page_end: int) -> dict[str, int]:
    """topK and offset, refused here when RBAi Scholar would refuse them."""

    if offset + top_k > page_end:
        raise RequestRefused(f"offset plus topK must be at most {page_end}. {NOTHING_SENT}")
    body = {"topK": top_k}
    if offset:
        body["offset"] = offset
    return body


def filters(
    year_from: Optional[int],
    year_to: Optional[int],
    study_type: Optional[list[str]],
    open_access: bool,
    oa_status: Optional[str],
    min_citations: Optional[int],
    journal: Optional[str],
    author: Optional[str],
    title_search: Optional[str],
    language: Optional[str],
) -> dict[str, Any]:
    """The filters scholar_search and scholar_similar share, in the API's own names."""

    if year_from is not None and year_to is not None and year_from > year_to:
        raise RequestRefused(f"yearFrom must not be after yearTo. {NOTHING_SENT}")
    body: dict[str, Any] = {}
    if year_from is not None:
        body["yearFrom"] = year_from
    if year_to is not None:
        body["yearTo"] = year_to
    types = list(dict.fromkeys(study_type or []))
    if types:
        body["studyType"] = types
    if open_access:
        body["isOpenAccess"] = True
    if oa_status:
        body["oaStatus"] = oa_status
    if min_citations is not None:
        body["minCitations"] = min_citations
    for field, value in (("journal", journal), ("author", author), ("titleSearch", title_search), ("language", language)):
        words = " ".join((value or "").split())
        if words:
            body[field] = words
    return body


def paper_ids(values: list[str]) -> list[str]:
    """Identifiers split at spaces and commas, with a bare "PMID:" or "doi:" label dropped.

    Not at semicolons, because old Wiley DOIs hold one (10.1002/(SICI)...3.0.CO;2-P).
    """

    ids = [
        part
        for value in values
        for part in re.split(r"[\s,]+", value if isinstance(value, str) else "")
        if part and not _ID_LABEL.fullmatch(part)
    ]
    if not ids:
        raise RequestRefused(f"Give at least one PubMed ID or DOI. {NOTHING_SENT}")
    if len(ids) > MAX_IDS:
        raise RequestRefused(
            f"{len(ids)} identifiers were given, and one call takes at most {MAX_IDS}. Split the list, because each "
            f"call uses one search. {NOTHING_SENT}"
        )
    if any(len(part) > MAX_ID_CHARS for part in ids):
        raise RequestRefused(f"An identifier is longer than {MAX_ID_CHARS} characters. {NOTHING_SENT}")
    return ids


def one_paper(value: str) -> str:
    paper = text(value)
    if paper is None:
        raise RequestRefused(f"Give one PubMed ID or DOI. {NOTHING_SENT}")
    return paper


# -- the call ---------------------------------------------------------------------------------


def label(value: Any, limit: int) -> str:
    """Text RBAi Scholar wrote, reduced to one line with no markup, or "" when it is not text."""

    return results.framed_label(value, limit) if isinstance(value, str) else ""


def wait_text(retry_after: Any) -> str:
    try:
        seconds = int(str(retry_after))
    except ValueError:
        return ""
    hours, minutes = divmod(max(seconds, 60) // 60, 60)
    return f", in about {hours} h {minutes} min" if hours else f", in about {minutes} min"


def refusal(status: Any, data: dict[str, Any], headers: dict[str, Any]) -> Exception:
    """The error for an answer other than HTTP 200, with what to do about it."""

    code = label(data.get("code"), 80)
    said = label(data.get("error") or data.get("message"), 600)
    if said and said[-1] not in ".!?":
        said += "."
    tag = f"HTTP {status} {code}" if code else f"HTTP {status}"
    if status == 401:
        return RequestRefused(
            f"{tag}: no API key reached RBAi Scholar. Set {KEY_ENV} in this extension's settings in Biorouter. "
            f"A free key gives 20 searches a day: {KEY_PAGE}"
        )
    if status == 403:
        return RequestRefused(
            f"{tag}: RBAi Scholar did not accept the key in {KEY_ENV}. A new key starts working within about two "
            "minutes, and after a key is regenerated only the new one works."
        )
    if status == 429 and code == "quota_exceeded":
        return RequestRefused(
            f"{tag}: today's searches for this key are used up. They come back at 00:00 UTC (05:30 IST)"
            f"{wait_text(headers.get('retry-after'))}. Do not send more requests before then."
        )
    if status == 429:
        return RequestRefused(
            f"{tag}: RBAi Scholar received too many requests in a short time. Wait a few seconds, then send the "
            "request again."
        )
    if status in (400, 404, 422):
        return RequestRefused(f"{tag}: {said or 'RBAi Scholar refused the request.'} A refused request uses no search.")
    if status in (502, 503):
        after = str(headers.get("retry-after") or "")
        wait = f"{after} seconds" if after.isdigit() else "a few seconds"
        return UpstreamError(f"{tag}: RBAi Scholar is briefly unavailable. Try once more after {wait}.")
    return UpstreamError(f"{tag}: RBAi Scholar gave an answer this extension does not read.")


def post(http: Any, route: str, body: dict[str, Any]) -> dict[str, Any]:
    """POST one body to a declared read route and return RBAi Scholar's JSON answer."""

    try:
        response = http.read(TARGET, route, json_body=body)
    except NotConfigured as error:
        raise NotConfigured(f"{error} A free key gives 20 searches a day: {KEY_PAGE}") from None
    data = response.get("body")
    if response.get("status_code") == 200:
        if response.get("truncated"):
            raise UpstreamError("RBAi Scholar's answer was larger than this extension reads. Ask for fewer papers.")
        if not isinstance(data, dict):
            raise UpstreamError("RBAi Scholar answered with something other than JSON, so nothing was read.")
        return data
    raise refusal(response.get("status_code"), data if isinstance(data, dict) else {}, response.get("headers") or {})


# -- answers ----------------------------------------------------------------------------------


def paper_item(record: Any) -> Optional[results.Item]:
    """One paper as a typed item, named by its DOI, or by its PubMed ID when it has no DOI."""

    if not isinstance(record, dict):
        return None
    doi, pmid = text(record.get("doi")), text(record.get("pmid"))
    identifier = doi or (f"PMID:{pmid}" if pmid else None)
    if identifier is None:
        return None
    fields: dict[str, Any] = {}
    for key in PAPER_FIELDS:
        value = record.get(key)
        if isinstance(value, float):
            fields[key] = round(value, 4)
        elif isinstance(value, (bool, int, str)):
            fields[key] = value
        elif isinstance(value, list) and all(isinstance(entry, str) for entry in value):
            fields[key] = value
    return results.item(
        service=SOURCE,
        item_id=identifier,
        author=text(record.get("authors")),
        title=text(record.get("title")),
        body=text(record.get("abstract")),
        fields=fields,
    )


def papers_result(rows: Any) -> dict[str, Any]:
    rows = rows if isinstance(rows, list) else []
    entries = [entry for entry in (paper_item(row) for row in rows) if entry is not None]
    payload = results.items_result(SOURCE, entries)
    if len(entries) < len(rows):
        payload["omitted_records"] = len(rows) - len(entries)
    return payload


def whole(value: Any) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def add_common(payload: dict[str, Any], data: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """The page asked for, and RBAi Scholar's notices on how it read the request."""

    if "topK" in body:
        payload["topK"] = body["topK"]
        payload["offset"] = body.get("offset", 0)
    notices = []
    for notice in data.get("notices") if isinstance(data.get("notices"), list) else []:
        message = label(notice.get("message"), 600) if isinstance(notice, dict) else label(notice, 600)
        if message:
            entry = {"message": message}
            code = label(notice.get("code"), 80) if isinstance(notice, dict) else ""
            if code:
                entry["code"] = code
            notices.append(entry)
    if notices:
        payload["notices"] = notices
    year_note = label(data.get("yearNote"), 600)
    if year_note:
        payload["yearNote"] = year_note
    return payload


def search_result(data: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    payload = papers_result(data.get("results"))
    payload["mode"] = body["mode"]
    expression = label(data.get("keywordExpression"), 2000)
    if expression:
        payload["keywordExpression"] = expression
    corpus = whole(data.get("corpusSize"))
    if corpus is not None:
        payload["corpusSize"] = corpus
    return add_common(payload, data, body)


def lookup_result(data: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    payload = papers_result(data.get("results"))
    payload["requested"] = len(body["ids"])
    for key in ("notFound", "unrecognized"):
        values = data.get(key) if isinstance(data.get(key), list) else []
        payload[key] = [shown for shown in (label(value, MAX_ID_CHARS) for value in values) if shown]
    return add_common(payload, data, body)


def similar_result(data: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    payload = papers_result(data.get("results"))
    seed = paper_item(data.get("seed"))
    if seed is not None:
        payload["seed"] = dict(seed)
    ranking = label(data.get("ranking"), 600)
    if ranking:
        payload["ranking"] = ranking
    return add_common(payload, data, body)


def citation_result(data: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    payload = papers_result(data.get("results"))
    paper = paper_item(data.get("paper"))
    if paper is not None:
        payload["paper"] = dict(paper)
    for key in ("total", "inCorpus", "listed"):
        count = whole(data.get(key))
        if count is not None:
            payload[key] = count
    order = label(data.get("order"), 600)
    if order:
        payload["order"] = order
    return add_common(payload, data, body)


# -- the tools --------------------------------------------------------------------------------


def register_scholar_tools(mcp: Any, spec: Any, http: Any) -> None:
    """Register RBAi Scholar's five read-only tools beside the kit's scholar_status."""

    def register(fn: Any, description: str) -> None:
        tools.typed_tool(mcp, spec, fn, name=fn.__name__, description=description, writes=False)

    def scholar_search(
        query: str = Field(min_length=1, max_length=2000, description=QUERY_HELP),
        mode: Literal["semantic", "keyword"] = Field(default="semantic", description=MODE_HELP),
        topK: int = Field(default=20, ge=1, le=100, description=TOP_K_HELP),
        offset: int = Field(default=0, ge=0, le=199, description=SEARCH_OFFSET_HELP),
        yearFrom: Optional[int] = Field(default=None, ge=1500, le=2100, description=YEAR_FROM_HELP),
        yearTo: Optional[int] = Field(default=None, ge=1500, le=2100, description=YEAR_TO_HELP),
        studyType: Optional[list[StudyType]] = Field(default=None, description=STUDY_TYPE_HELP),
        isOpenAccess: bool = Field(default=False, description=OPEN_ACCESS_HELP),
        oaStatus: Optional[OaStatus] = Field(default=None, description=OA_STATUS_HELP),
        minCitations: Optional[int] = Field(default=None, ge=0, description=MIN_CITATIONS_HELP),
        journal: Optional[str] = Field(default=None, max_length=300, description=JOURNAL_HELP),
        author: Optional[str] = Field(default=None, max_length=300, description=AUTHOR_HELP),
        titleSearch: Optional[str] = Field(default=None, max_length=300, description=TITLE_HELP),
        language: Optional[str] = Field(default=None, pattern=r"^[a-z]{2,3}$", description=LANGUAGE_HELP),
    ):
        def request() -> dict[str, Any]:
            body = {
                "query": required_text(query, "query"),
                "mode": mode,
                **paging(topK, offset, SEARCH_PAGE_END),
                **filters(yearFrom, yearTo, studyType, isOpenAccess, oaStatus, minCitations, journal, author,
                          titleSearch, language),
            }
            return search_result(post(http, "/search", body), body)

        return tools.run_request(http, request)

    def scholar_papers(ids: list[str] = Field(min_length=1, max_length=MAX_IDS, description=IDS_HELP)):
        def request() -> dict[str, Any]:
            body = {"ids": paper_ids(ids)}
            return lookup_result(post(http, "/papers", body), body)

        return tools.run_request(http, request)

    def scholar_similar(
        id: str = Field(min_length=1, max_length=MAX_ID_CHARS, description=PAPER_ID_HELP),
        topK: int = Field(default=20, ge=1, le=100, description=TOP_K_HELP),
        offset: int = Field(default=0, ge=0, le=199, description=SEARCH_OFFSET_HELP),
        yearFrom: Optional[int] = Field(default=None, ge=1500, le=2100, description=YEAR_FROM_HELP),
        yearTo: Optional[int] = Field(default=None, ge=1500, le=2100, description=YEAR_TO_HELP),
        studyType: Optional[list[StudyType]] = Field(default=None, description=STUDY_TYPE_HELP),
        isOpenAccess: bool = Field(default=False, description=OPEN_ACCESS_HELP),
        oaStatus: Optional[OaStatus] = Field(default=None, description=OA_STATUS_HELP),
        minCitations: Optional[int] = Field(default=None, ge=0, description=MIN_CITATIONS_HELP),
        journal: Optional[str] = Field(default=None, max_length=300, description=JOURNAL_HELP),
        author: Optional[str] = Field(default=None, max_length=300, description=AUTHOR_HELP),
        titleSearch: Optional[str] = Field(default=None, max_length=300, description=TITLE_HELP),
        language: Optional[str] = Field(default=None, pattern=r"^[a-z]{2,3}$", description=LANGUAGE_HELP),
    ):
        def request() -> dict[str, Any]:
            body = {
                "id": one_paper(id),
                **paging(topK, offset, SEARCH_PAGE_END),
                **filters(yearFrom, yearTo, studyType, isOpenAccess, oaStatus, minCitations, journal, author,
                          titleSearch, language),
            }
            return similar_result(post(http, "/similar", body), body)

        return tools.run_request(http, request)

    def scholar_references(
        id: str = Field(min_length=1, max_length=MAX_ID_CHARS, description=PAPER_ID_HELP),
        topK: int = Field(default=20, ge=1, le=100, description=TOP_K_HELP),
        offset: int = Field(default=0, ge=0, le=499, description=LIST_OFFSET_HELP),
    ):
        def request() -> dict[str, Any]:
            body = {"id": one_paper(id), **paging(topK, offset, LIST_PAGE_END)}
            return citation_result(post(http, "/references", body), body)

        return tools.run_request(http, request)

    def scholar_citing(
        id: str = Field(min_length=1, max_length=MAX_ID_CHARS, description=PAPER_ID_HELP),
        topK: int = Field(default=20, ge=1, le=100, description=TOP_K_HELP),
        offset: int = Field(default=0, ge=0, le=499, description=LIST_OFFSET_HELP),
    ):
        def request() -> dict[str, Any]:
            body = {"id": one_paper(id), **paging(topK, offset, LIST_PAGE_END)}
            return citation_result(post(http, "/citing", body), body)

        return tools.run_request(http, request)

    register(scholar_search, SEARCH_DESCRIPTION)
    register(scholar_papers, PAPERS_DESCRIPTION)
    register(scholar_similar, SIMILAR_DESCRIPTION)
    register(scholar_references, REFERENCES_DESCRIPTION)
    register(scholar_citing, CITING_DESCRIPTION)
