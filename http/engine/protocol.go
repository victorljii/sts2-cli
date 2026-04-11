package engine

import (
	"encoding/json"
	"strings"
)

func isJSONLine(line string) bool {
	s := strings.TrimSpace(line)
	return len(s) > 0 && s[0] == '{'
}

func parseResponseType(raw json.RawMessage) string {
	var v struct {
		Type string `json:"type"`
	}
	if err := json.Unmarshal(raw, &v); err != nil {
		return ""
	}
	return v.Type
}

func buildCommand(cmd string, fields map[string]any) map[string]any {
	m := map[string]any{"cmd": cmd}
	for k, v := range fields {
		m[k] = v
	}
	return m
}
