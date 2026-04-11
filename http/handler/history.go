package handler

import (
	"net/http"
	"strconv"

	"sts2-bridge/model"
	"sts2-bridge/session"
)

func getHistory(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sess, _, err := getSession(mgr, r)
		if err != nil {
			ae := err.(*apiErr)
			writeError(w, ae.status, ae.code, ae.message)
			return
		}

		offset := queryInt(r, "offset", 0)
		limit := queryInt(r, "limit", 50)

		total, entries := sess.GetHistory(offset, limit)
		histEntries := make([]model.HistoryEntry, len(entries))
		for i, e := range entries {
			histEntries[i] = model.HistoryEntry{
				Step:         e.Step,
				Timestamp:    e.Timestamp,
				ResponseType: e.ResponseType,
				Decision:     e.Decision,
				ElapsedMs:    e.ElapsedMs,
			}
		}

		writeJSON(w, http.StatusOK, model.HistoryResponse{
			Total:   total,
			Entries: histEntries,
		})
	}
}

func health(mgr *session.Manager) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		sessions := mgr.Health()
		writeJSON(w, http.StatusOK, model.HealthResponse{
			Status:   "ok",
			Sessions: sessions,
		})
	}
}

func queryInt(r *http.Request, key string, def int) int {
	v := r.URL.Query().Get(key)
	if v == "" {
		return def
	}
	n, err := strconv.Atoi(v)
	if err != nil {
		return def
	}
	return n
}
