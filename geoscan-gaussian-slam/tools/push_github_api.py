#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
当 git push 因代理失效时，用 gh CLI 的 GitHub REST API 作为兜底通道，
通过 Git Data API 一次性提交整个目录（tree -> commit -> ref）。

前提：gh auth login 已完成（本机 lemonbaby2 已登录）。
用法：
  python push_github_api.py --repo lemonbaby2/3dgs-gaussian-splatting-pipeline \
      --src <本地仓库根> --prefix geoscan-gaussian-slam --message "..."
"""
import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path


def gh_api(method, endpoint, payload=None):
    cmd = ["gh", "api", "--method", method, endpoint]
    if payload is not None:
        cmd += ["--input", "-"]
    p = subprocess.run(cmd, input=json.dumps(payload).encode() if payload else None,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if p.returncode != 0:
        raise RuntimeError(f"gh api {method} {endpoint} failed: {p.stderr.decode()[:500]}")
    return json.loads(p.stdout.decode()) if p.stdout.strip() else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--message", default="feat: GeoScan GS-SLAM Studio")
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
    print(f"[i] {len(files)} files under {base} (excluded frames/smoke/pycache)")

    # 1) 当前 main 的 HEAD commit / tree
    ref = gh_api("GET", f"repos/{args.repo}/git/ref/heads/main")
    base_sha = ref["object"]["sha"]
    commit = gh_api("GET", f"repos/{args.repo}/git/commits/{base_sha}")
    base_tree = commit["tree"]["sha"]

    # 2) 为每个文件创建 blob
    tree_entries = []
    for i, p in enumerate(files, 1):
        rel = (args.prefix + "/" + p.relative_to(base).as_posix())
        content = p.read_bytes()
        blob = gh_api("POST", f"repos/{args.repo}/git/blobs",
                      {"content": base64.b64encode(content).decode(), "encoding": "base64"})
        tree_entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        if i % 10 == 0 or i == len(files):
            print(f"  blobs {i}/{len(files)}")

    # 3) 创建 tree（基于当前 tree，追加我们的文件）
    new_tree = gh_api("POST", f"repos/{args.repo}/git/trees",
                      {"base_tree": base_tree, "tree": tree_entries})
    # 4) 创建 commit
    new_commit = gh_api("POST", f"repos/{args.repo}/git/commits",
                        {"message": args.message, "tree": new_tree["sha"], "parents": [base_sha]})
    # 5) 更新 main
    gh_api("PATCH", f"repos/{args.repo}/git/refs/heads/main", {"sha": new_commit["sha"], "force": False})
    print(f"[DONE] pushed commit {new_commit['sha'][:8]} with {len(files)} files")


if __name__ == "__main__":
    sys.exit(main())
