#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用 Gitee REST API 逐文件上传目录（Gitee 不支持 GitHub 的 git/trees 批量接口）。
前提：仓库已创建（li-zipeng123/geoscan-gaussian-slam）。
用法：
  python push_gitee_api.py --token <token> --repo li-zipeng123/geoscan-gaussian-slam \
      --src <本地仓库根> --prefix geoscan-gaussian-slam
"""
import argparse
import base64
import json
import time
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path


def api(method, url, payload=None, retries=3):
    data = json.dumps(payload).encode() if payload is not None else None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json;charset=UTF-8")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode()
                return json.loads(body) if body.strip() else {}
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} {url}: {body[:300]}")
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--branch", default="master")
    ap.add_argument("--only", nargs="*", default=None,
                    help="只上传这些相对路径（用于补传失败文件）")
    args = ap.parse_args()

    root = Path(args.src)
    base = root / args.prefix
    skip_parts = {"frames", "_smoke", "_smoke2", "__pycache__", ".git"}
    files = sorted(
        p for p in base.rglob("*")
        if p.is_file()
        and not any(part in skip_parts or part.startswith("_smoke") for part in p.parts)
        and not p.name.endswith(".pyc")
    )
    if args.only:
        want = set(args.only)
        files = [p for p in files if p.relative_to(base).as_posix() in want]
    print(f"[i] {len(files)} files under {base}")

    api_base = f"https://gitee.com/api/v5/repos/{args.repo}/contents"
    ok, fail = 0, []
    for i, p in enumerate(files, 1):
        rel = (args.prefix + "/" + p.relative_to(base).as_posix())
        rel_quoted = urllib.parse.quote(rel, safe="/")
        url = f"{api_base}/{rel_quoted}?access_token={args.token}"
        payload = {
            "access_token": args.token,
            "content": base64.b64encode(p.read_bytes()).decode(),
            "encoding": "base64",
            "message": f"upload {rel}",
            "branch": args.branch,
        }
        try:
            # 先查是否已存在；存在则用 PUT + sha 更新，否则 POST 新建
            try:
                existing = api("GET", url)
                sha = existing.get("sha")
            except Exception:
                sha = None
            if sha:
                payload["sha"] = sha
                # 更新用 PUT，path 要在 body 里
                payload["path"] = rel
                api("PUT", f"{api_base}/{rel_quoted}?access_token={args.token}", payload)
            else:
                api("POST", url, payload)
            ok += 1
            if i % 5 == 0 or i == len(files):
                print(f"  synced {i}/{len(files)}")
        except Exception as e:
            fail.append((rel, str(e)[:150]))
            print(f"  FAIL {rel}: {str(e)[:120]}")

    print(f"\n[DONE] ok={ok} fail={len(fail)}")
    for rel, err in fail:
        print(f"  - {rel}: {err}")


if __name__ == "__main__":
    main()
