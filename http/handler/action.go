package handler

import (
	"net/http"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func executeAction(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		var req model.ActionReq
		if err := readJSON(r, &req); err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}
		if req.Action == "" {
			writeError(w, 400, "invalid_request", "action is required")
			return
		}

		raw, err := sess.ExecuteAction(&req)
		handleEngineResult(w, raw, err)
	}
}
