#!/usr/bin/env python3
"""Cloud- and local-portable DingTalk ActionCard / Markdown sender (pure Python stdlib).

Reads credentials from environment variables:
  - DINGTALK_APP_KEY
  - DINGTALK_APP_SECRET
  - DINGTALK_USER_ID
No secrets are stored in this repository.
"""
import argparse
import json
import os
import sys
import urllib.request


def post_json(url: str, payload: dict, headers: dict = None) -> dict:
    hdrs = {"Content-Type": "application/json", "User-Agent": "stockana-cloud-bot"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=hdrs,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_env_creds() -> tuple:
    ak = os.environ.get("DINGTALK_APP_KEY", "").strip()
    sec = os.environ.get("DINGTALK_APP_SECRET", "").strip()
    uid = os.environ.get("DINGTALK_USER_ID", "").strip()
    if not (ak and sec and uid):
        missing = [k for k, v in (("DINGTALK_APP_KEY", ak), ("DINGTALK_APP_SECRET", sec), ("DINGTALK_USER_ID", uid)) if not v]
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    return ak, sec, uid


def main() -> int:
    ap = argparse.ArgumentParser(description="Send DingTalk ActionCard or Markdown using env credentials.")
    ap.add_argument("--check-token", action="store_true", help="Only test OAuth token retrieval.")
    ap.add_argument("--title", help="Message title")
    ap.add_argument("--markdown-file", help="Path to Markdown brief file")
    ap.add_argument("--url", help="Target URL for ActionCard button")
    ap.add_argument("--btn-title", default="查看完整报告", help="Button text for ActionCard")
    args = ap.parse_args()

    ak, sec, uid = get_env_creds()
    tok_res = post_json(
        "https://api.dingtalk.com/v1.0/oauth2/accessToken",
        {"appKey": ak, "appSecret": sec},
    )
    token = tok_res.get("accessToken")
    if not token:
        raise RuntimeError(f"Failed to obtain accessToken: {tok_res}")
    if args.check_token:
        print("DINGTALK_TOKEN_OK")
        return 0

    if not args.title or not args.markdown_file:
        raise RuntimeError("--title and --markdown-file are required")
    with open(args.markdown_file, "r", encoding="utf-8") as f:
        text = f.read().strip()

    if args.url:
        msg_key = "sampleActionCard"
        msg_param = {
            "title": args.title,
            "text": text,
            "singleTitle": args.btn_title,
            "singleURL": args.url,
        }
    else:
        msg_key = "sampleMarkdown"
        msg_param = {"title": args.title, "text": text}

    res = post_json(
        "https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend",
        {
            "robotCode": ak,
            "userIds": [uid],
            "msgKey": msg_key,
            "msgParam": json.dumps(msg_param, ensure_ascii=False),
        },
        headers={"x-acs-dingtalk-access-token": token},
    )
    invalid = res.get("invalidStaffIdList") or []
    if invalid:
        raise RuntimeError(f"DingTalk send failed, invalidStaffIdList={invalid}")
    print(f"SENT msgKey={msg_key} processQueryKey={res.get('processQueryKey', '')}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"DINGTALK_ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
