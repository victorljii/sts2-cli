package model

type StartRunReq struct {
	Character string `json:"character"`
	Ascension int    `json:"ascension,omitempty"`
	Seed      string `json:"seed,omitempty"`
	Lang      string `json:"lang,omitempty"`
}

type ActionReq struct {
	Action string         `json:"action"`
	Args   map[string]any `json:"args,omitempty"`
}

type SaveReq struct {
	Path string `json:"path,omitempty"`
}

type LoadReq struct {
	Path string `json:"path,omitempty"`
	JSON string `json:"json,omitempty"`
}

type CreateSessionReq struct {
	GameDir string `json:"game_dir,omitempty"`
}

func (r StartRunReq) ToEngineCmd() map[string]any {
	out := map[string]any{
		"cmd":       "start_run",
		"character": r.Character,
	}
	if r.Ascension != 0 {
		out["ascension"] = r.Ascension
	}
	if r.Seed != "" {
		out["seed"] = r.Seed
	}
	if r.Lang != "" {
		out["lang"] = r.Lang
	}
	return out
}

func (r ActionReq) ToEngineCmd() map[string]any {
	out := map[string]any{
		"cmd":    "action",
		"action": r.Action,
	}
	if len(r.Args) > 0 {
		out["args"] = r.Args
	}
	return out
}

func (r SaveReq) ToEngineCmd() map[string]any {
	out := map[string]any{"cmd": "write_continue_save"}
	if r.Path != "" {
		out["path"] = r.Path
	}
	return out
}

func (r LoadReq) ToEngineCmd() map[string]any {
	out := map[string]any{"cmd": "load_save"}
	if r.Path != "" {
		out["path"] = r.Path
	}
	if r.JSON != "" {
		out["json"] = r.JSON
	}
	return out
}
