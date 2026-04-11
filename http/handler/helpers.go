package handler

import (
	"encoding/json"
	"net/http"
	"strings"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func getSession(mgr *session.Manager, r *http.Request) (*session.Session, string, error) {
	id := r.PathValue("id")
	if id == "" {
		return nil, "", &apiErr{status: 400, code: "invalid_request", message: "missing session id"}
	}
	s, ok := mgr.Get(id)
	if !ok {
		return nil, id, &apiErr{status: 404, code: "session_not_found", message: "session not found: " + id}
	}
	return s, id, nil
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func writeRawJSON(w http.ResponseWriter, status int, raw json.RawMessage) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_, _ = w.Write(raw)
}

func readJSON(r *http.Request, v any) error {
	defer r.Body.Close()
	if err := json.NewDecoder(r.Body).Decode(v); err != nil {
		return &apiErr{status: 400, code: "invalid_json", message: "invalid request body: " + err.Error()}
	}
	return nil
}

func writeError(w http.ResponseWriter, status int, code, message string) {
	writeJSON(w, status, model.NewAPIError(code, message))
}

func mapEngineError(err error) (int, string, string) {
	msg := err.Error()
	switch {
	case strings.Contains(msg, "not found"):
		return 404, "session_not_found", msg
	case strings.Contains(msg, "no active run"):
		return 409, "no_active_run", msg
	case strings.Contains(msg, "already"):
		return 409, "conflict", msg
	case strings.Contains(msg, "timeout") || strings.Contains(msg, "stuck"):
		return 503, "engine_unavailable", msg
	case strings.Contains(msg, "restarting"):
		return 503, "engine_restarting", msg
	default:
		return 500, "engine_error", msg
	}
}

func handleEngineResult(w http.ResponseWriter, raw json.RawMessage, err error) {
	if err != nil {
		status, code, msg := mapEngineError(err)
		writeError(w, status, code, msg)
		return
	}
	writeRawJSON(w, http.StatusOK, raw)
}

type apiErr struct {
	status  int
	code    string
	message string
}

func (e *apiErr) Error() string { return e.message }
