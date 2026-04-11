package handler

import (
	"bytes"
	"net/http"

	"sts2-bridge/session"
)

func getState(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		raw, err := sess.GetState()
		if err != nil {
			status, code, msg := mapEngineError(err)
			writeError(w, status, code, msg)
			return
		}
		if len(raw) == 0 || bytes.Equal(raw, []byte("null")) {
			writeError(w, 409, "no_active_run", "no active run in this session")
			return
		}
		writeRawJSON(w, http.StatusOK, raw)
	}
}
