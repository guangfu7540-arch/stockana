from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

import requests

_TOKEN_RE = re.compile(r"access_token=[^&\s]+", re.IGNORECASE)


@dataclass
class DingTalkTarget:
    app_key: str
    app_secret: str
    robot_code: str
    user_ids: list[str]
    conversation_id: str


def load_target() -> DingTalkTarget:
    app_key = os.environ.get("DINGTALK_APP_KEY", "").strip()
    app_secret = os.environ.get("DINGTALK_APP_SECRET", "").strip()
    robot_code = os.environ.get("DINGTALK_ROBOT_CODE", "").strip()
    user_ids = [part.strip() for part in os.environ.get("DINGTALK_USER_IDS", "").split(",") if part.strip()]
    conversation_id = os.environ.get("DINGTALK_OPEN_CONVERSATION_ID", "").strip()
    missing = [
        name
        for name, value in (
            ("DINGTALK_APP_KEY", app_key),
            ("DINGTALK_APP_SECRET", app_secret),
            ("DINGTALK_ROBOT_CODE", robot_code),
        )
        if not value
    ]
    if missing:
        raise RuntimeError("缺少钉钉配置：" + "、".join(missing))
    if not user_ids and not conversation_id:
        raise RuntimeError("需要 DINGTALK_USER_IDS（发给个人）或 DINGTALK_OPEN_CONVERSATION_ID（发到群）")
    return DingTalkTarget(app_key, app_secret, robot_code, user_ids, conversation_id)


def _public(data: dict) -> str:
    hidden = {"access_token", "appsecret", "app_secret"}
    visible = {key: value for key, value in data.items() if key.lower() not in hidden}
    return json.dumps(visible, ensure_ascii=False)[:600]


def _clean(exc: Exception) -> str:
    return _TOKEN_RE.sub("access_token=REDACTED", str(exc))[:400]


def _old_token(target: DingTalkTarget) -> str:
    response = requests.get(
        "https://oapi.dingtalk.com/gettoken",
        params={"appkey": target.app_key, "appsecret": target.app_secret},
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    if data.get("errcode") != 0 or not data.get("access_token"):
        raise RuntimeError("获取钉钉旧版 token 失败：" + _public(data))
    return data["access_token"]


def _new_token(target: DingTalkTarget) -> str:
    response = requests.post(
        "https://api.dingtalk.com/v1.0/oauth2/accessToken",
        json={"appKey": target.app_key, "appSecret": target.app_secret},
        timeout=20,
    )
    data = response.json()
    token = data.get("accessToken")
    if not token:
        raise RuntimeError("获取钉钉 token 失败：" + _public(data))
    return token


def _upload(token: str, path: str, filename: str) -> str:
    with open(path, "rb") as handle:
        response = requests.post(
            "https://oapi.dingtalk.com/media/upload",
            params={"access_token": token, "type": "file"},
            files={"media": (filename, handle, "application/pdf")},
            timeout=60,
        )
    try:
        data = response.json()
    except Exception as exc:
        raise RuntimeError("上传 PDF 失败：" + _clean(exc)) from exc
    if data.get("errcode") != 0 or not data.get("media_id"):
        raise RuntimeError("上传 PDF 失败：" + _public(data))
    return data["media_id"]


def _unauthorized(response: requests.Response) -> bool:
    if response.status_code in (401, 403):
        return True
    try:
        data = response.json()
    except Exception:
        return False
    code = str(data.get("code") or data.get("errcode") or "")
    return code in {"88", "40014", "40001", "InvalidAuthentication"}


def _send(token: str, url: str, body: dict) -> None:
    response = requests.post(
        url,
        headers={"x-acs-dingtalk-access-token": token},
        json=body,
        timeout=30,
    )
    if _unauthorized(response):
        raise PermissionError(response.text[:300])
    try:
        data = response.json()
    except Exception as exc:
        raise RuntimeError("发送 PDF 失败：" + _clean(exc)) from exc
    if not response.ok or data.get("code") or data.get("errcode") not in (None, 0):
        raise RuntimeError("发送 PDF 失败：" + _public(data))


def send_pdf(path: str, filename: str, target: DingTalkTarget | None = None) -> None:
    target = target or load_target()
    media_id = _upload(_old_token(target), path, filename)
    message = json.dumps(
        {"mediaId": media_id, "fileName": filename, "fileType": "pdf"},
        ensure_ascii=False,
    )
    tokens: list[str] = []
    try:
        tokens.append(_new_token(target))
    except Exception as exc:
        print(f"[digest] new dingtalk token failed: {_clean(exc)}")
    old = _old_token(target)
    if old not in tokens:
        tokens.append(old)
    deliveries: list[tuple[str, dict]] = []
    if target.user_ids:
        for start in range(0, len(target.user_ids), 20):
            deliveries.append(
                (
                    "https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend",
                    {
                        "robotCode": target.robot_code,
                        "userIds": target.user_ids[start : start + 20],
                        "msgKey": "sampleFile",
                        "msgParam": message,
                    },
                )
            )
    if target.conversation_id:
        deliveries.append(
            (
                "https://api.dingtalk.com/v1.0/robot/groupMessages/send",
                {
                    "robotCode": target.robot_code,
                    "openConversationId": target.conversation_id,
                    "msgKey": "sampleFile",
                    "msgParam": message,
                },
            )
        )
    last_error: Exception | None = None
    for url, body in deliveries:
        sent = False
        for token in tokens:
            try:
                _send(token, url, body)
                sent = True
                break
            except PermissionError as exc:
                last_error = exc
                continue
        if not sent:
            raise RuntimeError("发送 PDF 失败：" + _clean(last_error or RuntimeError("未知错误")))
