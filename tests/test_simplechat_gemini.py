"""Tests via SimpleChat's real Lambda entry point; no credentials/network."""
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest

pytest.importorskip("boto3")

HANDLER = Path(__file__).resolve().parents[1] / "simplechat/lambda/index.py"
CONTEXT = SimpleNamespace(invoked_function_arn="arn:aws:lambda:us-east-1:example:function:test")
SENTINEL = "mock.secret+not/a-real-key="


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_SECRET_ARN", "test-secret-reference")
    spec = importlib.util.spec_from_file_location("simplechat_lambda", HANDLER)
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    sm = Mock()
    sm.get_secret_value.return_value = {"SecretString": SENTINEL}
    client = Mock(return_value=sm)
    monkeypatch.setattr(app.boto3, "client", client)
    opener = Mock()
    monkeypatch.setattr(app, "build_opener", lambda *_: opener)
    return app, opener, client, sm


def request(app, text="桃太郎の話を3行で教えて", history=()):
    return app.lambda_handler({"body": json.dumps({
        "message": text, "conversationHistory": list(history),
    })}, CONTEXT)


def result(data):
    return io.BytesIO(json.dumps(data).encode())


def test_gemini_contract_and_secret_cache(service, capsys):
    app, opener, client, sm = service
    upstream = {"candidates": [{"content": {"parts": [
        {"text": "private thought", "thought": True}, {"text": "回答"}, {"text": "です"},
    ]}}], "usageMetadata": {"promptTokenCount": 12, "totalTokenCount": 15,
                          "debug": SENTINEL}}
    opener.open.side_effect = lambda *args, **kwargs: result(upstream)
    history = [{"role": "user", "content": "前の質問"},
               {"role": "assistant", "content": "前の回答"}]
    response = request(app, history=history)
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["response"] == "回答です"
    assert body["conversationHistory"][:2] == history
    assert body["conversationHistory"][-1]["role"] == "assistant"
    req = opener.open.call_args.args[0]
    payload = json.loads(req.data)
    assert req.get_method() == "POST"
    assert req.full_url == (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-3.5-flash-lite:generateContent"
    )
    assert req.get_header("X-goog-api-key") == SENTINEL
    assert [m["role"] for m in payload["contents"]] == ["user", "model", "user"]
    assert payload["contents"][1]["parts"] == [{"text": "前の回答"}]
    assert payload["generationConfig"]["maxOutputTokens"] == 512
    assert request(app)["statusCode"] == 200
    sm.get_secret_value.assert_called_once_with(SecretId="test-secret-reference")
    assert [call.args[0] for call in client.call_args_list] == ["secretsmanager"]
    logs = capsys.readouterr().out
    assert "promptTokenCount" in logs
    assert SENTINEL not in logs and "前の質問" not in logs and "回答です" not in logs


@pytest.mark.parametrize("status", [400, 403, 404, 429])
def test_provider_http_errors_are_sanitized(service, capsys, status):
    app, opener, _, _ = service
    opener.open.side_effect = HTTPError(
        "https://example.invalid", status, SENTINEL, {}, result({"secret": SENTINEL})
    )
    response = request(app)
    assert response["statusCode"] == 502
    assert SENTINEL not in response["body"]
    logs = capsys.readouterr().out
    assert f"Gemini HTTP {status}" in logs
    assert SENTINEL not in logs


@pytest.mark.parametrize("upstream", [{"candidates": []},
                                     {"candidates": [{"content": {"parts": [{"thought": True, "text": "x"}]}}]}])
def test_no_visible_candidate(service, upstream):
    app, opener, _, _ = service
    opener.open.return_value = result(upstream)
    assert request(app)["statusCode"] == 502


def test_network_failure_and_invalid_input(service, capsys):
    app, opener, client, _ = service
    assert request(app, "")["statusCode"] == 400
    client.assert_not_called()
    opener.open.side_effect = URLError(SENTINEL)
    response = request(app)
    assert response["statusCode"] == 502
    assert SENTINEL not in capsys.readouterr().out + response["body"]


def test_missing_secret_does_not_fall_back_to_bedrock(service):
    app, opener, client, _ = service
    app.GEMINI_SECRET_ARN = ""
    assert request(app)["statusCode"] == 502
    opener.open.assert_not_called()
    client.assert_not_called()


def test_gemini_redirects_are_rejected(service):
    app, _, _, _ = service
    assert app.NoGeminiRedirect().redirect_request(
        None, None, 302, "redirect", {}, "https://example.invalid"
    ) is None


def test_default_bedrock_path_unchanged(service):
    app, opener, client, _ = service
    app.GEMINI_SECRET_ARN = ""
    app.MODEL_ID = "us.amazon.nova-lite-v1:0"
    client.return_value.invoke_model.return_value = {"body": result({
        "output": {"message": {"content": [{"text": "Novaの回答"}]}}
    })}
    response = request(app)
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["response"] == "Novaの回答"
    assert client.call_args.args[0] == "bedrock-runtime"
    assert json.loads(client.return_value.invoke_model.call_args.kwargs["body"])["inferenceConfig"]["maxTokens"] == 512
    opener.open.assert_not_called()


@pytest.mark.parametrize("secret", ["", '{"api_key":"mock"}', "contains whitespace", "非ASCII"])
def test_secret_must_be_a_plain_key(service, capsys, secret):
    app, opener, _, sm = service
    sm.get_secret_value.return_value = {"SecretString": secret}
    response = request(app)
    assert response["statusCode"] == 502
    opener.open.assert_not_called()
    logs = capsys.readouterr().out
    assert "Expected a plain API key" in logs
    if secret:
        assert secret not in logs + response["body"]


def test_secret_permission_error_is_sanitized(service, capsys):
    app, opener, _, sm = service
    sm.get_secret_value.side_effect = app.ClientError({
        "Error": {"Code": "AccessDeniedException", "Message": SENTINEL},
    }, "GetSecretValue")
    response = request(app)
    assert response["statusCode"] == 502
    opener.open.assert_not_called()
    logs = capsys.readouterr().out
    assert "Secrets Manager lookup failed" in logs
    assert SENTINEL not in logs + response["body"]
