package model

import "encoding/json"

type BaseResponse struct {
	Type string `json:"type"`
}

type ReadyResponse struct {
	Type    string `json:"type"`
	Version string `json:"version"`
}

type ErrorDetail struct {
	Code    string `json:"code"`
	Message string `json:"message"`
	Details any    `json:"details,omitempty"`
}

type APIError struct {
	Error ErrorDetail `json:"error"`
}

type SaveResult struct {
	Type    string `json:"type"`
	Success bool   `json:"success"`
	Path    string `json:"path"`
	Size    int    `json:"size"`
}

type QuitResult struct {
	Type string `json:"type"`
}

type SessionCreated struct {
	SessionID     string `json:"session_id"`
	Status        string `json:"status"`
	EngineVersion string `json:"engine_version"`
}

type HealthResponse struct {
	Status   string                   `json:"status"`
	Sessions map[string]SessionHealth `json:"sessions"`
}

type SessionHealth struct {
	Status    string `json:"status"`
	StepCount int    `json:"step_count"`
	EnginePID int    `json:"engine_pid"`
}

type HistoryResponse struct {
	Total   int            `json:"total"`
	Entries []HistoryEntry `json:"entries"`
}

type HistoryEntry struct {
	Step         int             `json:"step"`
	Timestamp    string          `json:"timestamp"`
	Command      json.RawMessage `json:"command"`
	ResponseType string          `json:"response_type"`
	Decision     string          `json:"decision,omitempty"`
	ElapsedMs    int64           `json:"elapsed_ms"`
}

func NewAPIError(code, message string) *APIError {
	return &APIError{
		Error: ErrorDetail{
			Code:    code,
			Message: message,
		},
	}
}

func NewAPIErrorWithStatus(httpStatus int, code, message string) (int, *APIError) {
	return httpStatus, NewAPIError(code, message)
}
