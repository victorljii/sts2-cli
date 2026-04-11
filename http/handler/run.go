package handler

import (
	"net/http"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func startRun(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		var req model.StartRunReq
		if err := readJSON(r, &req); err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}
		if req.Character == "" {
			writeError(w, 400, "invalid_request", "character is required")
			return
		}

		raw, err := sess.StartRun(&req)
		handleEngineResult(w, raw, err)
	}
}
