package handler

import (
	"crypto/rand"
	"encoding/hex"
	"net/http"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func createSession(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req model.CreateSessionReq
		if err := readJSON(r, &req); err != nil {
			var ae *apiErr
			if ok := errorAs(err, &ae); ok {
				writeError(w, ae.status, ae.code, ae.message)
			} else {
				writeError(w, 400, "invalid_json", err.Error())
			}
			return
		}

		id := generateID()
		sess, err := mgr.Create(id, req.GameDir)
		if err != nil {
			status, code, msg := mapEngineError(err)
			writeError(w, status, code, msg)
			return
		}

		writeJSON(w, http.StatusCreated, model.SessionCreated{
			SessionID: id,
			Status:    string(sess.Status()),
		})
	}
}

func deleteSession(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if id == "" {
			writeError(w, 400, "invalid_request", "missing session id")
			return
		}

		if savePath := r.URL.Query().Get("save_path"); savePath != "" {
			if s, ok := mgr.Get(id); ok {
				_, _ = s.Save(&model.SaveReq{Path: savePath})
			}
		}

		if err := mgr.Destroy(id); err != nil {
			status, code, msg := mapEngineError(err)
			writeError(w, status, code, msg)
			return
		}

		writeJSON(w, http.StatusOK, model.QuitResult{Type: "quit"})
	}
}

func generateID() string {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

func errorAs(err error, target any) bool {
	type causer interface{ As(any) bool }
	if ae, ok := err.(causer); ok {
		return ae.As(target)
	}
	if ae, ok := target.(**apiErr); ok {
		e, ok2 := err.(*apiErr)
		if ok2 {
			*ae = e
			return true
		}
	}
	return false
}
