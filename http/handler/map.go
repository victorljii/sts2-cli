package handler

import (
	"net/http"

	"sts2-bridge/session"
)

func getMap(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		raw, err := sess.GetMap()
		handleEngineResult(w, raw, err)
	}
}
