#!/usr/bin/env python3
"""Minimal STS2 HTTP bridge helper — create a run, view state, send action, or run an interactive REPL."""
import sys, json, shlex, urllib.request, urllib.error

BASE = "http://localhost:9090/api/v1/sessions"
SID = None

def find_sid():
    try:
        r = urllib.request.urlopen("http://localhost:9090/api/v1/health")
    except OSError:
        return None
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

def dispatch(args):
    global SID
    if not args or args[0] == "s":
        show(api("GET", "/state"))
    elif args[0] == "del":
        suffix = f"?save_path={args[1]}" if len(args) > 1 else ""
        api("DELETE", suffix)
        print(f"(session {SID} 已停止" + (f"，存档至 {args[1]}" if len(args) > 1 else "") + ")")
        SID = None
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


CHARACTERS = ("Ironclad", "Silent", "Defect", "Regent", "Necrobinder")

REPL_HELP = """命令速查 (回车=查看状态, q/quit=退出, help=本帮助):
  new <char> [asc] [lang]  创建会话并开局 (char: Ironclad/Silent/Defect/Regent/Necrobinder)
  s                查看当前状态        map              查看地图
  node <col> <row> 选择地图节点         play <ci> [ti]   出牌(攻击牌带目标)
  end              结束回合            opt <idx>        事件/休息站选项
  pick <idx>       选卡牌奖励          skip             跳过卡牌奖励
  sel <idx>        选择卡牌            skipsel          跳过选择
  bundle <idx>     选卡包              potion <pi> [ti] 使用药水
  proceed          继续/确认           leave            离开房间
  remove           商店移除卡牌         a '{json}'       发送原始 action
  del [save_path]  停止当前 session (可选先存档)"""


def cmd_new(args):
    """new <character> [ascension] [lang] — 创建 session 并开局。"""
    global SID
    char = args[1] if len(args) > 1 else "Necrobinder"
    asc = int(args[2]) if len(args) > 2 else 0
    lang = args[3] if len(args) > 3 else "zh"
    req = urllib.request.Request(BASE, data=json.dumps({}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    SID = json.loads(urllib.request.urlopen(req).read())["session_id"]
    print(f"(session {SID} 已创建，角色 {char}，A{asc})")
    show(api("POST", "/run", {"character": char, "ascension": asc, "lang": lang}))


def repl():
    global SID
    print("STS2 HTTP 交互模式 — 输入 help 查看命令, 回车查看状态, q 退出")
    if SID is None:
        print("当前无 session，输入 `new <character>` 开局，例如: new Necrobinder")
    else:
        try:
            show(api("GET", "/state"))
        except Exception as e:
            print(f"(无法获取初始状态: {e})")
    while True:
        try:
            line = input("sts2> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line in ("q", "quit", "exit"):
            break
        if line in ("help", "h", "?"):
            print(REPL_HELP)
            continue
        parts = shlex.split(line) if line else []
        try:
            if parts and parts[0] == "new":
                cmd_new(parts)
                continue
            if SID is None:
                SID = find_sid()
                if SID is None:
                    print("当前无 session，输入 `new <character>` 开局"); continue
            dispatch(parts)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            print(f"HTTP {e.code}: {body[:300]}")
        except Exception as e:
            print(f"error: {e}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "new":
        cmd_new(args)
        sys.exit(0)
    SID = find_sid()
    if args and args[0] == "repl":
        repl()
        sys.exit(0)
    if not SID:
        print("No active session — 输入 `python3 agent/act.py new <character>` 开局")
        sys.exit(1)
    dispatch(args)
