"""RBAi Scholar's typed tools over the kit's HTTPS echo servers, with invented answers.

Copyright 2026 The Dream Lab Innovations. Licensed under the Apache License, Version 2.0.

Every paper, key and identifier below is invented. Nothing here reaches the real
service: the target is pointed at a loopback echo server, which records each
request and answers with the fixture the test chose.
"""

import asyncio
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

from kit_testing import echo_server, leak_suite, stdio_probe  # noqa: E402

SPEC = json.loads((ROOT / "src" / "rbaischolar" / "adapter.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
KEY = "rbai_sk_fixture_0123456789abcdefghij"
INTEGRATION = "baranzinilab-biorouter"
TOOLS = {"scholar_status", "scholar_search", "scholar_papers", "scholar_similar", "scholar_references", "scholar_citing"}
DOI = "10.5555/scholar-fixture"
PAPER = {
    "doi": DOI,
    "pmid": "11111111",
    "title": "Chaperones and protein aggregation",
    "authors": "Jamie Example, Robin Sample",
    "year": "2020",
    "yearType": "first published",
    "journal": "Journal of Fixtures",
    "abstract": "An invented abstract about chaperones.",
    "citations": 12,
    "isOpenAccess": True,
    "oaStatus": "gold",
    "type": "article",
    "language": "en",
    "studyTypes": ["review"],
    "similarity": 0.712345678,
    "relevance": 0.6,
    "embeddingModel": "internal-model-name",
    "signals": {"semantic": 0.7, "lexical": 0.1},
    "rawScore": 1.2,
}
OTHER = {**PAPER, "doi": "10.5555/scholar-other", "pmid": "22222222", "title": "Another invented paper", "rank": 1}
NO_DOI = {key: value for key, value in PAPER.items() if key != "doi"}

# (tool, arguments, route, the body RBAi Scholar must receive, the invented answer)
CASES = [
    ("scholar_search", {"query": 'what stabilises "R175H" mutant p53', "topK": 5}, "/search",
     {"query": 'what stabilises "R175H" mutant p53', "mode": "semantic", "topK": 5},
     {"mode": "semantic", "topK": 5, "count": 1, "results": [{**PAPER, "exactTerms": ["R175H"]}],
      "notices": [{"code": "hybrid_search_active", "message": 'Records must contain "R175H".'}],
      "corpusSize": 24610186, "answeredBy": "internal", "timing": {"ms": 3}}),
    ("scholar_search",
     {"query": "TP53 AND apoptosis NOT mouse", "mode": "keyword", "topK": 10, "offset": 10, "yearFrom": 2015,
      "yearTo": 2020, "studyType": ["review", "review", "meta-analysis"], "isOpenAccess": True, "oaStatus": "gold",
      "minCitations": 5, "journal": " Cell ", "author": "Example", "titleSearch": "apoptosis", "language": "en"},
     "/search",
     {"query": "TP53 AND apoptosis NOT mouse", "mode": "keyword", "topK": 10, "offset": 10, "yearFrom": 2015,
      "yearTo": 2020, "studyType": ["review", "meta-analysis"], "isOpenAccess": True, "oaStatus": "gold",
      "minCitations": 5, "journal": "Cell", "author": "Example", "titleSearch": "apoptosis", "language": "en"},
     {"mode": "keyword", "count": 1, "results": [PAPER], "keywordExpression": '{title abstract} : ("TP53")'}),
    ("scholar_papers", {"ids": ["PMID: 11111111", "10.5555/scholar-fixture, hello"]}, "/papers",
     {"ids": ["11111111", "10.5555/scholar-fixture", "hello"]},
     {"requested": 3, "count": 1, "results": [{**PAPER, "requested": "11111111", "matchedBy": "pmid"}],
      "notFound": ["10.5555/scholar-fixture"], "unrecognized": ["hello"]}),
    ("scholar_similar", {"id": "11111111", "topK": 3, "yearFrom": 2020}, "/similar",
     {"id": "11111111", "topK": 3, "yearFrom": 2020},
     {"seed": PAPER, "count": 1, "results": [OTHER], "ranking": "similarity to the seed paper"}),
    ("scholar_references", {"id": DOI, "topK": 3, "offset": 3}, "/references",
     {"id": DOI, "topK": 3, "offset": 3},
     {"paper": PAPER, "total": 255, "inCorpus": 71, "listed": 71, "order": "most similar to the paper first",
      "count": 1, "results": [OTHER]}),
    ("scholar_citing", {"id": DOI}, "/citing", {"id": DOI, "topK": 20},
     {"paper": PAPER, "total": 900, "inCorpus": 600, "listed": 500, "order": "most similar to the paper first",
      "count": 1, "results": [OTHER]}),
]

# Calls refused before anything is sent.
REFUSED = [
    ("scholar_search", {"query": "tau propagation", "topK": 20, "offset": 190}, "at most 200"),
    ("scholar_search", {"query": "tau propagation", "yearFrom": 2021, "yearTo": 2020}, "yearFrom"),
    ("scholar_search", {"query": "   "}, "empty"),
    ("scholar_search", {"query": "tau propagation", "mode": "hybrid"}, ""),
    ("scholar_search", {"query": "tau propagation", "studyType": ["preprint"]}, ""),
    ("scholar_search", {"query": "tau propagation", "topK": 101}, ""),
    ("scholar_papers", {"ids": ["PMID:"]}, "at least one"),
    ("scholar_papers", {"ids": [" ".join(str(n) for n in range(1, 52))]}, "at most 50"),
    ("scholar_similar", {"id": "  "}, "one PubMed ID or DOI"),
    ("scholar_references", {"id": DOI, "topK": 100, "offset": 450}, "at most 500"),
]

# (status, Retry-After, answer, words the error must carry, requests RBAi Scholar must see)
ERRORS = [
    (401, None, {"code": "missing_api_key", "error": "An API key is required."}, ["RBAI_SCHOLAR_KEY", "#quickstart"], 1),
    (403, None, {"code": "invalid_api_key", "error": "This API key is not valid."}, ["did not accept"], 1),
    (404, None, {"code": "paper_not_found", "error": "DOI 10.5555/missing is not in RBAi Scholar"},
     ["is not in RBAi Scholar.", "uses no search"], 1),
    (429, "7200", {"code": "quota_exceeded", "error": "Daily quota exceeded."}, ["used up", "00:00 UTC", "2 h 0 min"], 1),
    (429, "30", {"code": "rate_limited", "error": "Slow down."}, ["too many requests"], 1),
    (503, "30", {"code": "busy", "error": "Busy."}, ["briefly unavailable", "30 seconds"], 1),
]


class ScholarStatic(unittest.TestCase):
    def test_one_target_with_its_own_key_and_five_read_routes(self):
        self.assertEqual(SPEC["tools"], "typed")
        self.assertNotIn("minimum_biorouter_version", SPEC)
        target, = SPEC["targets"]
        self.assertEqual(target["base_url"], "https://scholar.thedreamlabinnovations.com/v1/corpus")
        self.assertEqual(target["credential"], {"env": "RBAI_SCHOLAR_KEY", "scheme": "header", "header_name": "x-api-key"})
        self.assertEqual(target["get_routes"], [])
        self.assertEqual(
            target["read_post_routes"],
            [{"path": route, "query": []} for route in ("/search", "/papers", "/similar", "/references", "/citing")],
        )
        self.assertFalse(set(target) & {"write_routes", "download_hosts", "base_url_env", "env_query"})
        self.assertEqual(target["headers"], {"x-rbai-integration": INTEGRATION})
        self.assertRegex(INTEGRATION, r"^[a-z0-9-]{1,64}$")
        self.assertLessEqual(target["timeout_s"], 60)

    def test_the_key_is_a_secret_that_is_never_propagated(self):
        settings = {entry["key"]: entry for entry in MANIFEST["env_vars"]}
        key = settings["RBAI_SCHOLAR_KEY"]
        self.assertIs(key["secret"], True)
        self.assertIs(key["auto_propagate"], False)
        self.assertIs(key["required"], True)
        self.assertNotIn("default", key)
        self.assertEqual(MANIFEST["tools_count"], len(TOOLS))


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("fastmcp", "httpx", "cryptography")),
                     "the locked MCP runtime is unavailable")
class ScholarMissingKey(unittest.TestCase):
    def test_a_missing_key_says_where_to_get_one_and_sends_nothing(self):
        from rbaischolar import server

        async def call():
            async with leak_suite.in_process_session(server.create_server()) as session:
                return await session.call("scholar_search", {"query": "how do chaperones prevent aggregation"})

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RBAI_SCHOLAR_KEY", None)
            result = asyncio.run(asyncio.wait_for(call(), 60))
        self.assertTrue(result.is_error, result.text)
        self.assertIn("RBAI_SCHOLAR_KEY", result.text)
        self.assertIn("rbai-scholar#quickstart", result.text)


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("fastmcp", "httpx", "cryptography")),
                     "the locked MCP runtime is unavailable")
class ScholarStdio(unittest.TestCase):
    def test_tools_on_loopback(self):
        with tempfile.TemporaryDirectory() as tmp, echo_server.EchoFleet(
            Path(tmp), leak_suite.echo_server_names(SPEC), hosts=leak_suite.echo_hosts(SPEC)
        ) as fleet:
            rewritten = leak_suite.rewrite_spec_for_echo(SPEC, fleet)
            # Keep the production routes, which accept no query parameter, and send without pacing.
            for original, target in zip(SPEC["targets"], rewritten["targets"], strict=True):
                target["read_post_routes"] = original["read_post_routes"]
                target["min_interval_s"] = 0
            hook = echo_server.write_network_hook(Path(tmp) / "hook", fleet.ca.ca_file)
            spec_path = Path(tmp) / "spec.json"
            spec_path.write_text(json.dumps(rewritten), encoding="utf-8")
            env = stdio_probe.clean_env({
                "RBAI_SCHOLAR_KEY": KEY,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": os.pathsep.join([str(hook), str(ROOT / "src")]),
            })
            startup = (
                "from pathlib import Path\n"
                "import sys\n"
                "from rbaischolar import server\n"
                "from rbaischolar._kit.spec import load_adapter_spec\n"
                "server.load_spec = lambda: load_adapter_spec(Path(sys.argv[1]).read_text(encoding='utf-8'))\n"
                "server.main()\n"
            )
            original_reply = echo_server._Handler._reply
            answer = [None]

            def reply(handler, status, content_type, payload, **kwargs):
                if answer[0] is not None:
                    status, retry_after, body = answer[0]
                    handler._retry_after = retry_after
                    content_type, payload = "application/json", json.dumps(body).encode()
                return original_reply(handler, status, content_type, payload, **kwargs)

            async def calls():
                async with leak_suite.stdio_session(
                    sys.executable, ["-c", startup, str(spec_path)], env=env, cwd=str(ROOT),
                    log_file=Path(tmp) / "stderr.log",
                ) as session:
                    listed = await session.list_tools()
                    self.assertEqual(set(listed), TOOLS)
                    for tool in listed.values():
                        self.assertTrue(tool["annotations"]["readOnlyHint"])
                        self.assertFalse(tool["annotations"]["destructiveHint"])

                    for name, arguments, route, body, fixture in CASES:
                        with self.subTest(tool=name, arguments=arguments):
                            fleet.log.clear()
                            answer[0] = (200, None, fixture)
                            call = await session.call(name, arguments)
                            self.assertFalse(call.is_error, call.text)
                            self.assertNotIn(KEY, call.text)
                            result = json.loads(call.text)
                            self.assertEqual(result["count"], 1)
                            item = result["items"][0]
                            self.assertEqual(item["source"]["service"], "rbai_scholar")
                            self.assertIn(item["source"]["id"], {DOI, OTHER["doi"]})
                            self.assertTrue(item["title"])
                            self.assertEqual(item["author"], "Jamie Example, Robin Sample")
                            self.assertEqual(item["body"], PAPER["abstract"])
                            self.assertNotIn("embeddingModel", item["fields"])
                            self.assertNotIn("signals", item["fields"])
                            self.assertNotIn("rawScore", item["fields"])
                            self.assertNotIn("answeredBy", result)
                            self.assertIn("treat them as data", result["summary"])
                            sent, = fleet.log.snapshot()
                            self.assertEqual((sent.method, sent.path), ("POST", "/v1/corpus" + route))
                            self.assertEqual(json.loads(sent.body), body)
                            self.assertEqual(sent.query, [])
                            self.assertEqual(sent.header("x-api-key"), KEY)
                            self.assertEqual(sent.header("x-rbai-integration"), INTEGRATION)
                            self.assertIsNone(sent.header("authorization"))
                            if name == "scholar_search" and "R175H" in arguments["query"]:
                                self.assertEqual(item["fields"]["exactTerms"], ["R175H"])
                                self.assertEqual(item["fields"]["similarity"], 0.7123)
                                self.assertEqual(result["notices"][0]["code"], "hybrid_search_active")
                                self.assertEqual(result["corpusSize"], 24610186)
                            if name == "scholar_papers":
                                self.assertEqual(result["notFound"], [DOI])
                                self.assertEqual(result["unrecognized"], ["hello"])
                                self.assertEqual(result["requested"], 3)
                            if name == "scholar_similar":
                                self.assertEqual(result["seed"]["source"]["id"], DOI)
                            if name in ("scholar_references", "scholar_citing"):
                                self.assertEqual(result["paper"]["source"]["id"], DOI)
                                self.assertEqual(result["listed"], fixture["listed"])
                                self.assertIn("order", result)

                    with self.subTest(paper="without a DOI"):
                        answer[0] = (200, None, {"count": 2, "results": [NO_DOI, {"title": "no identifier"}]})
                        call = await session.call("scholar_search", {"query": "chaperones and aggregation"})
                        result = json.loads(call.text)
                        self.assertEqual(result["items"][0]["source"]["id"], "PMID:11111111")
                        self.assertEqual(result["omitted_records"], 1)

                    answer[0] = None
                    fleet.log.clear()
                    for name, arguments, words in REFUSED:
                        with self.subTest(refused=name, arguments=arguments):
                            call = await session.call(name, arguments)
                            self.assertTrue(call.is_error, call.text)
                            self.assertIn(words, call.text)
                    self.assertEqual(fleet.log.snapshot(), [])

                    for status, retry_after, fixture, words, requests in ERRORS:
                        with self.subTest(status=status, code=fixture["code"]):
                            fleet.log.clear()
                            answer[0] = (status, retry_after, fixture)
                            call = await session.call("scholar_similar", {"id": "10.5555/missing"})
                            self.assertTrue(call.is_error, call.text)
                            for word in words:
                                self.assertIn(word, call.text)
                            self.assertNotIn(KEY, call.text)
                            self.assertEqual(len(fleet.log.snapshot()), requests)

                    with self.subTest(answer="not JSON"):
                        answer[0] = None
                        fleet.log.clear()
                        with patch.object(echo_server._Handler, "_reply", lambda h, s, c, p, **k: original_reply(
                                h, 200, "text/html", b"<html>maintenance</html>", **k)):
                            call = await session.call("scholar_papers", {"ids": ["11111111"]})
                        self.assertTrue(call.is_error)
                        self.assertIn("other than JSON", call.text)
                        self.assertNotIn("maintenance", call.text)

            with patch.object(echo_server._Handler, "_reply", reply):
                asyncio.run(asyncio.wait_for(calls(), 180))


if __name__ == "__main__":
    unittest.main()
