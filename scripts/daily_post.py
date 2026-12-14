#!/usr/bin/env python3
"""毎日、「今日の一問」を X に投稿する(GitHub Actions から実行)。

必要な環境変数(Secrets):
  X_CLIENT_ID, X_CLIENT_SECRET, X_REFRESH_TOKEN  ... X の OAuth 2.0
  GH_TOKEN                                        ... この リポジトリの Secrets / Variables を書き換えられる PAT
  DRY_RUN=1                                       ... 文面を表示するだけ(X には、何も送らない)
"""
import os, base64, datetime, json, os, subprocess, sys, urllib.parse, urllib.request, urllib.error

EPOCH = datetime.date(2026, 11, 19)     # 第 1 日(ゲームの DailyEpoch と同じ)
BASE = "https://ryhe-code.github.io/stellar-reversi-web/daily/"
REPO = os.environ.get("GITHUB_REPOSITORY", "ryhe-code/stellar-reversi-web")


def jst_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()


def card_link(number):
    """その日のカード画像つきページがあれば、それ。なければ、共通の入口ページ。"""
    here = os.path.dirname(os.path.abspath(__file__))
    page = os.path.join(here, "..", "daily", "%d.html" % number)
    if os.path.exists(page):
        return BASE.rstrip("/") + "/%d.html" % number
    return BASE


def build_text(day):
    number = (day - EPOCH).days + 1
    if day.weekday() == 6:   # 日曜日
        lines = ["\u3010\u4eca\u65e5\u306e\u4e00\u554f\u3011 #%d  %d/%d" % (number, day.month, day.day),
                 "\U0001f534 \u65e5\u66dc\u306f\u8d64\u3044\u6708\u306eLUNATIC\uff01\u3061\u3087\u3063\u3068\u96e3\u3057\u3081\u3067\u3059"]
    else:
        lines = ["\u3010\u4eca\u65e5\u306e\u4e00\u554f\u3011 #%d  %d/%d" % (number, day.month, day.day),
                 "\u2728 \u65b0\u6708\u3092\u7f6e\u3044\u3066\u3001\u76e4\u9762\u3092\u3059\u3079\u3066\u65b0\u6708\u306b\u3057\u3088\u3046"]
    lines += ["", "\u25b6 " + card_link(number), "", "#\u661f\u7a7a\u30ea\u30d0\u30fc\u30b7 #\u30d1\u30ba\u30eb"]
    return number, "\n".join(lines)


def http_json(req):
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print("HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:500]), file=sys.stderr)
        raise


def gh(*args, value=None):
    subprocess.run(["gh", *args, "--repo", REPO], input=value, text=True, check=True)


def main():
    day = jst_today()
    number, text = build_text(day)
    print("---- 投稿文 ----\n" + text + "\n----------------")
    if os.environ.get("DRY_RUN") == "1":
        print("DRY_RUN: X には送りません。")
        return

    last = os.environ.get("X_LAST_POSTED", "")
    if last == str(number):
        print("今日(#%d)は、もう投稿ずみです。何もしません。" % number)
        return

    cid, secret, refresh = os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"], os.environ["X_REFRESH_TOKEN"]
    basic = base64.b64encode(("%s:%s" % (cid, secret)).encode()).decode()
    req = urllib.request.Request(
        "https://api.x.com/2/oauth2/token",
        data=urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": refresh}).encode(),
        headers={"Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"})
    tok = http_json(req)

    # 更新用トークンは、使うたびに新しいものに替わる。投稿より前に、必ず保存する(失敗しても、次の日に使えるように)
    if tok.get("refresh_token") and tok["refresh_token"] != refresh:
        gh("secret", "set", "X_REFRESH_TOKEN", value=tok["refresh_token"])
        print("新しい更新用トークンを保存しました。")

    req = urllib.request.Request(
        "https://api.x.com/2/tweets",
        data=json.dumps({"text": text}).encode("utf-8"),
        headers={"Authorization": "Bearer " + tok["access_token"], "Content-Type": "application/json"})
    res = http_json(req)
    print("投稿しました: https://x.com/i/status/" + res["data"]["id"])
    gh("variable", "set", "X_LAST_POSTED", "--body", str(number))


if __name__ == "__main__":
    main()
