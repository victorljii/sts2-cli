package handler

import (
	"net/http"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func load(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		var req model.LoadReq
		if err := readJSON(r, &req); err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		raw, err := sess.Load(&req)
		handleEngineResult(w, raw, err)
	}
}
