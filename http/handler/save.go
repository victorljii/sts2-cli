package handler

import (
	"net/http"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func save(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		var req model.SaveReq
		if err := readJSON(r, &req); err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		raw, err := sess.Save(&req)
		handleEngineResult(w, raw, err)
	}
}
