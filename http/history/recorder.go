package history

import (
	"encoding/json"
	"os"
	"path/filepath"
	"sync"
	"time"
)

type Entry struct {
	Step         int             `json:"step"`
	Timestamp    time.Time       `json:"timestamp"`
	Command      json.RawMessage `json:"command"`
	Response     json.RawMessage `json:"response"`
	ResponseType string          `json:"response_type"`
	Decision     string          `json:"decision,omitempty"`
	ElapsedMs    int64           `json:"elapsed_ms"`
}

type EntryMeta struct {
	Step         int    `json:"step"`
	Timestamp    string `json:"timestamp"`
	ResponseType string `json:"response_type"`
	Decision     string `json:"decision,omitempty"`
	ElapsedMs    int64  `json:"elapsed_ms"`
}

type Recorder struct {
	mu      sync.Mutex
	file    *os.File
	encoder *json.Encoder
	index   []EntryMeta
	step    int
	logDir  string
}

func NewRecorder(logDir, sessionID string) (*Recorder, error) {
	if err := os.MkdirAll(logDir, 0o755); err != nil {
		return nil, err
	}
	name := sessionID + "_" + time.Now().Format("20060102_150405") + ".jsonl"
	path := filepath.Join(logDir, name)
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		return nil, err
	}
	return &Recorder{
		file:    f,
		encoder: json.NewEncoder(f),
		logDir:  logDir,
	}, nil
}

func (r *Recorder) Record(cmd, response json.RawMessage, elapsed time.Duration) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.step++
	var fields struct {
		Type     string `json:"type"`
		Decision string `json:"decision"`
	}
	_ = json.Unmarshal(response, &fields)
	now := time.Now().UTC()
	meta := EntryMeta{
		Step:         r.step,
		Timestamp:    now.Format(time.RFC3339Nano),
		ResponseType: fields.Type,
		Decision:     fields.Decision,
		ElapsedMs:    elapsed.Milliseconds(),
	}
	entry := Entry{
		Step:         r.step,
		Timestamp:    now,
		Command:      cmd,
		Response:     response,
		ResponseType: fields.Type,
		Decision:     fields.Decision,
		ElapsedMs:    elapsed.Milliseconds(),
	}
	if err := r.encoder.Encode(entry); err != nil {
		return err
	}
	r.index = append(r.index, meta)
	return nil
}

func (r *Recorder) GetHistory(offset, limit int) (total int, entries []EntryMeta) {
	r.mu.Lock()
	defer r.mu.Unlock()
	total = len(r.index)
	if offset < 0 {
		offset = 0
	}
	if offset >= total {
		return total, nil
	}
	if limit <= 0 {
		return total, nil
	}
	end := offset + limit
	if end > total {
		end = total
	}
	return total, append([]EntryMeta(nil), r.index[offset:end]...)
}

func (r *Recorder) Reset() error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.file != nil {
		_ = r.file.Close()
	}
	name := filepath.Base(r.logDir) + "_" + time.Now().Format("20060102_150405") + ".jsonl"
	path := filepath.Join(r.logDir, name)
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		return err
	}
	r.file = f
	r.encoder = json.NewEncoder(f)
	r.index = nil
	r.step = 0
	return nil
}

func (r *Recorder) Close() error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.file == nil {
		return nil
	}
	err := r.file.Close()
	r.file = nil
	return err
}
