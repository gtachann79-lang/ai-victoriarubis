#!/usr/bin/env python3
"""Publish a photo as a story of Tatyana's VK community.

Usage: vk_story.py <image.jpg|png>            -> publishes, prints "story -243160091_456"
       vk_story.py --delete <owner_id> <id>   -> deletes a story
Uses the community token (secrets/vk_community.env) through the RU proxy
(secrets/ru_proxy.env): VK API is unreachable from the server directly.
Image: vertical 1080x1920 is best (VK stories format).
"""
import json, subprocess, sys

SECRETS = "/root/ai-victoriarubis/secrets"
API = "https://api.vk.com/method/"
V = "5.199"


def env(name):
    out = {}
    for line in open(f"{SECRETS}/{name}"):
        if "=" in line and not line.startswith("#"):
            k, v = line.strip().split("=", 1)
            out[k] = v.strip('"')
    return out


def upload_result(r):
    if "error" in r or "upload_result" not in r.get("response", {}):
        raise RuntimeError(f"upload failed: {json.dumps(r)[:300]}")
    return r["response"]["upload_result"]


def story_ref(r):
    if "error" in r:
        raise RuntimeError(f"stories.save failed: {json.dumps(r)[:300]}")
    s = r["response"]["items"][0]
    return s["owner_id"], s["id"]


def curl(proxy, url, *args):
    # curl, not urllib: the proxy is socks/http with auth and curl handles both.
    out = subprocess.run(["curl", "-s", "-m", "60", "-x", proxy, url, *args],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def call(proxy, token, method, **params):
    data = [a for k, v in {**params, "access_token": token, "v": V}.items() for a in ("--data-urlencode", f"{k}={v}")]
    return curl(proxy, API + method, *data)


def publish(image):
    c, proxy = env("vk_community.env"), env("ru_proxy.env")["RU_PROXY_URL"]
    tok, gid = c["VK_COMMUNITY_TOKEN"], c["VK_GROUP_ID"]
    srv = call(proxy, tok, "stories.getPhotoUploadServer", add_to_news=1, group_id=gid)
    if "error" in srv:
        raise RuntimeError(f"getPhotoUploadServer failed: {json.dumps(srv)[:300]}")
    # VK rejects the upload ("go upload error") without an explicit image MIME type.
    mime = "image/png" if image.lower().endswith(".png") else "image/jpeg"
    up = upload_result(curl(proxy, srv["response"]["upload_url"], "-F", f"file=@{image};type={mime}"))
    return story_ref(call(proxy, tok, "stories.save", upload_results=up))


def delete(owner_id, story_id):
    c, proxy = env("vk_community.env"), env("ru_proxy.env")["RU_PROXY_URL"]
    return call(proxy, c["VK_COMMUNITY_TOKEN"], "stories.delete", owner_id=owner_id, story_id=story_id)


def main(argv):
    if argv[:1] == ["--delete"] and len(argv) == 3:
        print(json.dumps(delete(argv[1], argv[2])))
        return 0
    if len(argv) != 1:
        print(__doc__)
        return 2
    owner, sid = publish(argv[0])
    print(f"story {owner}_{sid}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
