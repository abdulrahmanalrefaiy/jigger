import json
import os
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

MAX_TASK_CHARS = 8_000
MAX_MESSAGE_CHARS = 4_000


class KaiTaskError(Exception):
    pass


def parse_task(comment_body):
    body = comment_body.strip()
    if not body.startswith("/kai "):
        raise KaiTaskError("ابدأ التعليق بالأمر `/kai` متبوعًا بالمهمة.")

    task = body[len("/kai ") :].strip()
    if not task:
        raise KaiTaskError("اكتب وصف المهمة بعد `/kai`.")
    if len(task) > MAX_TASK_CHARS:
        raise KaiTaskError(f"تجاوزت المهمة الحد الأقصى ({MAX_TASK_CHARS} حرف).")
    return task


def validate_api_url(api_url):
    parsed = urlsplit(api_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise KaiTaskError("يجب أن يكون KAI_TASK_API_URL عنوان HTTPS صالحًا.")


def build_payload(repository, issue_number, issue_url, requester, task):
    return {
        "repository": repository,
        "issue_number": int(issue_number),
        "issue_url": issue_url,
        "requester": requester,
        "task": task,
    }


def format_response(payload, repository):
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise KaiTaskError("رفض خادم Kai المهمة أو أعاد ردًا غير صالح.")

    message = payload.get("message")
    pull_request_url = payload.get("pull_request_url")
    owner, repo = repository.split("/", 1)
    expected_url = re.compile(
        rf"^https://github\.com/{re.escape(owner)}/{re.escape(repo)}/pull/\d+$"
    )
    if not isinstance(message, str) or not message.strip():
        raise KaiTaskError("لم يتضمن رد Kai رسالة نتيجة.")
    if not isinstance(pull_request_url, str) or not expected_url.fullmatch(pull_request_url):
        raise KaiTaskError("لم يتضمن رد Kai رابط Draft PR صالحًا في المستودع.")

    safe_message = message.strip()[:MAX_MESSAGE_CHARS]
    return (
        "## نتيجة Kai\n\n"
        f"{safe_message}\n\n"
        f"Draft PR: {pull_request_url}\n"
    )


def verify_draft_pull_request(pull_request_url, repository, github_token):
    owner, repo = repository.split("/", 1)
    match = re.fullmatch(
        rf"https://github\.com/{re.escape(owner)}/{re.escape(repo)}/pull/(\d+)",
        pull_request_url,
    )
    if not match:
        raise KaiTaskError("رابط Pull Request لا يخص المستودع المطلوب.")
    if not github_token:
        raise KaiTaskError("تعذر التحقق من Draft PR: رمز GitHub غير متاح.")

    api_url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{match.group(1)}"
    request = urllib.request.Request(
        api_url,
        headers={
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            pull_request = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise KaiTaskError(f"تعذر التحقق من Pull Request (HTTP {error.code}).") from None
    except urllib.error.URLError:
        raise KaiTaskError("تعذر الاتصال بـ GitHub للتحقق من Pull Request.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise KaiTaskError("أعاد GitHub ردًا غير صالح عند التحقق من Pull Request.") from None

    if not isinstance(pull_request, dict):
        raise KaiTaskError("أعاد GitHub بيانات Pull Request غير صالحة.")
    base = pull_request.get("base")
    base_repo = base.get("repo") if isinstance(base, dict) else None
    base_repository = base_repo.get("full_name") if isinstance(base_repo, dict) else None
    if (
        base_repository != repository
        or pull_request.get("draft") is not True
        or pull_request.get("state") != "open"
    ):
        raise KaiTaskError("رد Kai لا يشير إلى Draft PR مفتوح في المستودع المطلوب.")


def submit_task(api_url, api_key, github_token, payload):
    validate_api_url(api_url)
    if not api_key:
        raise KaiTaskError("إعداد السر `KAI_TASK_API_KEY` مفقود.")

    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise KaiTaskError(f"أعاد خادم Kai حالة HTTP {error.code}.") from None
    except urllib.error.URLError:
        raise KaiTaskError("تعذر الاتصال بخادم Kai.") from None
    except TimeoutError:
        raise KaiTaskError("انتهت مهلة الاتصال بخادم Kai.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise KaiTaskError("أعاد خادم Kai ردًا ليس JSON صالحًا.") from None

    result = format_response(response_payload, payload["repository"])
    verify_draft_pull_request(
        response_payload["pull_request_url"],
        payload["repository"],
        github_token,
    )
    return result


def write_result(message):
    with open("kai-task-result.md", "w", encoding="utf-8") as result_file:
        result_file.write(message)


def main():
    try:
        task = parse_task(os.getenv("COMMENT_BODY", ""))
        api_url = os.getenv("KAI_TASK_API_URL", "").strip()
        if not api_url:
            raise KaiTaskError("إعداد السر `KAI_TASK_API_URL` مفقود.")

        payload = build_payload(
            os.getenv("REPOSITORY", ""),
            os.getenv("ISSUE_NUMBER", ""),
            os.getenv("ISSUE_URL", ""),
            os.getenv("REQUESTER", ""),
            task,
        )
        result = submit_task(
            api_url,
            os.getenv("KAI_TASK_API_KEY", ""),
            os.getenv("GITHUB_TOKEN", ""),
            payload,
        )
        write_result(result)
    except (KaiTaskError, ValueError) as error:
        write_result(f"⚠️ لم تكتمل مهمة Kai: {error}\n")
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
