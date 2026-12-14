import unittest
from unittest.mock import patch

from scripts.kai_task import (
    KaiTaskError,
    build_payload,
    format_response,
    parse_task,
    validate_api_url,
    verify_draft_pull_request,
)


class KaiTaskTests(unittest.TestCase):
    def test_parse_task_preserves_multiline_description(self):
        self.assertEqual(
            parse_task("/kai Fix the issue\n\nKeep the current layout."),
            "Fix the issue\n\nKeep the current layout.",
        )

    def test_parse_task_rejects_empty_command(self):
        with self.assertRaises(KaiTaskError):
            parse_task("/kai ")

    def test_build_payload_uses_issue_context(self):
        self.assertEqual(
            build_payload(
                "abdulrahmanalrefaiy/jigger",
                "7",
                "https://github.com/abdulrahmanalrefaiy/jigger/issues/7",
                "maintainer",
                "Fix the issue",
            ),
            {
                "repository": "abdulrahmanalrefaiy/jigger",
                "issue_number": 7,
                "issue_url": "https://github.com/abdulrahmanalrefaiy/jigger/issues/7",
                "requester": "maintainer",
                "task": "Fix the issue",
            },
        )

    def test_response_requires_pull_request_in_same_repository(self):
        response = {
            "ok": True,
            "message": "تم التنفيذ.",
            "pull_request_url": "https://github.com/abdulrahmanalrefaiy/jigger/pull/42",
        }
        self.assertIn("pull/42", format_response(response, "abdulrahmanalrefaiy/jigger"))

        response["pull_request_url"] = "https://example.com/pull/42"
        with self.assertRaises(KaiTaskError):
            format_response(response, "abdulrahmanalrefaiy/jigger")

    def test_api_url_requires_https(self):
        with self.assertRaises(KaiTaskError):
            validate_api_url("http://kai.example.com/task")

    @patch("scripts.kai_task.urllib.request.urlopen")
    def test_pull_request_must_be_a_draft_in_target_repository(self, urlopen):
        class Response:
            body = b'{"draft":true,"state":"open","base":{"repo":{"full_name":"abdulrahmanalrefaiy/jigger"}}}'

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return self.body

        urlopen.return_value = Response()
        verify_draft_pull_request(
            "https://github.com/abdulrahmanalrefaiy/jigger/pull/42",
            "abdulrahmanalrefaiy/jigger",
            "test-token",
        )

        urlopen.return_value.body = b'{"draft":false,"state":"open","base":{"repo":{"full_name":"abdulrahmanalrefaiy/jigger"}}}'
        with self.assertRaises(KaiTaskError):
            verify_draft_pull_request(
                "https://github.com/abdulrahmanalrefaiy/jigger/pull/42",
                "abdulrahmanalrefaiy/jigger",
                "test-token",
            )


if __name__ == "__main__":
    unittest.main()
