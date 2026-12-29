#!/usr/bin/env python3
"""Comentariile lui Ionuț prin Buffer (cheia e adăugată de proxy, nu aici).

  python3 unelte/comentarii.py lista [DATA_ISO]     comentarii fără răspuns, mai noi decât data
  python3 unelte/comentarii.py raspunde ID "text"   trimite un răspuns, doar dacă nu are deja unul
  python3 unelte/comentarii.py stare ID             arată dacă răspunsul s-a publicat
"""
import json, subprocess, sys

ORG = "6b3324401a933f554d9c9c63"
START = "2026-12-29T03:00:00.000Z"  # comentariile mai vechi au fost deja triate


def q(query, variables=None):
    r = subprocess.run(
        ["curl", "-sS", "-m", "40", "-X", "POST", "-H", "Content-Type: application/json",
         "--data-binary", "@-", "https://api.buffer.com"],
        input=json.dumps({"query": query, "variables": variables or {}}),
        capture_output=True, text=True)
    if r.returncode:
        sys.exit("Eroare de rețea: " + r.stderr)
    d = json.loads(r.stdout)
    if d.get("errors"):
        sys.exit("Eroare Buffer: " + json.dumps(d["errors"], ensure_ascii=False))
    return d["data"]


def lista(dupa):
    after = None
    while True:
        c = q("""query($a:String,$i:EngagementInboxByChannelIdsInput!){
          engagementInboxByChannelIds(first:50,after:$a,input:$i){
            edges{node{... on Comment{id text serviceType publishedAt parentId isOwnEngagement
              isDeleted isHidden postId publicUrl author{username}}}}
            pageInfo{hasNextPage endCursor}}}""",
              {"a": after, "i": {"organizationId": ORG, "engagementType": "comment",
                                 "filters": {"status": "unreplied"}}})["engagementInboxByChannelIds"]
        for e in c["edges"]:
            n = e["node"]
            if (n["publishedAt"] or "") < dupa:
                return
            if not (n["isOwnEngagement"] or n["isDeleted"] or n["isHidden"]):
                n["postare"] = q("query($i:PostInput!){post(input:$i){text}}",
                                 {"i": {"id": n["postId"]}})["post"]["text"]
                print(json.dumps(n, ensure_ascii=False))
        if not c["pageInfo"]["hasNextPage"]:
            return
        after = c["pageInfo"]["endCursor"]


def stare(i):
    return q("""query($i:EngagementId!){engagementConversationById(input:{engagementId:$i,engagementType:comment}){
      engagement{... on Comment{text status}}
      descendants{edges{node{... on Comment{text isOwnEngagement publicUrl publishingStatus{status}}}}}}}""",
             {"i": i})["engagementConversationById"]


def raspunde(i, text):
    s = stare(i)
    if s["engagement"]["status"] != "unreplied" or any(
            e["node"].get("isOwnEngagement") for e in s["descendants"]["edges"]):
        sys.exit("SĂRIT: are deja răspuns")
    r = q("""mutation($i:ReplyToEngagementInput!){replyToEngagement(input:$i){__typename
      ... on LimitReachedError{message} ... on VoidMutationError{message}}}""",
          {"i": {"engagementId": i, "engagementType": "comment", "text": text}})["replyToEngagement"]
    print(json.dumps(r, ensure_ascii=False))
    if r["__typename"] != "ReplyToEngagementSuccess":
        sys.exit(1)


a = sys.argv[1:]
if a[:1] == ["lista"]:
    lista(a[1] if len(a) > 1 else START)
elif a[:1] == ["raspunde"] and len(a) == 3 and a[2].strip():
    raspunde(a[1], a[2])
elif a[:1] == ["stare"] and len(a) == 2:
    print(json.dumps(stare(a[1]), ensure_ascii=False))
else:
    sys.exit(__doc__)
