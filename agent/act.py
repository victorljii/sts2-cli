#!/usr/bin/env python3
"""Minimal STS2 HTTP bridge helper — view state or send action."""
import sys, json, urllib.request

BASE = "http://localhost:9090/api/v1/sessions"
SID = None

def find_sid():
    r = urllib.request.urlopen("http://localhost:9090/api/v1/health")
    d = json.loads(r.read())
    sids = list(d.get("sessions", {}).keys())
    return sids[0] if sids else None

def api(method, path, body=None):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(f"{BASE}/{SID}{path}", data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    return json.loads(urllib.request.urlopen(req).read())

def show(d):
    dec = d.get("decision", "?")
    ctx = d.get("context", {})
    p = d.get("player", {})
    o = d.get("summon", {})
    print(f'=== {dec} | Act{ctx.get("act")} F{ctx.get("floor")} {ctx.get("room_type","")} | HP:{p.get("hp")}/{p.get("max_hp")} Gold:{p.get("gold")} ===')
    if o and o.get("hp"): print(f'Osty: {o["hp"]}/{o["max_hp"]}')

    if dec == "combat_play":
        print(f'E:{d.get("energy")} Blk:{p.get("block",0)}')
        for i, x in enumerate(d.get("enemies", [])):
            intents = x.get("intents") or []
            if intents:
                parts = []
                for it in intents:
                    part = it.get("type", "?")
                    if it.get("damage") is not None:
                        hits = it.get("hits")
                        if hits and hits > 1:
                            part += f' {it["damage"]}x{hits}dmg'
                        else:
                            part += f' {it["damage"]}dmg'
                    if it.get("block") is not None:
                        part += f' {it["block"]}blk'
                    parts.append(part)
                istr = " [" + ", ".join(parts) + "]"
            else:
                istr = " [?]"
            print(f'  E{i}: {x["name"]} {x["hp"]}/{x["max_hp"]}{istr}')
        for i, c in enumerate(d.get("hand", [])):
            st = c.get("stats") or {}
            vals = ",".join(f"{k}={v}" for k, v in st.items() if k in ("damage","block","summon","calculateddamage","ostydamage"))
            print(f'  [{i}] {c["name"]}({c["cost"]}) {vals}')
    elif dec == "card_reward":
        for c in d.get("cards", []):
            print(f'  [{c["index"]}] {c["name"]}({c["cost"]}) {c.get("rarity","")} - {c.get("description","")[:80]}')
    elif dec == "event_choice":
        print(f'事件: {d.get("event_name")}')
        for opt in d.get("options", []):
            print(f'  [{opt["index"]}] {opt["title"]}: {opt.get("description","")[:80]}')
    elif dec == "map_select":
        for c in d.get("choices", []):
            print(f'  可选: R{c["row"]} C{c["col"]} {c["type"]}')
    elif dec == "rest_site":
        for opt in d.get("options", []):
            print(f'  [{opt["index"]}] {opt.get("title", opt.get("type","?"))}')
    elif dec == "bundle_select":
        for b in d.get("bundles", []):
            print(f'  [{b.get("index","")}] {b.get("name","?")}')
            for c in b.get("cards", []):
                print(f'      {c["name"]}({c["cost"]}) {c.get("type","")}: {c.get("description","")[:60]}')
    elif dec == "card_select":
        print(f'选择: {d.get("select_description","")}')
        for c in d.get("selectable_cards", d.get("cards", [])):
            idx = c.get("index", "?")
            print(f'  [{idx}] {c["name"]}({c["cost"]})')
    else:
        print(json.dumps(d, ensure_ascii=False, indent=2)[:1500])

if __name__ == "__main__":
    SID = find_sid()
    if not SID:
        print("No active session"); sys.exit(1)

    args = sys.argv[1:]
    if not args or args[0] == "s":
        show(api("GET", "/state"))
    elif args[0] == "map":
        d = api("GET", "/map")
        tm = {"Monster":"Mon","Elite":"ELI","RestSite":"Rst","Shop":"Shp","Treasure":"Tre","Unknown":"Unk","Boss":"BOS"}
        for row in d.get("rows", []):
            if not row: continue
            rn = row[0].get("row", "?")
            ns = []
            for n in row:
                c = n.get("col","?"); t = tm.get(n.get("type","?"), n.get("type","?")[:3])
                ch = n.get("children",[]); cs = "→"+",".join(str(x.get("col","?")) for x in ch) if ch else ""
                ns.append(f'[{c}:{t}{cs}]')
            print(f'R{rn:2d}: {"  ".join(ns)}')
    elif args[0] == "a":
        body = json.loads(args[1])
        d = api("POST", "/action", body)
        show(d)
    elif args[0] == "node":
        col, row = int(args[1]), int(args[2])
        show(api("POST", "/action", {"action":"select_map_node","args":{"col":col,"row":row}}))
    elif args[0] == "play":
        ci = int(args[1])
        ti = int(args[2]) if len(args) > 2 else None
        body = {"action":"play_card","args":{"card_index":ci}}
        if ti is not None: body["args"]["target_index"] = ti
        show(api("POST", "/action", body))
    elif args[0] == "end":
        show(api("POST", "/action", {"action":"end_turn"}))
    elif args[0] == "opt":
        show(api("POST", "/action", {"action":"choose_option","args":{"option_index":int(args[1])}}))
    elif args[0] == "pick":
        show(api("POST", "/action", {"action":"select_card_reward","args":{"card_index":int(args[1])}}))
    elif args[0] == "skip":
        show(api("POST", "/action", {"action":"skip_card_reward"}))
    elif args[0] == "proceed":
        show(api("POST", "/action", {"action":"proceed"}))
    elif args[0] == "leave":
        show(api("POST", "/action", {"action":"leave_room"}))
    elif args[0] == "bundle":
        show(api("POST", "/action", {"action":"select_bundle","args":{"bundle_index":int(args[1])}}))
    elif args[0] == "sel":
        show(api("POST", "/action", {"action":"select_cards","args":{"indices":args[1]}}))
    elif args[0] == "skipsel":
        show(api("POST", "/action", {"action":"skip_select"}))
    elif args[0] == "potion":
        pi = int(args[1])
        ti = int(args[2]) if len(args) > 2 else None
        body = {"action":"use_potion","args":{"potion_index":pi}}
        if ti is not None: body["args"]["target_index"] = ti
        show(api("POST", "/action", body))
    elif args[0] == "remove":
        show(api("POST", "/action", {"action":"remove_card"}))
    else:
        print(f"Unknown command: {args[0]}")
