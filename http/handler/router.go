package handler

import (
	"net/http"

	"sts2-bridge/middleware"
	"sts2-bridge/session"
)

func NewRouter(mgr *session.Manager) http.Handler {
	mux := http.NewServeMux()

	mux.HandleFunc("POST /api/v1/sessions", createSession(mgr))
	mux.HandleFunc("DELETE /api/v1/sessions/{id}", deleteSession(mgr))
	mux.HandleFunc("GET /api/v1/sessions/{id}/state", getState(mgr))
	mux.HandleFunc("POST /api/v1/sessions/{id}/run", startRun(mgr))
	mux.HandleFunc("POST /api/v1/sessions/{id}/action", executeAction(mgr))
	mux.HandleFunc("GET /api/v1/sessions/{id}/map", getMap(mgr))
	mux.HandleFunc("POST /api/v1/sessions/{id}/save", save(mgr))
	mux.HandleFunc("POST /api/v1/sessions/{id}/load", load(mgr))
	mux.HandleFunc("GET /api/v1/sessions/{id}/history", getHistory(mgr))
	mux.HandleFunc("GET /api/v1/health", health(mgr))

	var h http.Handler = mux
	h = middleware.Recovery(h)
	h = middleware.Logging(h)
	return h
}
