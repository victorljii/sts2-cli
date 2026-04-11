package session

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"time"

	"sts2-bridge/config"
	"sts2-bridge/engine"
	"sts2-bridge/history"
	"sts2-bridge/model"
)

type Status string

const (
	StatusCreated    Status = "created"
	StatusRunning    Status = "running"
	StatusGameOver   Status = "game_over"
	StatusRestarting Status = "restarting"
)

type Session struct {
	ID        string
	engine    *engine.Process
	health    *engine.HealthChecker
	recorder  *history.Recorder

	mu            sync.RWMutex
	status        Status
	lastDecision  json.RawMessage
	runConfig     *model.StartRunReq
	checkpointDir string
	stepCount     int
	config        *config.Config

	dotnetPath  string
	projectPath string
	workDir     string
	gameDir     string
}

func NewSession(id string, proc *engine.Process, cfg *config.Config) (*Session, error) {
	logDir := filepath.Join(absPath(cfg.WorkDir, cfg.LogDir), id)
	checkpointDir := filepath.Join(absPath(cfg.WorkDir, cfg.SaveDir), id, "checkpoints")
	if err := os.MkdirAll(checkpointDir, 0o755); err != nil {
		return nil, err
	}
	rec, err := history.NewRecorder(logDir, id)
	if err != nil {
		return nil, err
	}
	s := &Session{
		ID:            id,
		engine:        proc,
		recorder:      rec,
		checkpointDir: checkpointDir,
		config:        cfg,
		status:        StatusCreated,
		dotnetPath:    cfg.DotnetPath,
		projectPath:   absPath(cfg.WorkDir, cfg.ProjectPath),
		workDir:       cfg.WorkDir,
		gameDir:       cfg.GameDir,
	}
	s.health = engine.NewHealthChecker(proc, cfg.CommandTimeout, func(error) {
		go func() { _ = s.Recover() }()
	})
	return s, nil
}

func absPath(base, p string) string {
	if filepath.IsAbs(p) {
		return p
	}
	return filepath.Join(base, p)
}

func (s *Session) StartRun(req *model.StartRunReq) (json.RawMessage, error) {
	s.mu.Lock()
	s.runConfig = req
	s.mu.Unlock()
	if err := s.recorder.Reset(); err != nil {
		return nil, err
	}
	resp, err := s.execute(req.ToEngineCmd())
	if err != nil {
		return nil, err
	}
	s.mu.Lock()
	s.status = StatusRunning
	s.mu.Unlock()
	return resp, nil
}

func (s *Session) ExecuteAction(req *model.ActionReq) (json.RawMessage, error) {
	return s.execute(req.ToEngineCmd())
}

func (s *Session) GetState() (json.RawMessage, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if len(s.lastDecision) == 0 {
		return json.RawMessage("null"), nil
	}
	out := make([]byte, len(s.lastDecision))
	copy(out, s.lastDecision)
	return out, nil
}

func (s *Session) GetMap() (json.RawMessage, error) {
	return s.execute(map[string]any{"cmd": "get_map"})
}

func (s *Session) Save(req *model.SaveReq) (json.RawMessage, error) {
	return s.execute(req.ToEngineCmd())
}

func (s *Session) Load(req *model.LoadReq) (json.RawMessage, error) {
	return s.execute(req.ToEngineCmd())
}

func (s *Session) GetHistory(offset, limit int) (int, []history.EntryMeta) {
	return s.recorder.GetHistory(offset, limit)
}

func (s *Session) Status() Status {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.status
}

func (s *Session) StepCount() int {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.stepCount
}

func (s *Session) EnginePID() int {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if s.engine == nil {
		return 0
	}
	return s.engine.PID()
}

func (s *Session) Close() error {
	_, _ = s.health.SendWithTimeout(map[string]any{"cmd": "quit"})
	return s.recorder.Close()
}

func (s *Session) send(cmd map[string]any) (json.RawMessage, error) {
	return s.health.SendWithTimeout(cmd)
}

func (s *Session) execute(cmd map[string]any) (json.RawMessage, error) {
	cmdJSON, err := json.Marshal(cmd)
	if err != nil {
		return nil, err
	}
	start := time.Now()
	resp, err := s.send(cmd)
	elapsed := time.Since(start)
	if err != nil {
		return nil, err
	}
	if err := s.recorder.Record(cmdJSON, resp, elapsed); err != nil {
		return nil, err
	}

	var typ struct {
		Type     string `json:"type"`
		Decision string `json:"decision"`
	}
	_ = json.Unmarshal(resp, &typ)

	s.mu.Lock()
	s.stepCount++
	if typ.Type == "error" {
		var er struct {
			Message string `json:"message"`
		}
		_ = json.Unmarshal(resp, &er)
		s.mu.Unlock()
		return nil, fmt.Errorf("engine: %s", er.Message)
	}
	if typ.Type == "decision" {
		s.lastDecision = append(json.RawMessage(nil), resp...)
	}
	if typ.Type == "game_over" || (typ.Type == "decision" && typ.Decision == "game_over") {
		s.status = StatusGameOver
	}
	s.mu.Unlock()

	if typ.Type == "decision" {
		_ = s.autoSave()
	}

	return resp, nil
}

func (s *Session) autoSave() error {
	path := filepath.Join(s.checkpointDir, "latest.json")
	_, err := s.send(map[string]any{
		"cmd":  "write_continue_save",
		"path": path,
	})
	return err
}

func (s *Session) Recover() error {
	s.mu.Lock()
	s.status = StatusRestarting
	old := s.engine
	s.mu.Unlock()
	if old != nil {
		_ = old.Kill()
	}
	proc, err := engine.NewProcess(s.dotnetPath, s.projectPath, s.workDir, s.gameDir)
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	if err := proc.WaitReady(ctx); err != nil {
		_ = proc.Kill()
		return err
	}
	s.mu.Lock()
	s.engine = proc
	s.health = engine.NewHealthChecker(proc, s.config.CommandTimeout, func(error) {
		go func() { _ = s.Recover() }()
	})
	s.mu.Unlock()
	cp := filepath.Join(s.checkpointDir, "latest.json")
	if _, err := s.execute(map[string]any{"cmd": "load_save", "path": cp}); err != nil {
		return err
	}
	s.mu.Lock()
	s.status = StatusRunning
	s.mu.Unlock()
	return nil
}
